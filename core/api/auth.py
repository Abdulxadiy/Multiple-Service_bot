import hmac
import hashlib
import json
import logging
import time
from urllib.parse import parse_qsl
from typing import Optional
from fastapi import Header, HTTPException, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from core.database.session import async_session_maker
from core.database.models import User

logger = logging.getLogger("api.auth")

async def get_db_session():
    """FastAPI uchun async session dependency"""
    async with async_session_maker() as session:
        yield session

def validate_telegram_init_data(init_data: str, bot_token: str) -> dict:
    """
    Telegram WebApp initData ni HMAC-SHA256 orqali tekshirish.
    Telegram rasmiy standarti:
    secret_key = HMAC_SHA256('WebAppData', bot_token)
    hash = HMAC_SHA256(secret_key, data_check_string)
    """
    if not init_data:
        raise ValueError("init_data bo'sh")
    if len(init_data) > 4096:
        raise ValueError("init_data juda uzun")
    if not bot_token:
        raise ValueError("BOT_TOKEN sozlanmagan")

    # QSL orqali parametrlarni ajratib olamiz
    parsed_data = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed_data.pop("hash", None)

    if not received_hash:
        raise ValueError("hash topilmadi")

    # Ma'lumotlarni alfavit bo'yicha saralash
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed_data.items()))

    # Secret key yaratish
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Hash mos kelmadi (soxta so'rov)")

    # Auth date tekshiruvi: eski (o'g'irlangan) initData bilan qayta foydalanishni cheklash
    try:
        auth_date = int(parsed_data.get("auth_date", 0))
    except ValueError:
        raise ValueError("auth_date yaroqsiz")
    age = time.time() - auth_date
    if auth_date <= 0 or age > settings.INIT_DATA_MAX_AGE or age < -300:
        raise ValueError("init_data muddati tugagan")

    user_raw = parsed_data.get("user")
    if not user_raw:
        raise ValueError("user ma'lumoti yo'q")

    try:
        user_data = json.loads(user_raw)
    except json.JSONDecodeError:
        raise ValueError("user formati yaroqsiz JSON")

    return user_data

async def get_current_user(
    x_telegram_init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data"),
    authorization: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_db_session)
) -> User:
    """
    Mini Appdan kelgan har bir so'rovni tekshirib, bazadagi User obyektini qaytaruvchi Dependency.
    """
    init_data = x_telegram_init_data
    if not init_data and authorization and authorization.startswith("Bearer "):
        init_data = authorization[7:].strip()

    # Dasturlash / test muhitida qulaylik uchun (dev mode). Productionda HECH QACHON ishlamaydi.
    if not settings.is_production and not init_data:
        # Dev rejimida test foydalanuvchisi
        dev_id = 99999999
        result = await session.execute(select(User).where(User.telegram_id == dev_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(telegram_id=dev_id, username="dev_test_user")
            session.add(user)
            await session.commit()
            await session.refresh(user)
        return user

    if not init_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentifikatsiya ma'lumotlari (X-Telegram-Init-Data) yuborilmadi."
        )

    try:
        tg_user = validate_telegram_init_data(init_data, settings.BOT_TOKEN)
        telegram_id = int(tg_user["id"])
    except Exception as e:
        logger.info("Mini App autentifikatsiyasi rad etildi: %s", e)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram autentifikatsiyasi muvaffaqiyatsiz. Mini App ni Telegram ichidan qayta oching."
        )

    username = tg_user.get("username")
    if username is not None:
        username = str(username)[:255]

    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if not user:
        # Yangi foydalanuvchi bo'lsa avtomatik ro'yxatga olish
        user = User(telegram_id=telegram_id, username=username)
        session.add(user)
        try:
            await session.commit()
        except IntegrityError:
            # Parallel so'rov allaqachon yaratgan
            await session.rollback()
            result = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = result.scalar_one()
        await session.refresh(user)
    elif user.username != username:
        user.username = username
        await session.commit()
        await session.refresh(user)

    return user
