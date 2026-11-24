import hmac
import hashlib
import json
import time
from urllib.parse import parse_qsl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from config.settings import settings
from core.database.models import User

async def get_dev_user(session: AsyncSession) -> User:
    dev_id = 99999999
    result = await session.execute(select(User).where(User.telegram_id == dev_id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(telegram_id=dev_id, username="dev_test_user")
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user
