from collections import OrderedDict
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser
from sqlalchemy.exc import IntegrityError
from core.database.session import async_session_maker
from core.database.models import User


class UserTrackingMiddleware(BaseMiddleware):
    """Har bir murojaat qilgan foydalanuvchini bazada avtomatik ro'yxatga olish.

    Har bir xabarda bazaga so'rov yubormaslik uchun yaqinda ko'rilgan foydalanuvchilar
    (id -> username) xotirada keshlanadi.
    """

    def __init__(self, cache_size: int = 10000):
        self._seen: "OrderedDict[int, str | None]" = OrderedDict()
        self._cache_size = cache_size

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        event_user: TgUser | None = data.get("event_from_user")
        if event_user and not event_user.is_bot:
            cached = self._seen.get(event_user.id, ...)
            if cached is ... or cached != event_user.username:
                await self._upsert(event_user)
                self._seen[event_user.id] = event_user.username
                self._seen.move_to_end(event_user.id)
                while len(self._seen) > self._cache_size:
                    self._seen.popitem(last=False)

        return await handler(event, data)

    @staticmethod
    async def _upsert(event_user: TgUser) -> None:
        async with async_session_maker() as session:
            user = await session.get(User, event_user.id)
            if not user:
                session.add(User(telegram_id=event_user.id, username=event_user.username))
                try:
                    await session.commit()
                except IntegrityError:
                    # Parallel update allaqachon yaratgan
                    await session.rollback()
            elif user.username != event_user.username:
                user.username = event_user.username
                await session.commit()
