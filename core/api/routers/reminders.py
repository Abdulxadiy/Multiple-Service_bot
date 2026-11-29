import logging
from collections import OrderedDict
from typing import Optional, List
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select, desc, delete
from sqlalchemy.ext.asyncio import AsyncSession

from core.database.models import User, Reminder
from core.api.auth import get_current_user, get_db_session
from config.settings import settings
from core.api.schemas import (
    ReminderResponse, ReminderCreateRequest,
    ReminderStatusUpdateRequest, ReminderSnoozeRequest, ReminderUpdateRequest
)
from services.reminder_service.utils import (
    to_utc, to_tashkent,
    format_uzbek_datetime, parse_time_input,
    TASHKENT_TZ
)

router = APIRouter(prefix="/reminders", tags=["Reminders"])
logger = logging.getLogger("api.reminders")

# Rasm uchun kichik xotira keshi: Telegram'dan har safar qayta yuklamaslik uchun
_PHOTO_CACHE: "OrderedDict[str, bytes]" = OrderedDict()
_PHOTO_CACHE_MAX = 30
_MAX_PHOTO_BYTES = 10 * 1024 * 1024


def _to_response(r: Reminder) -> ReminderResponse:
    return ReminderResponse(
        id=r.id,
        text=r.text,
        media_type=r.media_type,
        has_photo=bool(r.media_type == "photo" and r.media_file_id),
        remind_at=r.remind_at.isoformat() if r.remind_at else "",
        remind_at_formatted=format_uzbek_datetime(r.remind_at) if r.remind_at else "",
        repeat_type=r.repeat_type,
        status=r.status,
        completed_at=r.completed_at.isoformat() if r.completed_at else None,
    )


def _parse_remind_at(raw: str) -> datetime:
    """ISO (offsetsiz bo'lsa Toshkent vaqti) yoki matnli vaqtni UTC ga aylantiradi va tekshiradi."""
    raw = raw.strip()
    target_dt = None
    try:
        parsed_iso = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if parsed_iso.tzinfo is None:
            parsed_iso = parsed_iso.replace(tzinfo=TASHKENT_TZ)
        target_dt = to_utc(parsed_iso)
    except ValueError:
        parsed_text = parse_time_input(raw)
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
    return target_dt


async def _get_own(session: AsyncSession, user_id: int, rem_id: int) -> Reminder:
    res = await session.execute(
        select(Reminder).where(Reminder.id == rem_id, Reminder.user_id == user_id)
    )
    r = res.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Eslatma topilmadi")
    return r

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

    if status_filter == "completed":
        query = query.order_by(desc(Reminder.completed_at), desc(Reminder.id)).limit(100)
    else:
        query = query.order_by(Reminder.remind_at.asc())
    res = await session.execute(query)
    reminders = res.scalars().all()

    return [_to_response(r) for r in reminders]

@router.post("", response_model=ReminderResponse)
async def create_reminder(
    payload: ReminderCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    target_dt = _parse_remind_at(payload.remind_at)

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

    return _to_response(reminder)

@router.delete("/history")
async def clear_history(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Bajarilgan eslatmalar tarixini tozalash (botdagi "Barchasini tozalash" bilan bir xil)."""
    res = await session.execute(
        delete(Reminder).where(Reminder.user_id == user.telegram_id, Reminder.status == "completed")
    )
    await session.commit()
    return {"success": True, "deleted": res.rowcount or 0}


@router.put("/{rem_id}", response_model=ReminderResponse)
async def update_reminder(
    rem_id: int,
    payload: ReminderUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    r = await _get_own(session, user.telegram_id, rem_id)
    if payload.text is not None:
        text = payload.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Eslatma matni bo'sh bo'lishi mumkin emas.")
        r.text = text
    if payload.remind_at is not None:
        r.remind_at = _parse_remind_at(payload.remind_at)
        # Vaqt o'zgarsa eslatma yana kutilayotgan holatga qaytadi
        r.status = "pending"
        r.notified_at = None
        r.completed_at = None
    if payload.repeat_type is not None:
        r.repeat_type = payload.repeat_type
    await session.commit()
    await session.refresh(r)
    return _to_response(r)


@router.get("/{rem_id}/photo")
async def get_reminder_photo(
    rem_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    """Rasmli eslatmaning rasmini Telegram'dan olib beradi (bot tokeni brauzerga chiqmaydi)."""
    r = await _get_own(session, user.telegram_id, rem_id)
    if r.media_type != "photo" or not r.media_file_id:
        raise HTTPException(status_code=404, detail="Bu eslatmada rasm yo'q")

    data = _PHOTO_CACHE.get(r.media_file_id)
    if data is None:
        from aiogram import Bot
        bot = Bot(token=settings.BOT_TOKEN)
        try:
            file = await bot.get_file(r.media_file_id)
            if file.file_size and file.file_size > _MAX_PHOTO_BYTES:
                raise HTTPException(status_code=413, detail="Rasm juda katta")
            buf = await bot.download_file(file.file_path)
            data = buf.read() if buf else b""
        except HTTPException:
            raise
        except Exception:
            logger.warning("Eslatma rasmini yuklab bo'lmadi (id=%s)", rem_id, exc_info=True)
            raise HTTPException(status_code=502, detail="Rasmni Telegram'dan yuklab bo'lmadi")
        finally:
            await bot.session.close()
        _PHOTO_CACHE[r.media_file_id] = data
        while len(_PHOTO_CACHE) > _PHOTO_CACHE_MAX:
            _PHOTO_CACHE.popitem(last=False)
    else:
        _PHOTO_CACHE.move_to_end(r.media_file_id)

    return Response(content=data, media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=3600"})


@router.patch("/{rem_id}/status", response_model=ReminderResponse)
async def update_reminder_status(
    rem_id: int,
    payload: ReminderStatusUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    r = await _get_own(session, user.telegram_id, rem_id)

    r.status = payload.status
    if payload.status == "completed":
        r.completed_at = datetime.now(timezone.utc)
    else:
        r.completed_at = None

    await session.commit()
    await session.refresh(r)

    return _to_response(r)

@router.post("/{rem_id}/snooze", response_model=ReminderResponse)
async def snooze_reminder(
    rem_id: int,
    payload: ReminderSnoozeRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    r = await _get_own(session, user.telegram_id, rem_id)

    new_time = datetime.now(timezone.utc) + timedelta(minutes=payload.minutes)
    r.remind_at = new_time
    r.status = "pending"
    r.completed_at = None

    await session.commit()
    await session.refresh(r)

    return _to_response(r)

@router.delete("/{rem_id}")
async def delete_reminder(
    rem_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session)
):
    r = await _get_own(session, user.telegram_id, rem_id)

    await session.delete(r)
    await session.commit()
    return {"success": True, "message": "Eslatma o'chirildi"}
