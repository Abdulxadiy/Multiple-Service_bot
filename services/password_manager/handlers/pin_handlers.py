from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from core.database.session import async_session_maker
from core.database.models import User
from utils.crypto import hash_secret, generate_recovery_code
from utils.security import (
    verify_user_pin,
    check_secret_with_lockout,
    get_lock_status,
    validate_new_pin,
    revoke_all_vault_sessions,
    bot_lock,
)
from core.tasks.cleaner import register_auto_delete_message
from services.password_manager.states import (
    PINSetupStates,
    PINChangeStates,
    PINRecoveryStates,
    RecoveryCodeStates,
)
from services.password_manager.keyboards import get_pin_recovery_options_keyboard

pin_router = Router(name="pin_router")


async def _safe_delete(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


def _locked_text(minutes: int) -> str:
    return (
        "⏳ <b>Xavfsizlik blokirovkasi!</b>\n\n"
        "PIN yoki tiklash kodi bir necha marta noto'g'ri kiritilgan. "
        f"Iltimos, <b>{minutes} daqiqa</b>dan so'ng qayta urinib ko'ring."
    )


async def _send_recovery_code(message: Message, code: str, title: str) -> None:
    sent = await message.answer(
        f"{title}\n\n"
        f"🔑 <b>Sizning shaxsiy Tiklash Kodingiz:</b>\n"
        f"<code>{code}</code>\n\n"
        "⚠️ <b>Juda muhim:</b> ushbu kodni xavfsiz joyga (qog'ozga yoki boshqa parol menejeriga) yozib qo'ying. "
        "PIN-kodni unutsangiz, faqat shu kod yordamida tiklay olasiz.\n\n"
        "<i>Xavfsizlik uchun bu xabar 20 daqiqadan so'ng o'chiriladi.</i>",
        parse_mode="HTML",
    )
    await register_auto_delete_message(chat_id=sent.chat.id, message_id=sent.message_id, minutes=20)


# --- PIN O'RNATISH (SETUP) — faqat PIN hali yo'q bo'lsa ---

@pin_router.callback_query(F.data == "settings:set_pin")
async def start_set_pin(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    async with async_session_maker() as session:
        user = await session.get(User, callback.from_user.id)
        has_pin = bool(user and user.pin_hash)

    if has_pin:
        # XAVFSIZLIK: PIN mavjud bo'lsa, eski PIN so'ralmasdan yangisini o'rnatib bo'lmaydi
        await state.set_state(PINChangeStates.waiting_for_old_pin)
        await callback.message.answer(
            "🔒 Sizda PIN-kod allaqachon o'rnatilgan.\nO'zgartirish uchun amaldagi PIN-kodingizni kiriting:"
        )
        return

    await state.set_state(PINSetupStates.waiting_for_new_pin)
    text = (
        "🛡 <b>Yangi PIN-kod o'rnatish</b>\n\n"
        "Iltimos, 4–20 belgidan iborat PIN-kod kiriting:\n"
        "<i>(Raqamlar yoki harflar. Mini App klaviaturasida faqat raqamlar bor, shuning uchun raqamli PIN qulayroq)</i>"
    )
    await callback.message.answer(text, parse_mode="HTML")


@pin_router.message(PINSetupStates.waiting_for_new_pin)
async def process_new_pin(message: Message, state: FSMContext):
    pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    error = validate_new_pin(pin)
    if error:
        await message.answer(f"⚠️ {error} Qaytadan kiriting:")
        return

    await state.update_data(new_pin_hash=hash_secret(pin))
    await state.set_state(PINSetupStates.waiting_for_confirm_pin)
    await message.answer("🔁 Tasdiqlash uchun PIN-kodni qayta kiriting:")


@pin_router.message(PINSetupStates.waiting_for_confirm_pin)
async def process_confirm_pin(message: Message, state: FSMContext):
    from utils.crypto import verify_secret
    confirm_pin = message.text.strip() if message.text else ""
    data = await state.get_data()
    await _safe_delete(message)

    if not verify_secret(confirm_pin, data.get("new_pin_hash", "")):
        await message.answer("❌ PIN-kodlar mos kelmadi! Boshidan urinib ko'ring.\nYangi PIN kiriting:")
        await state.set_state(PINSetupStates.waiting_for_new_pin)
        return

    raw_recovery_code = generate_recovery_code()
    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if not user:
            await state.clear()
            await message.answer("❌ Foydalanuvchi topilmadi. /start buyrug'ini bosing.")
            return
        if user.pin_hash:
            # Parallel oqimda allaqachon o'rnatilgan bo'lsa — ustidan yozmaymiz
            await state.clear()
            await message.answer("⚠️ PIN-kod allaqachon o'rnatilgan. O'zgartirish uchun ⚙️ Sozlamalardan foydalaning.")
            return
        user.pin_hash = hash_secret(confirm_pin)
        user.recovery_code_hash = hash_secret(raw_recovery_code)
        await session.commit()

    await state.clear()
    await _send_recovery_code(message, raw_recovery_code, "✅ <b>PIN-kod muvaffaqiyatli o'rnatildi!</b>")


# --- PIN O'ZGARTIRISH (CHANGE PIN) ---

@pin_router.callback_query(F.data == "settings:change_pin")
async def start_change_pin(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(PINChangeStates.waiting_for_old_pin)
    await callback.message.answer("🔒 Amaldagi eski PIN-kodingizni kiriting:")


@pin_router.message(PINChangeStates.waiting_for_old_pin)
async def process_old_pin(message: Message, state: FSMContext):
    pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if not user or not user.pin_hash:
            await state.clear()
            await message.answer("ℹ️ Sizda PIN-kod o'rnatilmagan. ⚙️ Sozlamalardan PIN o'rnating.")
            return
        result = await verify_user_pin(session, user, pin)

    if not result.ok:
        await state.clear()
        if result.locked:
            await message.answer(_locked_text(result.wait_minutes), parse_mode="HTML")
        else:
            await message.answer(
                f"❌ <b>Eski PIN-kod noto'g'ri!</b> (Qolgan urinishlar: {result.attempts_left} ta)\n"
                "Amaliyot bekor qilindi.",
                parse_mode="HTML",
            )
        return

    await state.set_state(PINChangeStates.waiting_for_new_pin)
    await message.answer("🆕 Endi yangi PIN-kodni kiriting (4–20 belgi):")


@pin_router.message(PINChangeStates.waiting_for_new_pin)
async def process_change_new_pin(message: Message, state: FSMContext):
    pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    error = validate_new_pin(pin)
    if error:
        await message.answer(f"⚠️ {error} Qaytadan kiriting:")
        return

    await state.update_data(new_pin_hash=hash_secret(pin))
    await state.set_state(PINChangeStates.waiting_for_confirm_new_pin)
    await message.answer("🔁 Yangi PIN-kodni tasdiqlash uchun qayta kiriting:")


@pin_router.message(PINChangeStates.waiting_for_confirm_new_pin)
async def process_change_confirm_pin(message: Message, state: FSMContext):
    from utils.crypto import verify_secret
    confirm_pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    data = await state.get_data()
    if not verify_secret(confirm_pin, data.get("new_pin_hash", "")):
        await message.answer("❌ Mos kelmadi! PIN o'zgartirish bekor qilindi.")
        await state.clear()
        return

    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if user:
            user.pin_hash = hash_secret(confirm_pin)
            await session.commit()
            await revoke_all_vault_sessions(session, user.telegram_id)
    bot_lock(message.from_user.id)

    await state.clear()
    await message.answer("✅ PIN-kodingiz muvaffaqiyatli o'zgartirildi! Mini App dagi ochiq seyf sessiyalari yopildi.")


# --- YANGI TIKLASH KODI OLISH (PIN talab qilinadi) ---

@pin_router.callback_query(F.data == "settings:new_recovery_code")
async def new_recovery_code_prompt(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    async with async_session_maker() as session:
        user = await session.get(User, callback.from_user.id)
    if not user or not user.pin_hash:
        await callback.message.answer("ℹ️ Avval PIN-kod o'rnating.")
        return
    await state.set_state(RecoveryCodeStates.waiting_for_pin)
    await callback.message.answer("🔒 Yangi tiklash kodini olish uchun amaldagi PIN-kodingizni kiriting:")


@pin_router.message(RecoveryCodeStates.waiting_for_pin)
async def process_pin_for_new_recovery_code(message: Message, state: FSMContext):
    pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    raw_recovery_code = generate_recovery_code()
    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if not user or not user.pin_hash:
            await state.clear()
            return
        result = await verify_user_pin(session, user, pin)
        if result.ok:
            user.recovery_code_hash = hash_secret(raw_recovery_code)
            await session.commit()

    await state.clear()
    if not result.ok:
        if result.locked:
            await message.answer(_locked_text(result.wait_minutes), parse_mode="HTML")
        else:
            await message.answer(f"❌ PIN-kod noto'g'ri. (Qolgan urinishlar: {result.attempts_left} ta)")
        return

    await _send_recovery_code(message, raw_recovery_code, "🔑 <b>Yangi Tiklash Kodi yaratildi (eski kod bekor qilindi).</b>")


# --- PIN TIKLASH (RECOVERY) ---

@pin_router.callback_query(F.data.startswith("pm:rec:start"))
async def start_recovery(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()
    text = (
        "❓ <b>PIN-kodni tiklash</b>\n\n"
        "PIN-kodni unutgan bo'lsangiz, uni PIN o'rnatganingizda berilgan maxfiy "
        "<b>Tiklash kodi</b> orqali tiklashingiz mumkin."
    )
    await callback.message.edit_text(text, reply_markup=get_pin_recovery_options_keyboard(), parse_mode="HTML")


@pin_router.callback_query(F.data == "pm:rec:by_code")
async def recovery_by_code_prompt(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    async with async_session_maker() as session:
        locked, remaining = await get_lock_status(session, callback.from_user.id)
    if locked:
        await callback.message.answer(_locked_text(max(1, (remaining + 59) // 60)), parse_mode="HTML")
        return
    await state.set_state(PINRecoveryStates.waiting_for_recovery_code)
    await callback.message.answer(
        "🔑 Iltimos, maxfiy <b>Tiklash kodingizni</b> kiriting (masalan, <code>ABCD-1234</code>):",
        parse_mode="HTML",
    )


@pin_router.callback_query(F.data == "pm:rec:by_cred")
async def recovery_by_cred_disabled(callback: CallbackQuery, state: FSMContext):
    # XAVFSIZLIK: "saqlangan parol orqali tiklash" o'chirildi — seyfdagi istalgan bitta
    # oddiy parolni bilish PIN-ni tiklash uchun yetarli bo'lib qolardi.
    await callback.answer("Bu usul xavfsizlik sababli o'chirildi. Tiklash kodidan foydalaning.", show_alert=True)


@pin_router.message(PINRecoveryStates.waiting_for_recovery_code)
async def process_recovery_by_code(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    await _safe_delete(message)

    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if not user or not user.recovery_code_hash:
            await state.clear()
            await message.answer("ℹ️ Sizda tiklash kodi o'rnatilmagan.")
            return
        result = await check_secret_with_lockout(session, user.telegram_id, code, user.recovery_code_hash)

    if not result.ok:
        if result.locked:
            await state.clear()
            await message.answer(_locked_text(result.wait_minutes), parse_mode="HTML")
        else:
            await message.answer(
                f"❌ Tiklash kodi noto'g'ri! (Qolgan urinishlar: {result.attempts_left} ta)\nQayta kiriting:"
            )
        return

    await state.update_data(recovery_verified=True)
    await state.set_state(PINRecoveryStates.waiting_for_new_pin)
    await message.answer("✅ Tiklash kodi tasdiqlandi!\n\nEndi yangi PIN-kodingizni kiriting (4–20 belgi):")


@pin_router.message(PINRecoveryStates.waiting_for_new_pin)
async def process_recovery_new_pin(message: Message, state: FSMContext):
    pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    error = validate_new_pin(pin)
    if error:
        await message.answer(f"⚠️ {error} Qaytadan kiriting:")
        return

    await state.update_data(new_pin_hash=hash_secret(pin))
    await state.set_state(PINRecoveryStates.waiting_for_confirm_new_pin)
    await message.answer("🔁 Yangi PIN-kodni tasdiqlash uchun qayta kiriting:")


@pin_router.message(PINRecoveryStates.waiting_for_confirm_new_pin)
async def process_recovery_confirm_pin(message: Message, state: FSMContext):
    from utils.crypto import verify_secret
    confirm_pin = message.text.strip() if message.text else ""
    await _safe_delete(message)

    data = await state.get_data()
    if not data.get("recovery_verified"):
        await state.clear()
        return
    if not verify_secret(confirm_pin, data.get("new_pin_hash", "")):
        await message.answer("❌ PIN-kodlar mos kelmadi! Yangi PIN-kodni qaytadan kiriting:")
        await state.set_state(PINRecoveryStates.waiting_for_new_pin)
        return

    new_recovery_code = generate_recovery_code()
    async with async_session_maker() as session:
        user = await session.get(User, message.from_user.id)
        if user:
            user.pin_hash = hash_secret(confirm_pin)
            # Ishlatilgan tiklash kodi bekor qilinadi va yangisi beriladi
            user.recovery_code_hash = hash_secret(new_recovery_code)
            await session.commit()
            await revoke_all_vault_sessions(session, user.telegram_id)
    bot_lock(message.from_user.id)

    await state.clear()
    await _send_recovery_code(
        message, new_recovery_code,
        "🎉 <b>PIN-kodingiz tiklandi!</b>\nEski tiklash kodi bekor qilindi, yangisi quyida:",
    )
