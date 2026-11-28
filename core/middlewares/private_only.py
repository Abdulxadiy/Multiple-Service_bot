from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery


class PrivateChatOnlyMiddleware(BaseMiddleware):
    """Bot faqat shaxsiy (private) chatda ishlaydi.

    Guruhga qo'shilgan bo'lsa, parollar, balans va eslatmalar boshqa a'zolarga
    ko'rinib qolmasligi uchun guruhdagi barcha xabar va tugmalar e'tiborsiz qoldiriladi.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        chat = None
        if isinstance(event, Message):
            chat = event.chat
        elif isinstance(event, CallbackQuery) and event.message is not None:
            chat = event.message.chat
        if chat is not None and chat.type != "private":
            if isinstance(event, CallbackQuery):
                try:
                    await event.answer("Bot faqat shaxsiy chatda ishlaydi.", show_alert=True)
                except Exception:
                    pass
            return None
        return await handler(event, data)
