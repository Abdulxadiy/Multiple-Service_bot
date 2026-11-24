from typing import Optional, List
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Reminder
from core.api.auth import get_current_user, get_db_session
from core.api.schemas import (
    ReminderResponse, ReminderCreateRequest,
    ReminderStatusUpdateRequest, ReminderSnoozeRequest
)
from services.reminder_service.utils import (
    to_utc, to_tashkent,
    format_uzbek_datetime, parse_time_input,
    TASHKENT_TZ
)

router = APIRouter(prefix="/reminders", tags=["Reminders"])

@router.get("", response_model=List[ReminderResponse])
async def get_reminders(
    status_filter: Optional[str] = Query("pending", alias="status", pattern="^(pending|completed|all)$"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    query = select(Reminder).where(Reminder.user_id == user.telegram_id)
    if status_filter == "pending":
        query = query.where(Reminder.status.in_(["pending", "notified"]))
    elif status_filter == "completed":
        query = query.where(Reminder.status == "completed")

    query = query.order_by(Reminder.remind_at.asc())
    res = await session.execute(query)
    reminders = res.scalars().all()

    return [
        ReminderResponse(
            id=r.id,
            text=r.text,
            media_type=r.media_type,
            remind_at=r.remind_at.isoformat() if r.remind_at else "",
            remind_at_formatted=format_uzbek_datetime(r.remind_at) if r.remind_at else "",
            repeat_type=r.repeat_type,
            status=r.status
        ) for r in reminders
    ]

