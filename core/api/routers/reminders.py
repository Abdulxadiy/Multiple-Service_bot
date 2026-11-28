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

@router.post("", response_model=ReminderResponse)
async def create_reminder(
    payload: ReminderCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    remind_at_raw = payload.remind_at.strip()
    target_dt = None

    # 1. ISO format tekshiruvi (masalan: 2026-11-24T18:00 yoki 2026-11-24T18:00+05:00).
    #    Vaqt mintaqasi ko'rsatilmasa, Toshkent vaqti deb olinadi.
    try:
        parsed_iso = datetime.fromisoformat(remind_at_raw.replace("Z", "+00:00"))
        if parsed_iso.tzinfo is None:
            parsed_iso = parsed_iso.replace(tzinfo=TASHKENT_TZ)
        target_dt = to_utc(parsed_iso)
    except ValueError:
        # 2. Matnli parsing (masalan: '15 daqiqa', 'ertaga 09:00')
        parsed_text = parse_time_input(remind_at_raw)
        if parsed_text:
            target_dt = to_utc(parsed_text)

    if not target_dt:
        raise HTTPException(
            status_code=400,
            detail="Vaqt formati noto'g'ri. Masalan: '2026-11-24T18:00' yoki 'ertaga 09:00'."
        )
    now = datetime.now(timezone.utc)
    if target_dt < now - timedelta(minutes=1):
        raise HTTPException(status_code=400, detail="Eslatma vaqti o'tib ketgan. Kelajakdagi vaqtni tanlang.")
    if target_dt > now + timedelta(days=366 * 5):
        raise HTTPException(status_code=400, detail="Eslatma vaqti juda uzoq (5 yildan ko'p).")

    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Eslatma matni bo'sh bo'lishi mumkin emas.")

    reminder = Reminder(
        user_id=user.telegram_id,
        text=text,
        media_type="text",
        remind_at=target_dt,
        repeat_type=payload.repeat_type,
        status="pending"
    )
    session.add(reminder)
    await session.commit()
    await session.refresh(reminder)

    return ReminderResponse(
        id=reminder.id,
        text=reminder.text,
        media_type=reminder.media_type,
        remind_at=reminder.remind_at.isoformat(),
        remind_at_formatted=format_uzbek_datetime(reminder.remind_at),
        repeat_type=reminder.repeat_type,
        status=reminder.status
    )

@router.patch("/{rem_id}/status", response_model=ReminderResponse)
async def update_reminder_status(
    rem_id: int,
    payload: ReminderStatusUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Reminder).where(Reminder.id == rem_id, Reminder.user_id == user.telegram_id)
    )
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Eslatma topilmadi")

    r.status = payload.status
    if payload.status == "completed":
        r.completed_at = datetime.now(timezone.utc)
    else:
        r.completed_at = None

    await session.commit()
    await session.refresh(r)

    return ReminderResponse(
        id=r.id,
        text=r.text,
        media_type=r.media_type,
        remind_at=r.remind_at.isoformat(),
        remind_at_formatted=format_uzbek_datetime(r.remind_at),
        repeat_type=r.repeat_type,
        status=r.status
    )

@router.post("/{rem_id}/snooze", response_model=ReminderResponse)
async def snooze_reminder(
    rem_id: int,
    payload: ReminderSnoozeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Reminder).where(Reminder.id == rem_id, Reminder.user_id == user.telegram_id)
    )
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Eslatma topilmadi")

    new_time = datetime.now(timezone.utc) + timedelta(minutes=payload.minutes)
    r.remind_at = new_time
    r.status = "pending"
    r.completed_at = None

    await session.commit()
    await session.refresh(r)

    return ReminderResponse(
        id=r.id,
        text=r.text,
        media_type=r.media_type,
        remind_at=r.remind_at.isoformat(),
        remind_at_formatted=format_uzbek_datetime(r.remind_at),
        repeat_type=r.repeat_type,
        status=r.status
    )

@router.delete("/{rem_id}")
async def delete_reminder(
    rem_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    res = await session.execute(
        select(Reminder).where(Reminder.id == rem_id, Reminder.user_id == user.telegram_id)
    )
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Eslatma topilmadi")

    await session.delete(r)
    await session.commit()
    return {"success": True, "message": "Eslatma o'chirildi"}
