from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Wallet, Transaction, Reminder, Account
from core.api.auth import get_current_user, get_db_session
from core.api.schemas import (
    DashboardResponse, UserProfileResponse,
    TransactionResponse, ReminderResponse, CurrencyRateItem
)
from core.api.routers.finance import get_finance_overview, format_tx_datetime
from services.reminder_service.utils import (
    get_now_tashkent, to_utc, format_uzbek_datetime, TASHKENT_TZ
)
from services.currency_service.cbu_api import fetch_cbu_rates, CURRENCY_FLAGS

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("", response_model=DashboardResponse)
async def get_dashboard(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    # 1. User profile
    user_profile = UserProfileResponse(
        telegram_id=user.telegram_id,
        username=user.username,
        has_pin=bool(user.pin_hash)
    )

    # 2. Finance overview
    finance_overview = await get_finance_overview(user=user, session=session)

    # 3. Recent 5 transactions
    tx_query = select(Transaction, Wallet.name.label("wallet_name")).outerjoin(
        Wallet, Transaction.wallet_id == Wallet.id
    ).where(Transaction.user_id == user.telegram_id).order_by(
        desc(Transaction.created_at)
    ).limit(5)
    tx_res = await session.execute(tx_query)
    recent_txs = []
    for tx, w_name in tx_res.all():
        recent_txs.append(TransactionResponse(
            id=tx.id,
            wallet_id=tx.wallet_id,
            wallet_name=w_name or "Hamyon",
            type=tx.type,
            amount=tx.amount,
            category=tx.category,
            note=tx.note,
            created_at=tx.created_at.isoformat() if tx.created_at else "",
            created_at_formatted=format_tx_datetime(tx.created_at) if tx.created_at else ""
        ))

    # 4. Reminders
    now_t = get_now_tashkent()
    start_today = datetime(now_t.year, now_t.month, now_t.day, 0, 0, 0, tzinfo=TASHKENT_TZ)
    end_today = datetime(now_t.year, now_t.month, now_t.day, 23, 59, 59, tzinfo=TASHKENT_TZ)

    # Faol eslatmalar soni
    cnt_rem = await session.execute(
        select(func.count(Reminder.id)).where(
            Reminder.user_id == user.telegram_id,
            Reminder.status.in_(["pending", "notified"])
        )
    )
    active_rem_count = cnt_rem.scalar() or 0

    # Bugungi eslatmalar
    today_rem_res = await session.execute(
        select(Reminder).where(
            Reminder.user_id == user.telegram_id,
            Reminder.status.in_(["pending", "notified"]),
            Reminder.remind_at >= to_utc(start_today),
            Reminder.remind_at <= to_utc(end_today)
        ).order_by(Reminder.remind_at.asc())
    )
    today_reminders = [
        ReminderResponse(
            id=r.id,
            text=r.text,
            media_type=r.media_type,
            remind_at=r.remind_at.isoformat() if r.remind_at else "",
            remind_at_formatted=format_uzbek_datetime(r.remind_at) if r.remind_at else "",
            repeat_type=r.repeat_type,
            status=r.status
        ) for r in today_rem_res.scalars().all()
    ]

    # 5. Vault akkauntlar soni
    vault_cnt = await session.execute(
        select(func.count(Account.id)).where(Account.user_id == user.telegram_id)
    )
    vault_count = vault_cnt.scalar() or 0

    # 6. Top Currency rates (USD, EUR, RUB)
    cbu_rates = await fetch_cbu_rates()
    top_rates = []
    for ccy in ["USD", "EUR", "RUB"]:
        if ccy in cbu_rates:
            d = cbu_rates[ccy]
            top_rates.append(CurrencyRateItem(
                code=d.get("code", ""),
                ccy=ccy,
                name_uz=d.get("name_uz", ""),
                rate=d.get("rate", 0.0),
                diff=d.get("diff", 0.0),
                date=d.get("date", ""),
                flag=CURRENCY_FLAGS.get(ccy, "🏳️")
            ))

    return DashboardResponse(
        user=user_profile,
        finance=finance_overview,
        recent_transactions=recent_txs,
        active_reminders_count=active_rem_count,
        today_reminders=today_reminders,
        vault_accounts_count=vault_count,
        top_currency_rates=top_rates
    )
