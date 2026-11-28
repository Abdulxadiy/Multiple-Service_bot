from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy import select
from core.database.session import async_session_maker
from core.database.models import User
from utils.text import hc
from config.settings import settings
from core.keyboards.main_menu import (
    get_main_reply_keyboard,
    get_services_inline_keyboard,
    get_settings_inline_keyboard
)

base_router = Router(name="base_router")

@base_router.message(CommandStart())
async def handle_start(message: Message, state: FSMContext):
    await state.clear()
    user_name = hc(message.from_user.first_name if message.from_user else "Foydalanuvchi", 64)
    welcome_text = (
        f"👋 Assalomu alaykum, <b>{user_name}</b>!\n\n"
        f"<b>Multiple-Service Bot</b>ga xush kelibsiz.\n"
        f"Ushbu bot orqali siz turli xil foydali xizmatlardan bitta joyda foydalanishingiz mumkin.\n\n"
        f"Hozirda faol xizmatlar:\n"
        f"🔐 <b>Login va Parollar Seyfi</b> (shaxsiy maxfiy xotira)\n"
        f"📝 <b>Eslatmalar va Bildirishnomalar</b> (reja va eslatmalar)\n"
        f"💰 <b>Moliya va Hamyon</b> (kirim-chiqim va balans hisobi)\n"
        f"💱 <b>Valyuta kurslari (CBU)</b> (Markaziy Bank rasmiy kurslari)\n\n"
        f"Boshlash uchun quyidagi menyulardan birini tanlang:"
    )
    await message.answer(
        welcome_text,
        reply_markup=get_main_reply_keyboard(),
        parse_mode="HTML"
    )

@base_router.message(F.text == "🎛 Xizmatlar")
async def handle_services_menu(message: Message, state: FSMContext):
    await state.clear()
    text = (
        "🎛 <b>Mavjud Xizmatlar Bo'limi:</b>\n\n"
        "Quyidagi xizmatlardan birini tanlang:"
    )
    await message.answer(text, reply_markup=get_services_inline_keyboard(), parse_mode="HTML")

@base_router.callback_query(F.data == "nav:home")
async def handle_nav_home(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.answer()
    text = (
        "🏠 <b>Asosiy menyu</b>\n\n"
        "Kerakli bo'limni tanlash uchun pastdagi tugmalardan foydalaning:"
    )
    await callback.message.edit_text(text, parse_mode="HTML")

@base_router.callback_query(F.data == "nav:services")
async def handle_nav_services(callback: CallbackQuery):
    await callback.answer()
    text = (
        "🎛 <b>Mavjud Xizmatlar Bo'limi:</b>\n\n"
        "Quyidagi xizmatlardan birini tanlang:"
    )
    await callback.message.edit_text(text, reply_markup=get_services_inline_keyboard(), parse_mode="HTML")

@base_router.message(F.text == "⚙️ Sozlamalar")
async def handle_settings_menu(message: Message, state: FSMContext):
    await state.clear()
    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == message.from_user.id)
        )
        user = result.scalar_one_or_none()
        has_pin = bool(user and user.pin_hash)

    status_pin = "✅ O'rnatilgan" if has_pin else "❌ O'rnatilmagan"
    text = (
        "⚙️ <b>Xavfsizlik va Sozlamalar Bo'limi:</b>\n\n"
        f"🛡 <b>PIN-kod holati:</b> {status_pin}\n\n"
        "Sozlamalarni o'zgartirish uchun quyidagi tugmalardan birini tanlang:"
    )
    await message.answer(text, reply_markup=get_settings_inline_keyboard(has_pin), parse_mode="HTML")

@base_router.callback_query(F.data.startswith("svc:soon_"))
async def handle_soon_services(callback: CallbackQuery):
    await callback.answer("⏳ Ushbu xizmat tez kunda taqdim etiladi!", show_alert=True)

@base_router.message(F.text == "ℹ️ Yordam")
@base_router.message(Command("help"))
async def handle_help_menu(message: Message):
    text = (
        "ℹ️ <b>Multiple-Service Bot haqida ma'lumot:</b>\n\n"
        "🔐 <b>Login va Parollar Seyfi:</b>\n"
        "• Parollar bazada shifrlangan holda (Fernet: AES + HMAC) saqlanadi.\n"
        "• Parollarni ko'rish va o'zgartirish uchun PIN-kod talab qilinadi.\n"
        f"• Ko'rilgan maxfiy login va parollar {settings.AUTO_DELETE_MINUTES} daqiqadan so'ng chatdan avto-o'chadi.\n\n"
        "📝 <b>Eslatmalar va Bildirishnomalar:</b>\n"
        "• Matn, ovozli xabar yoki rasm shaklida eslatma qo'shish.\n"
        "• O'z vaqtida bildirishnoma yuborish.\n"
        "• '✅ Bajarildi' bosilganda 7 kundan so'ng avtomatik tozalanadi.\n"
        "• '⏰ Keyinroq eslatilsin' orqali vaqtni surish imkoniyati.\n\n"
        "💰 <b>Moliya va Hamyon:</b>\n"
        "• Karta va Naqd pul hamyonlaridagi balansni yuritish.\n"
        "• Ovoz yoki matn orqali tezkor xarajat yozish (masalan: <code>35000 tushlik</code>).\n"
        "• Kunlik, haftalik va oylik hisobotlar va tahlil.\n\n"
        "💱 <b>Valyuta kurslari (CBU):</b>\n"
        "• O'zbekiston Markaziy Bankining rasmiy kurslari (USD, EUR, RUB, KZT, TRY).\n"
        "• Avtomatik yangilanish va qulay kalkulyator.\n\n"
        "Savol yoki takliflar uchun adminga murojaat qilishingiz mumkin."
    )
    await message.answer(text, parse_mode="HTML")


@base_router.message(Command("cancel"))
async def handle_cancel_command(message: Message, state: FSMContext):
    """Istalgan jarayonni bekor qilish"""
    await state.clear()
    await message.answer("❎ Joriy amal bekor qilindi.", reply_markup=get_main_reply_keyboard())
