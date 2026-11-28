from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, Header, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Category, Account
from core.api.auth import get_current_user, get_db_session
from core.api.schemas import (
    VaultCategoryResponse, VaultCategoryCreateRequest,
    VaultAccountSummaryResponse,
    VaultAccountCreateRequest, VaultAccountUpdateRequest,
    PINVerifyRequest, PINSetRequest, PINRecoverRequest, PINOnlyRequest,
    PasswordGenerateRequest
)
from utils.crypto import (
    hash_secret, encrypt_password, decrypt_password,
    generate_strong_password, generate_recovery_code
)
from utils.security import (
    verify_user_pin, check_secret_with_lockout, validate_new_pin,
    create_vault_session, verify_vault_session, revoke_vault_session,
    revoke_all_vault_sessions, PinCheckResult,
)
from config.settings import settings

router = APIRouter(prefix="/vault", tags=["Password Vault"])


def _raise_for_pin_result(result: PinCheckResult, wrong_message: str) -> None:
    if result.locked:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Ko'p marta xato kiritildi. Seyf {result.wait_minutes} daqiqaga bloklandi."
        )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"{wrong_message} (Qolgan urinishlar: {result.attempts_left} ta)"
    )


async def require_vault_session(
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> User:
    """Seyf ma'lumotlariga kirish uchun: PIN o'rnatilgan va PIN bilan ochilgan sessiya bo'lishi shart."""
    if not user.pin_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seyfdan foydalanish uchun avval PIN-kod o'rnating."
        )
    if not await verify_vault_session(session, user.telegram_id, x_vault_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seyf yopiq. Iltimos, PIN-kodni tasdiqlang."
        )
    return user


def _summary(a: Account) -> VaultAccountSummaryResponse:
    return VaultAccountSummaryResponse(
        id=a.id,
        category_id=a.category_id,
        title=a.title,
        login=a.login,
        note=a.note,
        updated_at=a.updated_at.strftime("%Y-%m-%d %H:%M") if a.updated_at else ""
    )


async def _get_own_category(session: AsyncSession, user_id: int, cat_id: int) -> Category:
    res = await session.execute(
        select(Category).where(Category.id == cat_id, Category.user_id == user_id)
    )
    cat = res.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Tanlangan kategoriya topilmadi")
    return cat


# ---------------- PIN ----------------

@router.get("/status")
async def vault_status(user: User = Depends(get_current_user)):
    return {"has_pin": bool(user.pin_hash)}


@router.post("/verify-pin")
async def verify_pin(
    payload: PINVerifyRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if not user.pin_hash:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="PIN-kod o'rnatilmagan. Avval PIN-kod o'rnating."
        )

    result = await verify_user_pin(session, user, payload.pin)
    if not result.ok:
        _raise_for_pin_result(result, "PIN-kod noto'g'ri kiritildi!")

    token = await create_vault_session(session, user.telegram_id)
    return {"success": True, "vault_token": token, "has_pin": True,
            "expires_in": settings.VAULT_SESSION_MINUTES * 60}


@router.post("/set-pin")
async def set_pin(
    payload: PINSetRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if user.pin_hash:
        # PIN almashtirish: joriy PIN brute-force himoyasi bilan tekshiriladi
        if not payload.current_pin:
            raise HTTPException(status_code=400, detail="Joriy PIN-kodni kiritish shart.")
        result = await verify_user_pin(session, user, payload.current_pin)
        if not result.ok:
            _raise_for_pin_result(result, "Joriy PIN-kod noto'g'ri!")

    error = validate_new_pin(payload.pin)
    if error:
        raise HTTPException(status_code=400, detail=error)

    user.pin_hash = hash_secret(payload.pin)
    rec_code = None
    if not user.recovery_code_hash:
        rec_code = generate_recovery_code()
        user.recovery_code_hash = hash_secret(rec_code)
    await session.commit()

    # PIN o'zgarganda eski sessiyalar yopiladi
    await revoke_all_vault_sessions(session, user.telegram_id)
    token = await create_vault_session(session, user.telegram_id)
    return {
        "success": True,
        "vault_token": token,
        "recovery_code": rec_code,
        "expires_in": settings.VAULT_SESSION_MINUTES * 60,
        "message": "PIN-kod muvaffaqiyatli saqlandi."
    }


@router.post("/recover-pin")
async def recover_pin(
    payload: PINRecoverRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if not user.recovery_code_hash:
        raise HTTPException(
            status_code=400,
            detail="Tiklash kodi o'rnatilmagan. Iltimos, Telegram bot orqali murojaat qiling."
        )

    error = validate_new_pin(payload.new_pin)
    if error:
        raise HTTPException(status_code=400, detail=error)

    clean_code = payload.recovery_code.strip().upper()
    result = await check_secret_with_lockout(session, user.telegram_id, clean_code, user.recovery_code_hash)
    if not result.ok:
        _raise_for_pin_result(result, "Tiklash kodi noto'g'ri!")

    user.pin_hash = hash_secret(payload.new_pin)
    new_rec_code = generate_recovery_code()
    user.recovery_code_hash = hash_secret(new_rec_code)
    await session.commit()

    await revoke_all_vault_sessions(session, user.telegram_id)
    token = await create_vault_session(session, user.telegram_id)
    return {
        "success": True,
        "vault_token": token,
        "new_recovery_code": new_rec_code,
        "expires_in": settings.VAULT_SESSION_MINUTES * 60,
        "message": "PIN-kod muvaffaqiyatli yangilandi."
    }


@router.post("/new-recovery-code")
async def new_recovery_code(
    payload: PINOnlyRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Joriy PIN bilan yangi tiklash kodi olish (eski kod bekor qilinadi)."""
    if not user.pin_hash:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Avval PIN-kod o'rnating.")
    result = await verify_user_pin(session, user, payload.pin)
    if not result.ok:
        _raise_for_pin_result(result, "PIN-kod noto'g'ri!")
    code = generate_recovery_code()
    user.recovery_code_hash = hash_secret(code)
    await session.commit()
    return {"success": True, "recovery_code": code,
            "message": "Yangi tiklash kodi yaratildi. Eski kod endi ishlamaydi."}


@router.post("/lock")
async def lock_vault(
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    await revoke_vault_session(session, x_vault_token)
    return {"success": True}


# ---------------- Kategoriyalar ----------------

@router.get("/categories", response_model=List[VaultCategoryResponse])
async def get_categories(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    # Faqat kategoriya nomlari va soni (maxfiy emas) — seyf qulflangan holda ham ko'rinadi
    res = await session.execute(
        select(Category.id, Category.name, func.count(Account.id))
        .outerjoin(Account, Account.category_id == Category.id)
        .where(Category.user_id == user.telegram_id)
        .group_by(Category.id, Category.name)
        .order_by(Category.id.asc())
    )
    return [VaultCategoryResponse(id=cid, name=name, account_count=cnt or 0) for cid, name, cnt in res.all()]


@router.post("/categories", response_model=VaultCategoryResponse)
async def create_category(
    payload: VaultCategoryCreateRequest,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Kategoriya nomi bo'sh bo'lishi mumkin emas")
    cat = Category(user_id=user.telegram_id, name=name)
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return VaultCategoryResponse(id=cat.id, name=cat.name, account_count=0)


@router.delete("/categories/{cat_id}")
async def delete_category(
    cat_id: int,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    cat = await _get_own_category(session, user.telegram_id, cat_id)
    await session.delete(cat)
    await session.commit()
    return {"success": True, "message": "Kategoriya va uning parollari o'chirildi"}


# ---------------- Akkauntlar ----------------

@router.get("/accounts", response_model=List[VaultAccountSummaryResponse])
async def get_accounts(
    category_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None, max_length=100),
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    query = select(Account).where(Account.user_id == user.telegram_id)
    if category_id:
        query = query.where(Account.category_id == category_id)
    if search and search.strip():
        # LIKE maxsus belgilarini (% va _) escape qilamiz
        term = search.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        s = f"%{term}%"
        query = query.where(
            func.lower(Account.title).like(s, escape="\\") | func.lower(Account.login).like(s, escape="\\")
        )
    query = query.order_by(desc(Account.updated_at))

    res = await session.execute(query)
    return [_summary(a) for a in res.scalars().all()]


@router.get("/accounts/{acc_id}/password")
async def get_account_password(
    acc_id: int,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Account).where(Account.id == acc_id, Account.user_id == user.telegram_id)
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Akkaunt topilmadi")

    try:
        decrypted = decrypt_password(acc.encrypted_password)
    except Exception:
        raise HTTPException(status_code=500, detail="Parolni shifrdan chiqarishda xatolik yuz berdi")

    return {
        "id": acc.id,
        "title": acc.title,
        "login": acc.login,
        "password": decrypted
    }


@router.post("/accounts", response_model=VaultAccountSummaryResponse)
async def create_account(
    payload: VaultAccountCreateRequest,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    await _get_own_category(session, user.telegram_id, payload.category_id)

    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Akkaunt nomi bo'sh bo'lishi mumkin emas")

    acc = Account(
        category_id=payload.category_id,
        user_id=user.telegram_id,
        title=title,
        login=payload.login.strip() or None if payload.login else None,
        encrypted_password=encrypt_password(payload.password),
        note=payload.note.strip() or None if payload.note else None
    )
    session.add(acc)
    await session.commit()
    await session.refresh(acc)
    return _summary(acc)


@router.put("/accounts/{acc_id}", response_model=VaultAccountSummaryResponse)
async def update_account(
    acc_id: int,
    payload: VaultAccountUpdateRequest,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Account).where(Account.id == acc_id, Account.user_id == user.telegram_id)
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Akkaunt topilmadi")

    if payload.category_id is not None and payload.category_id != acc.category_id:
        # XAVFSIZLIK (IDOR): yangi kategoriya ham shu foydalanuvchiga tegishli bo'lishi shart
        await _get_own_category(session, user.telegram_id, payload.category_id)
        acc.category_id = payload.category_id
    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Akkaunt nomi bo'sh bo'lishi mumkin emas")
        acc.title = title
    if payload.login is not None:
        acc.login = payload.login.strip() or None
    if payload.password is not None and payload.password.strip():
        acc.encrypted_password = encrypt_password(payload.password)
    if payload.note is not None:
        acc.note = payload.note.strip() or None

    await session.commit()
    await session.refresh(acc)
    return _summary(acc)


@router.delete("/accounts/{acc_id}")
async def delete_account(
    acc_id: int,
    user: User = Depends(require_vault_session),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Account).where(Account.id == acc_id, Account.user_id == user.telegram_id)
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Akkaunt topilmadi")

    await session.delete(acc)
    await session.commit()
    return {"success": True, "message": "Akkaunt o'chirildi"}


@router.post("/generate-password")
async def generate_pwd(
    payload: Optional[PasswordGenerateRequest] = None,
    user: User = Depends(get_current_user),
):
    length = payload.length if payload else 16
    return {"password": generate_strong_password(length)}
