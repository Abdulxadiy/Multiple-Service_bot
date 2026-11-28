import asyncio
import logging
from datetime import timedelta
from aiogram import Bot
from aiogram.exceptions import (
    TelegramForbiddenError,
    TelegramBadRequest,
    TelegramRetryAfter,
    TelegramNetworkError,
    TelegramServerError,
)
from sqlalchemy import select, delete

from core.database.session import async_session_maker
from core.database.models import Reminder, utc_now
from services.reminder_service.keyboards import get_notification_keyboard
from services.reminder_service.utils import format_uzbek_datetime, next_occurrence
from utils.text import h, hc, MAX_CAPTION_LEN

logger = logging.getLogger("reminder_worker")

BATCH_SIZE = 50


def _build_text(r: Reminder, limit: int) -> str:
    header = "🔔 <b>DIQQAT, ESLATMA!</b>\n\n📌 <b>Mazmuni:</b>\n"
    footer = f"\n\n⏰ <b>Rejalashtirilgan vaqt:</b> {h(format_uzbek_datetime(r.remind_at))}"
    content = r.text or "Siz rejalashtirgan eslatma vaqti bo'ldi!"
    # Escape dan keyin uzunlik oshishi mumkin, shuning uchun zaxira qoldiramiz
    room = max(50, limit - len(header) - len(footer) - 100)
    return f"{header}{hc(content, room)}{footer}"


async def _send(bot: Bot, r: Reminder) -> None:
    kb = get_notification_keyboard(r.id)
    if r.media_type == "voice" and r.media_file_id:
        await bot.send_voice(chat_id=r.user_id, voice=r.media_file_id,
                             caption=_build_text(r, MAX_CAPTION_LEN), reply_markup=kb, parse_mode="HTML")
    elif r.media_type == "photo" and r.media_file_id:
        await bot.send_photo(chat_id=r.user_id, photo=r.media_file_id,
                             caption=_build_text(r, MAX_CAPTION_LEN), reply_markup=kb, parse_mode="HTML")
    else:
        await bot.send_message(chat_id=r.user_id, text=_build_text(r, 4096), reply_markup=kb, parse_mode="HTML")


def _advance(r: Reminder, now) -> None:
    """Yuborilgan (yoki yuborib bo'lmaydigan) eslatmaning holatini yangilash."""
    r.notified_at = now
    nxt = next_occurrence(r.remind_at, r.repeat_type, now)
    if nxt is None:
        r.status = "notified"
    else:
        r.remind_at = nxt
        r.status = "pending"


async def reminder_worker(bot: Bot, check_interval: int = 15) -> None:
    """
    Fondagi asinxron xizmat:
    1. Vaqti kelgan eslatmalarni topib, foydalanuvchiga bildirishnoma yuboradi.
    2. '✅ Bajarildi' deb belgilangan va 7 kun o'tgan eslatmalarni bazadan avtomatik o'chiradi.
    """
    logger.info("Eslatmalar xizmati (Reminder Worker) ishga tushdi.")
    last_cleanup_time = None

    while True:
        try:
            now = utc_now()

            async with async_session_maker() as session:
                result = await session.execute(
                    select(Reminder)
                    .where(Reminder.status == "pending", Reminder.remind_at <= now)
                    .order_by(Reminder.remind_at.asc())
                    .limit(BATCH_SIZE)
                )
                due_reminders = result.scalars().all()

                for r in due_reminders:
                    try:
                        await _send(bot, r)
                        _advance(r, now)
                    except TelegramRetryAfter as e:
                        # Telegram limitiga yetdik — qolganlarini keyingi aylanishga qoldiramiz
                        logger.warning(f"Telegram flood limit: {e.retry_after}s kutiladi.")
                        await session.commit()
                        await asyncio.sleep(e.retry_after)
                        break
                    except (TelegramNetworkError, TelegramServerError) as e:
                        # Vaqtinchalik tarmoq xatosi — keyinroq qayta urinamiz (status pending qoladi)
                        logger.warning(f"Eslatma {r.id} vaqtinchalik xato tufayli yuborilmadi: {e}")
                    except TelegramForbiddenError:
                        logger.warning(f"Foydalanuvchi {r.user_id} botni bloklagan. Eslatma yakunlandi.")
                        r.status = "completed"
                        r.completed_at = now
                    except TelegramBadRequest as e:
                        # Doimiy xato (masalan, fayl topilmadi). Cheksiz qayta urinish (spam) bo'lmasligi uchun
                        # eslatma keyingi davrga o'tkaziladi yoki "notified" deb belgilanadi.
                        logger.error(f"Eslatma {r.id} yuborilmadi (user: {r.user_id}): {e}")
                        _advance(r, now)
                    except Exception as e:
                        logger.exception(f"Eslatma {r.id} yuborishda kutilmagan xatolik: {e}")
                        _advance(r, now)
                    # Telegram limitlari: sekundiga ~30 xabar
                    await asyncio.sleep(0.05)

                await session.commit()

            # 7 kun o'tgan bajarilgan eslatmalarni tozalash (har 10 daqiqada bir marta)
            if last_cleanup_time is None or (now - last_cleanup_time).total_seconds() > 600:
                seven_days_ago = now - timedelta(days=7)
                async with async_session_maker() as session:
                    clean_res = await session.execute(
                        delete(Reminder).where(
                            Reminder.status == "completed",
                            Reminder.completed_at <= seven_days_ago
                        )
                    )
                    await session.commit()
                    if clean_res.rowcount and clean_res.rowcount > 0:
                        logger.info(f"7 kundan oshgan {clean_res.rowcount} ta bajarilgan eslatma tozalandi.")
                last_cleanup_time = now

        except asyncio.CancelledError:
            logger.info("Reminder Worker to'xtatildi.")
            break
        except Exception as e:
            logger.exception(f"Reminder Worker xatoligi: {e}")

        try:
            await asyncio.sleep(check_interval)
        except asyncio.CancelledError:
            logger.info("Reminder Worker to'xtatildi.")
            break
