import time
import secrets
from typing import Optional, List, Dict
from fastapi import APIRouter, Depends, HTTPException, Query, Header, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Category, Account
from core.api.auth import get_current_user, get_db_session
from core.api.schemas import (
    VaultCategoryResponse, VaultCategoryCreateRequest,
    VaultAccountSummaryResponse, VaultAccountDetailResponse,
    VaultAccountCreateRequest, VaultAccountUpdateRequest,
    PINVerifyRequest, PINSetRequest, PINRecoverRequest,
    PasswordGenerateRequest
)
from utils.crypto import (
    verify_secret, hash_secret,
    encrypt_password, decrypt_password,
    generate_strong_password, generate_recovery_code
)
from config.settings import settings

router = APIRouter(prefix="/vault", tags=["Password Vault"])

# Xavfsizlik: Vault session tokenlari va PIN lockout xotirasi
_vault_sessions: Dict[str, dict] = {} # token -> {user_id, expires_at}
_pin_attempts: Dict[int, dict] = {}   # user_id -> {failed_count, lockout_until}

def check_pin_lockout(user_id: int):
    now = time.time()
    state = _pin_attempts.get(user_id)
    if state:
        if state.get("lockout_until", 0) > now:
            remaining = int((state["lockout_until"] - now) / 60) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"PIN-kod ko'p marta xato kiritildi. Iltimos, {remaining} daqiqa kuting."
            )
        elif state.get("lockout_until", 0) > 0:
            # Lockout muddati tugagan bo'lsa, tozalaymiz
            state["failed_count"] = 0
            state["lockout_until"] = 0

def record_pin_failure(user_id: int):
    now = time.time()
    state = _pin_attempts.setdefault(user_id, {"failed_count": 0, "lockout_until": 0})
    state["failed_count"] += 1
    if state["failed_count"] >= settings.MAX_PIN_ATTEMPTS:
        state["lockout_until"] = now + (settings.PIN_LOCKOUT_MINUTES * 60)
        state["failed_count"] = 0
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"PIN-kod 5 marta noto'g'ri kiritildi! Seyf {settings.PIN_LOCKOUT_MINUTES} daqiqaga bloklandi."
        )

def reset_pin_failure(user_id: int):
    if user_id in _pin_attempts:
        del _pin_attempts[user_id]

def verify_vault_session(user_id: int, token: Optional[str]) -> bool:
    if not token or token not in _vault_sessions:
        return False
    data = _vault_sessions[token]
    if data["user_id"] != user_id or time.time() > data["expires_at"]:
        _vault_sessions.pop(token, None)
        return False
    return True

@router.post("/verify-pin")
async def verify_pin(
    payload: PINVerifyRequest,
    user: User = Depends(get_current_user)
):
    if not user.pin_hash:
        # PIN o'rnatilmagan bo'lsa darhol ruxsat
        token = secrets.token_hex(24)
        _vault_sessions[token] = {"user_id": user.telegram_id, "expires_at": time.time() + 1800}
        return {"success": True, "vault_token": token, "has_pin": False}

    check_pin_lockout(user.telegram_id)

    if not verify_secret(payload.pin, user.pin_hash):
        record_pin_failure(user.telegram_id)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PIN-kod noto'g'ri kiritildi!"
        )

    reset_pin_failure(user.telegram_id)
    token = secrets.token_hex(24)
    # 30 daqiqalik faol seyf sessiyasi
    _vault_sessions[token] = {"user_id": user.telegram_id, "expires_at": time.time() + 1800}
    return {"success": True, "vault_token": token, "has_pin": True}

@router.post("/set-pin")
async def set_pin(
    payload: PINSetRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    if user.pin_hash:
        if not payload.current_pin:
            raise HTTPException(status_code=400, detail="Joriy PIN-kodni kiritish shart.")
        if not verify_secret(payload.current_pin, user.pin_hash):
            raise HTTPException(status_code=400, detail="Joriy PIN-kod noto'g'ri!")

    user.pin_hash = hash_secret(payload.pin)
    if not user.recovery_code_hash:
        rec_code = generate_recovery_code()
        user.recovery_code_hash = hash_secret(rec_code)
    else:
        rec_code = None

    await session.commit()
    token = secrets.token_hex(24)
    _vault_sessions[token] = {"user_id": user.telegram_id, "expires_at": time.time() + 1800}
    return {
        "success": True,
        "vault_token": token,
        "recovery_code": rec_code,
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

    clean_code = payload.recovery_code.strip().upper()
    if not verify_secret(clean_code, user.recovery_code_hash):
        record_pin_failure(user.telegram_id)
        raise HTTPException(status_code=400, detail="Tiklash kodi noto'g'ri!")

    user.pin_hash = hash_secret(payload.new_pin)
    new_rec_code = generate_recovery_code()
    user.recovery_code_hash = hash_secret(new_rec_code)
    reset_pin_failure(user.telegram_id)
    await session.commit()

    token = secrets.token_hex(24)
    _vault_sessions[token] = {"user_id": user.telegram_id, "expires_at": time.time() + 1800}
    return {
        "success": True,
        "vault_token": token,
        "new_recovery_code": new_rec_code,
        "message": "PIN-kod muvaffaqiyatli yangilandi."
    }

@router.get("/categories", response_model=List[VaultCategoryResponse])
async def get_categories(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    # Foydalanuvchining kategoriyalari va ulardagi akkauntlar soni
    res = await session.execute(
        select(Category).where(Category.user_id == user.telegram_id).order_by(Category.id.asc())
    )
    categories = res.scalars().all()

    output = []
    for cat in categories:
        cnt_res = await session.execute(
            select(func.count(Account.id)).where(Account.category_id == cat.id)
        )
        acc_count = cnt_res.scalar() or 0
        output.append(VaultCategoryResponse(id=cat.id, name=cat.name, account_count=acc_count))
    return output

@router.post("/categories", response_model=VaultCategoryResponse)
async def create_category(
    payload: VaultCategoryCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    cat = Category(user_id=user.telegram_id, name=payload.name.strip())
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return VaultCategoryResponse(id=cat.id, name=cat.name, account_count=0)

@router.delete("/categories/{cat_id}")
async def delete_category(
    cat_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Category).where(Category.id == cat_id, Category.user_id == user.telegram_id)
    )
    cat = res.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Kategoriya topilmadi")

    await session.delete(cat)
    await session.commit()
    return {"success": True, "message": "Kategoriya va uning parollari o'chirildi"}

@router.get("/accounts", response_model=List[VaultAccountSummaryResponse])
async def get_accounts(
    category_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    query = select(Account).where(Account.user_id == user.telegram_id)
    if category_id:
        query = query.where(Account.category_id == category_id)
    if search:
        s = f"%{search.strip().lower()}%"
        query = query.where(
            func.lower(Account.title).like(s) | func.lower(Account.login).like(s)
        )
    query = query.order_by(desc(Account.updated_at))

    res = await session.execute(query)
    accounts = res.scalars().all()
    return [
        VaultAccountSummaryResponse(
            id=a.id,
            category_id=a.category_id,
            title=a.title,
            login=a.login,
            note=a.note,
            updated_at=a.updated_at.strftime("%Y-%m-%d %H:%M") if a.updated_at else ""
        ) for a in accounts
    ]

@router.get("/accounts/{acc_id}/password")
async def get_account_password(
    acc_id: int,
    x_vault_token: Optional[str] = Header(None, alias="X-Vault-Token"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    # Agar foydalanuvchida PIN bo'lsa, x_vault_token tekshiriladi
    if user.pin_hash and not verify_vault_session(user.telegram_id, x_vault_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seyf yopiq. Iltimos, PIN-kodni tasdiqlang."
        )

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
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    # Kategoriya egasi ekanligini tekshirish
    cat_res = await session.execute(
        select(Category).where(Category.id == payload.category_id, Category.user_id == user.telegram_id)
    )
    cat = cat_res.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Tanlangan kategoriya topilmadi")

    encrypted_pwd = encrypt_password(payload.password)
    acc = Account(
        category_id=payload.category_id,
        user_id=user.telegram_id,
        title=payload.title.strip(),
        login=payload.login.strip() if payload.login else None,
        encrypted_password=encrypted_pwd,
        note=payload.note.strip() if payload.note else None
    )
    session.add(acc)
    await session.commit()
    await session.refresh(acc)

    return VaultAccountSummaryResponse(
        id=acc.id,
        category_id=acc.category_id,
        title=acc.title,
        login=acc.login,
        note=acc.note,
        updated_at=acc.updated_at.strftime("%Y-%m-%d %H:%M") if acc.updated_at else ""
    )

@router.put("/accounts/{acc_id}", response_model=VaultAccountSummaryResponse)
async def update_account(
    acc_id: int,
    payload: VaultAccountUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Account).where(Account.id == acc_id, Account.user_id == user.telegram_id)
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Akkaunt topilmadi")

    if payload.category_id is not None:
        acc.category_id = payload.category_id
    if payload.title is not None:
        acc.title = payload.title.strip()
    if payload.login is not None:
        acc.login = payload.login.strip() if payload.login else None
    if payload.password is not None and payload.password.strip():
        acc.encrypted_password = encrypt_password(payload.password)
    if payload.note is not None:
        acc.note = payload.note.strip() if payload.note else None

    await session.commit()
    await session.refresh(acc)

    return VaultAccountSummaryResponse(
        id=acc.id,
        category_id=acc.category_id,
        title=acc.title,
        login=acc.login,
        note=acc.note,
        updated_at=acc.updated_at.strftime("%Y-%m-%d %H:%M") if acc.updated_at else ""
    )

@router.delete("/accounts/{acc_id}")
async def delete_account(
    acc_id: int,
    user: User = Depends(get_current_user),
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
async def generate_pwd(payload: PasswordGenerateRequest = PasswordGenerateRequest()):
    return {"password": generate_strong_password(payload.length)}
