from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Wallet, Transaction, FinanceCategory
from core.api.auth import get_current_user, get_db_session
from core.api.schemas import (
    WalletResponse, WalletCreateRequest, WalletUpdateRequest,
    CategoryResponse, CategoryCreateRequest, CategoryUpdateRequest,
    TransactionResponse, TransactionCreateRequest, TransactionUpdateRequest,
    FinanceOverviewResponse, CategoryBreakdownItem
)
from services.finance_service.utils import (
    ensure_default_finance_categories,
    get_period_boundaries,
    adjust_wallet_balance,
    delete_wallet_keep_history,
    signed_amount,
)
from services.finance_service.handlers.menu_handlers import ensure_default_wallets

router = APIRouter(prefix="/finance", tags=["Finance"])

def format_tx_datetime(dt: datetime) -> str:
    from services.reminder_service.utils import to_tashkent, MONTHS_UZ
    t_dt = to_tashkent(dt)
    month_name = MONTHS_UZ.get(t_dt.month, t_dt.strftime("%B"))
    return f"{t_dt.day}-{month_name}, {t_dt.strftime('%H:%M')}"

@router.get("/overview", response_model=FinanceOverviewResponse)
async def get_finance_overview(
    period: str = Query("month", pattern="^(today|week|month|all)$"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    wallets = await ensure_default_wallets(session, user.telegram_id, user.username)
    await ensure_default_finance_categories(session, user.telegram_id)
    total_balance = sum(w.balance for w in wallets)

    # Kirim/chiqim va kategoriya tahlili tanlangan davr bo'yicha (standart: shu oy)
    month_start, month_end = get_period_boundaries(period)

    # Shu oydagi kirim
    res_in = await session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.telegram_id,
            Transaction.type == "income",
            Transaction.created_at >= month_start,
            Transaction.created_at <= month_end
        )
    )
    month_income = res_in.scalar() or 0

    # Shu oydagi chiqim
    res_ex = await session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.telegram_id,
            Transaction.type == "expense",
            Transaction.created_at >= month_start,
            Transaction.created_at <= month_end
        )
    )
    month_expense = res_ex.scalar() or 0

    # Kategoriyalar bo'yicha tahlil (shu oy chiqimlari)
    cat_res = await session.execute(
        select(
            Transaction.category,
            func.sum(Transaction.amount).label("total")
        ).where(
            Transaction.user_id == user.telegram_id,
            Transaction.type == "expense",
            Transaction.created_at >= month_start,
            Transaction.created_at <= month_end
        ).group_by(Transaction.category).order_by(desc("total"))
    )
    cat_rows = cat_res.all()
    breakdown = []
    for cat_name, cat_total in cat_rows:
        pct = (cat_total / month_expense * 100) if month_expense > 0 else 0
        breakdown.append(CategoryBreakdownItem(
            category=cat_name,
            total=cat_total,
            percentage=round(pct, 1)
        ))

    wallet_responses = [
        WalletResponse(
            id=w.id,
            name=w.name,
            balance=w.balance,
            is_default=w.is_default
        ) for w in wallets
    ]

    return FinanceOverviewResponse(
        total_balance=total_balance,
        month_income=month_income,
        month_expense=month_expense,
        wallets=wallet_responses,
        category_breakdown=breakdown
    )

@router.get("/wallets", response_model=List[WalletResponse])
async def get_wallets(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    wallets = await ensure_default_wallets(session, user.telegram_id, user.username)
    return [
        WalletResponse(id=w.id, name=w.name, balance=w.balance, is_default=w.is_default)
        for w in wallets
    ]

@router.post("/wallets", response_model=WalletResponse)
async def create_wallet(
    payload: WalletCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Hamyon nomi bo'sh bo'lishi mumkin emas")
    wallet = Wallet(
        user_id=user.telegram_id,
        name=name,
        balance=payload.initial_balance,
        is_default=False
    )
    session.add(wallet)
    await session.commit()
    await session.refresh(wallet)
    return WalletResponse(id=wallet.id, name=wallet.name, balance=wallet.balance, is_default=wallet.is_default)

@router.put("/wallets/{wallet_id}", response_model=WalletResponse)
async def update_wallet(
    wallet_id: int,
    payload: WalletUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user.telegram_id)
    )
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise HTTPException(status_code=404, detail="Hamyon topilmadi")

    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Hamyon nomi bo'sh bo'lishi mumkin emas")
        wallet.name = name
    if payload.balance is not None:
        wallet.balance = payload.balance

    await session.commit()
    await session.refresh(wallet)
    return WalletResponse(id=wallet.id, name=wallet.name, balance=wallet.balance, is_default=wallet.is_default)

@router.delete("/wallets/{wallet_id}")
async def delete_wallet(
    wallet_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user.telegram_id)
    )
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise HTTPException(status_code=404, detail="Hamyon topilmadi")

    if wallet.is_default:
        raise HTTPException(status_code=400, detail="Asosiy hamyonni o'chirib bo'lmaydi. Boshqa hamyonni asosiy qiling.")

    # Kamida 1 ta hamyon qolishi kerak
    cnt_res = await session.execute(
        select(func.count(Wallet.id)).where(Wallet.user_id == user.telegram_id)
    )
    if (cnt_res.scalar() or 0) <= 1:
        raise HTTPException(status_code=400, detail="Oxirgi hamyonni o'chirib bo'lmaydi")

    # Tranzaksiyalar tarixi saqlanib qoladi ("O'chirilgan hamyon" deb ko'rinadi)
    await delete_wallet_keep_history(session, wallet)
    return {"success": True, "message": "Hamyon o'chirildi"}

@router.get("/categories", response_model=List[CategoryResponse])
async def get_categories(
    type: Optional[str] = Query(None, pattern="^(income|expense)$"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    await ensure_default_finance_categories(session, user.telegram_id)
    query = select(FinanceCategory).where(FinanceCategory.user_id == user.telegram_id)
    if type:
        query = query.where(FinanceCategory.type == type)
    query = query.order_by(FinanceCategory.id.asc())

    res = await session.execute(query)
    cats = res.scalars().all()
    return [CategoryResponse(id=c.id, type=c.type, name=c.name) for c in cats]

@router.post("/categories", response_model=CategoryResponse)
async def create_category(
    payload: CategoryCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Kategoriya nomi bo'sh bo'lishi mumkin emas")
    cat = FinanceCategory(
        user_id=user.telegram_id,
        type=payload.type,
        name=name
    )
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return CategoryResponse(id=cat.id, type=cat.type, name=cat.name)

@router.put("/categories/{cat_id}", response_model=CategoryResponse)
async def rename_category(
    cat_id: int,
    payload: CategoryUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(FinanceCategory).where(FinanceCategory.id == cat_id, FinanceCategory.user_id == user.telegram_id)
    )
    cat = res.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Kategoriya topilmadi")
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Kategoriya nomi bo'sh bo'lishi mumkin emas")
    cat.name = name
    await session.commit()
    return CategoryResponse(id=cat.id, type=cat.type, name=cat.name)

@router.delete("/categories/{cat_id}")
async def delete_category(
    cat_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(FinanceCategory).where(FinanceCategory.id == cat_id, FinanceCategory.user_id == user.telegram_id)
    )
    cat = res.scalar_one_or_none()
    if not cat:
        raise HTTPException(status_code=404, detail="Kategoriya topilmadi")

    await session.delete(cat)
    await session.commit()
    return {"success": True, "message": "Kategoriya o'chirildi"}

@router.get("/transactions", response_model=List[TransactionResponse])
async def get_transactions(
    type: Optional[str] = Query(None, pattern="^(income|expense)$"),
    wallet_id: Optional[int] = Query(None),
    period: Optional[str] = Query("month", pattern="^(today|week|month|all)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    query = select(Transaction, Wallet.name.label("wallet_name")).outerjoin(
        Wallet, Transaction.wallet_id == Wallet.id
    ).where(Transaction.user_id == user.telegram_id)

    if type:
        query = query.where(Transaction.type == type)
    if wallet_id:
        query = query.where(Transaction.wallet_id == wallet_id)
    if period and period != "all":
        p_start, p_end = get_period_boundaries(period)
        query = query.where(Transaction.created_at >= p_start, Transaction.created_at <= p_end)

    query = query.order_by(desc(Transaction.created_at)).offset(offset).limit(limit)

    res = await session.execute(query)
    results = []
    for tx, w_name in res.all():
        results.append(TransactionResponse(
            id=tx.id,
            wallet_id=tx.wallet_id,
            wallet_name=w_name or "O'chirilgan hamyon",
            type=tx.type,
            amount=tx.amount,
            category=tx.category,
            note=tx.note,
            created_at=tx.created_at.isoformat() if tx.created_at else "",
            created_at_formatted=format_tx_datetime(tx.created_at) if tx.created_at else ""
        ))
    return results

@router.post("/transactions", response_model=TransactionResponse)
async def create_transaction(
    payload: TransactionCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    wallets = await ensure_default_wallets(session, user.telegram_id, user.username)

    wallet_id = payload.wallet_id
    target_wallet = None

    if wallet_id:
        w_res = await session.execute(
            select(Wallet).where(Wallet.id == wallet_id, Wallet.user_id == user.telegram_id)
        )
        target_wallet = w_res.scalar_one_or_none()

    if not target_wallet:
        if wallet_id:
            raise HTTPException(status_code=400, detail="Tanlangan hamyon topilmadi")
        # Default hamyonni olamiz
        target_wallet = next((w for w in wallets if w.is_default), wallets[0])
        wallet_id = target_wallet.id

    category = payload.category.strip()
    if not category:
        raise HTTPException(status_code=400, detail="Kategoriya bo'sh bo'lishi mumkin emas")

    tx = Transaction(
        user_id=user.telegram_id,
        wallet_id=wallet_id,
        type=payload.type,
        amount=payload.amount,
        category=category,
        note=(payload.note.strip() or None) if payload.note else None
    )
    session.add(tx)
    # Balansni atomik yangilash
    await adjust_wallet_balance(session, wallet_id, signed_amount(payload.type, payload.amount))
    await session.commit()
    await session.refresh(tx)

    return TransactionResponse(
        id=tx.id,
        wallet_id=tx.wallet_id,
        wallet_name=target_wallet.name,
        type=tx.type,
        amount=tx.amount,
        category=tx.category,
        note=tx.note,
        created_at=tx.created_at.isoformat(),
        created_at_formatted=format_tx_datetime(tx.created_at)
    )

@router.put("/transactions/{tx_id}", response_model=TransactionResponse)
async def update_transaction(
    tx_id: int,
    payload: TransactionUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Transaction).where(Transaction.id == tx_id, Transaction.user_id == user.telegram_id)
    )
    tx = res.scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Tranzaksiya topilmadi")

    old_wallet_id = tx.wallet_id
    old_signed = signed_amount(tx.type, tx.amount)

    target_wallet_id = payload.wallet_id if payload.wallet_id is not None else tx.wallet_id
    new_type = payload.type if payload.type is not None else tx.type
    new_amount = payload.amount if payload.amount is not None else tx.amount

    new_wallet = None
    if target_wallet_id is not None:
        w_new_res = await session.execute(
            select(Wallet).where(Wallet.id == target_wallet_id, Wallet.user_id == user.telegram_id)
        )
        new_wallet = w_new_res.scalar_one_or_none()
        if not new_wallet:
            raise HTTPException(status_code=400, detail="Tanlangan hamyon topilmadi")

    # 1. Oldingi hamyondan eski summani bekor qilamiz, 2. yangi hamyonga yangi summani qo'shamiz (atomik)
    if old_wallet_id is not None:
        await adjust_wallet_balance(session, old_wallet_id, -old_signed)
    if target_wallet_id is not None:
        await adjust_wallet_balance(session, target_wallet_id, signed_amount(new_type, new_amount))

    tx.wallet_id = target_wallet_id
    tx.type = new_type
    tx.amount = new_amount

    if payload.category is not None:
        category = payload.category.strip()
        if not category:
            raise HTTPException(status_code=400, detail="Kategoriya bo'sh bo'lishi mumkin emas")
        tx.category = category
    if payload.note is not None:
        tx.note = payload.note.strip() or None

    await session.commit()
    await session.refresh(tx)

    w_name = new_wallet.name if new_wallet else "O'chirilgan hamyon"
    return TransactionResponse(
        id=tx.id,
        wallet_id=tx.wallet_id,
        wallet_name=w_name,
        type=tx.type,
        amount=tx.amount,
        category=tx.category,
        note=tx.note,
        created_at=tx.created_at.isoformat(),
        created_at_formatted=format_tx_datetime(tx.created_at)
    )

@router.delete("/transactions/{tx_id}")
async def delete_transaction(
    tx_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Transaction).where(Transaction.id == tx_id, Transaction.user_id == user.telegram_id)
    )
    tx = res.scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Tranzaksiya topilmadi")

    # Balansni qaytarish (hamyon hali mavjud bo'lsa)
    if tx.wallet_id:
        await adjust_wallet_balance(session, tx.wallet_id, -signed_amount(tx.type, tx.amount))

    await session.delete(tx)
    await session.commit()
    return {"success": True, "message": "Tranzaksiya o'chirildi"}
