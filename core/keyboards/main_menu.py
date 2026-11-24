from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    WebAppInfo
)
from config.settings import settings

def get_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Asosiy menyu doimiy tugmalari"""
    keyboard = []
    if settings.MINI_APP_URL:
        keyboard.append([KeyboardButton(text="📱 Mini Appni ochish", web_app=WebAppInfo(url=settings.MINI_APP_URL))])
    keyboard.append([KeyboardButton(text="🎛 Xizmatlar")])
    keyboard.append([KeyboardButton(text="⚙️ Sozlamalar"), KeyboardButton(text="ℹ️ Yordam")])
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        input_field_placeholder="Quyidagi menyulardan birini tanlang..."
    )

def get_services_inline_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton(text="🔐 Login va Parollar", callback_data="svc:passwords")],
        [InlineKeyboardButton(text="📝 Eslatmalar va Bildirishnomalar", callback_data="svc:reminders")],
        [InlineKeyboardButton(text="💰 Moliya va Hamyon", callback_data="svc:finance")],
        [InlineKeyboardButton(text="💱 Valyuta kurslari (CBU)", callback_data="svc:currency")],
        [InlineKeyboardButton(text="🏠 Asosiy menyu", callback_data="nav:home")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)
