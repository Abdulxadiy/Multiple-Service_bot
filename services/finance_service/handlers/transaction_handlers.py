from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy import select

from core.database.session import async_session_maker
from core.database.models import User, Wallet, Transaction, FinanceCategory
from services.finance_service.states import FinanceState
from services.finance_service.keyboards import (
    get_cancel_keyboard,
    get_skip_note_keyboard,
    get_skip_category_name_keyboard,
    get_categories_keyboard,
    get_wallets_keyboard,
    get_finance_main_keyboard
)
from services.finance_service.utils import (
    format_money,
    parse_money_input,
    detect_category,
    get_user_finance_categories,
    sanitize_category_name,
    adjust_wallet_balance,
    signed_amount,
)
from services.finance_service.handlers.menu_handlers import ensure_default_wallets
from utils.text import h, hc

# Bitta tranzaksiya uchun maksimal summa (xato kiritishlardan himoya)
MAX_AMOUNT = 10**15
MAX_NOTE = 255

transaction_router = Router(name="finance_transaction_router")

@transaction_router.callback_query(F.data.in_(["fin:add_income", "fin:add_expense"]))
async def handle_start_transaction(callback: CallbackQuery, state: FSMContext):
    t_type = "income" if callback.data == "fin:add_income" else "expense"
    await state.clear()
    await state.set_state(FinanceState.waiting_for_amount)
    await state.update_data(transaction_type=t_type)
    await callback.answer()

    label = "🟢 <b>Kirim (Daromad)</b>" if t_type == "income" else "🔴 <b>Chiqim (Xarajat)</b>"
    text = (
        f"{label} qo'shish:\n\n"
        "Summani kiriting (masalan: <code>35000</code> yoki <code>50k</code> yoki <code>1.5 mln</code>):"
    )
    await callback.message.edit_text(text, reply_markup=get_cancel_keyboard(), parse_mode="HTML")

@transaction_router.message(FinanceState.waiting_for_amount, F.text)
async def process_amount(message: Message, state: FSMContext):
    amount, note, parsed_type = parse_money_input(message.text)
    if not amount or amount <= 0 or amount > MAX_AMOUNT:
        await message.answer(
            "⚠️ Summa noto'g'ri kiritildi. Iltimos, raqamlar bilan yozing (masalan: <code>45000</code> yoki <code>50k</code>):",
            reply_markup=get_cancel_keyboard(),
            parse_mode="HTML"
        )
        return

    data = await state.get_data()
    t_type = data.get("transaction_type", parsed_type)

    await state.update_data(amount=amount, preliminary_note=note)

    # Hamyonlarni olish
    async with async_session_maker() as session:
        wallets = await ensure_default_wallets(session, message.from_user.id, message.from_user.username)

    await state.set_state(FinanceState.waiting_for_wallet)
    text = (
        f"💵 <b>Summa:</b> {format_money(amount)}\n\n"
        "Qaysi hamyondan amalga oshirilmoqda?"
    )
    await message.answer(text, reply_markup=get_wallets_keyboard(wallets), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_wallet, F.data.startswith("fin_sel_w:"))
async def process_wallet_selection(callback: CallbackQuery, state: FSMContext):
    wallet_id = int(callback.data.split(":")[1])
    async with async_session_maker() as session:
        wallet = await session.get(Wallet, wallet_id)
    if not wallet or wallet.user_id != callback.from_user.id:
        await callback.answer("Hamyon topilmadi.", show_alert=True)
        return
    await callback.answer()
    await state.update_data(wallet_id=wallet_id)

    data = await state.get_data()
    t_type = data.get("transaction_type", "expense")

    async with async_session_maker() as session:
        user_categories = await get_user_finance_categories(session, callback.from_user.id, t_type)

    await state.set_state(FinanceState.waiting_for_category)
    text = "📂 <b>Kategoriyani tanlang:</b>"
    await callback.message.edit_text(text, reply_markup=get_categories_keyboard(user_categories, t_type), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_category, F.data == "fin_cat_other")
async def process_other_category_clicked(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(FinanceState.waiting_for_new_category_name)

    data = await state.get_data()
    t_type = data.get("transaction_type", "expense")
    t_label = "daromad" if t_type == "income" else "xarajat"

    text = (
        f"🏷 <b>Yangi {t_label} kategoriyasi nomini kiriting:</b>\n\n"
        "Masalan: <i>Kutubxona</i>, <i>Kantselyariya</i> yoki <i>Kredit</i>.\n\n"
        "Nom kiritmasdan o'tkazib yuborish ham mumkin:"
    )
    await callback.message.edit_text(text, reply_markup=get_skip_category_name_keyboard(), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_new_category_name, F.data == "fin_cat_other:skip")
async def process_skip_new_category_name(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    t_type = data.get("transaction_type", "expense")
    default_cat_name = "🔄 Boshqa daromad" if t_type == "income" else "🔄 Boshqa xarajat"

    await state.update_data(category=default_cat_name)
    await state.set_state(FinanceState.waiting_for_note)

    text = (
        f"📂 <b>Kategoriya:</b> {h(default_cat_name)}\n\n"
        "✍️ <b>Izoh kiritasizmi?</b>\n\n"
        "Masalan: «Oila uchun bozorlik» yoki «Tushlik do'stlar bilan».\n"
        "Izohsiz saqlash uchun pastdagi tugmani bosing:"
    )
    await callback.message.edit_text(text, reply_markup=get_skip_note_keyboard(), parse_mode="HTML")

@transaction_router.message(FinanceState.waiting_for_new_category_name, F.text)
async def process_new_category_name_entered(message: Message, state: FSMContext):
    data = await state.get_data()
    t_type = data.get("transaction_type", "expense")
    user_id = message.from_user.id
    cat_name = sanitize_category_name(message.text)

    # Foydalanuvchining kategoriyalariga qo'shamiz (DB ga saqlaymiz)
    async with async_session_maker() as session:
        existing = await session.execute(
            select(FinanceCategory).where(
                FinanceCategory.user_id == user_id,
                FinanceCategory.type == t_type,
                FinanceCategory.name == cat_name
            )
        )
        if not existing.scalar_one_or_none():
            new_cat = FinanceCategory(user_id=user_id, type=t_type, name=cat_name)
            session.add(new_cat)
            await session.commit()

    await state.update_data(category=cat_name)
    await state.set_state(FinanceState.waiting_for_note)

    text = (
        f"✅ Yangi kategoriya <b>«{h(cat_name)}»</b> ro'yxatingizga qo'shildi!\n\n"
        "✍️ <b>Izoh kiritasizmi?</b>\n\n"
        "Masalan: «Oila uchun bozorlik» yoki «Tushlik do'stlar bilan».\n"
        "Izohsiz saqlash uchun pastdagi tugmani bosing:"
    )
    await message.answer(text, reply_markup=get_skip_note_keyboard(), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_category, F.data.startswith("fin_cat_id:"))
async def process_category_by_id_selection(callback: CallbackQuery, state: FSMContext):
    cat_id = int(callback.data.split(":")[1])
    await callback.answer()

    async with async_session_maker() as session:
        cat = await session.get(FinanceCategory, cat_id)
        if cat and cat.user_id == callback.from_user.id:
            cat_name = cat.name
        else:
            data = await state.get_data()
            cat_name = "🔄 Boshqa daromad" if data.get("transaction_type") == "income" else "🔄 Boshqa xarajat"

    await state.update_data(category=cat_name)
    await state.set_state(FinanceState.waiting_for_note)

    text = (
        f"📂 <b>Kategoriya:</b> {h(cat_name)}\n\n"
        "✍️ <b>Izoh kiritasizmi?</b>\n\n"
        "Masalan: «Oila uchun bozorlik» yoki «Tushlik do'stlar bilan».\n"
        "Izohsiz saqlash uchun pastdagi tugmani bosing:"
    )
    await callback.message.edit_text(text, reply_markup=get_skip_note_keyboard(), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_category, F.data.startswith("fin_cat:"))
async def process_category_legacy_selection(callback: CallbackQuery, state: FSMContext):
    cat_name = callback.data.split(":", 1)[1][:50]
    await callback.answer()
    await state.update_data(category=cat_name)
    await state.set_state(FinanceState.waiting_for_note)

    text = (
        f"📂 <b>Kategoriya:</b> {h(cat_name)}\n\n"
        "✍️ <b>Izoh kiritasizmi?</b>\n\n"
        "Masalan: «Oila uchun bozorlik» yoki «Tushlik do'stlar bilan».\n"
        "Izohsiz saqlash uchun pastdagi tugmani bosing:"
    )
    await callback.message.edit_text(text, reply_markup=get_skip_note_keyboard(), parse_mode="HTML")

@transaction_router.callback_query(FinanceState.waiting_for_note, F.data == "fin_note:skip")
async def process_skip_note(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await save_transaction(callback.message, state, note=None, is_callback=True)

@transaction_router.message(FinanceState.waiting_for_note, F.text)
async def process_note_text(message: Message, state: FSMContext):
    note = message.text.strip()
    if len(note) > MAX_NOTE:
        await message.answer(f"⚠️ Izoh {MAX_NOTE} belgidan oshmasligi kerak. Qisqaroq yozing:")
        return
    await save_transaction(message, state, note=note or None, is_callback=False)

async def save_transaction(message: Message, state: FSMContext, note: str | None, is_callback: bool = False):
    """Tranzaksiyani bazaga saqlash va hamyon balansini yangilash"""
    data = await state.get_data()
    await state.clear()

    user_id = message.chat.id
    amount = data.get("amount")
    t_type = data.get("transaction_type")
    wallet_id = data.get("wallet_id")
    category = data.get("category")
    if not amount or t_type not in ("income", "expense") or not category:
        await message.answer("⚠️ Jarayon muddati tugagan. Iltimos, qaytadan boshlang.", reply_markup=get_finance_main_keyboard())
        return

    async with async_session_maker() as session:
        wallet = await session.get(Wallet, wallet_id) if wallet_id else None
        if not wallet or wallet.user_id != user_id:
            # XAVFSIZLIK: faqat o'z hamyoni. Topilmasa asosiy hamyon olinadi
            wallets = await ensure_default_wallets(session, user_id, None)
            wallet = next((w for w in wallets if w.is_default), wallets[0])

        tx = Transaction(
            user_id=user_id,
            wallet_id=wallet.id,
            type=t_type,
            amount=amount,
            category=category,
            note=note
        )
        session.add(tx)
        new_balance = await adjust_wallet_balance(session, wallet.id, signed_amount(t_type, amount))
        await session.commit()
        wallet_name = wallet.name

    type_icon = "🟢 Kirim" if t_type == "income" else "🔴 Chiqim"
    sign = "+" if t_type == "income" else "-"
    note_line = f"\n📝 <b>Izoh:</b> {h(note)}" if note else ""

    success_text = (
        f"✅ <b>{type_icon} muvaffaqiyatli saqlandi!</b>\n\n"
        f"💵 <b>Miqdor:</b> <code>{sign}{format_money(amount)}</code>\n"
        f"📂 <b>Kategoriya:</b> {h(category)}\n"
        f"💳 <b>Hamyon:</b> {h(wallet_name)} (Qoldiq: <code>{format_money(new_balance)}</code>)"
        f"{note_line}"
    )

    if is_callback:
        await message.edit_text(success_text, reply_markup=get_finance_main_keyboard(), parse_mode="HTML")
    else:
        await message.answer(success_text, reply_markup=get_finance_main_keyboard(), parse_mode="HTML")

# Tezkor kiritish (Smart Quick Input) — faqat hech qanday jarayon (FSM holati) bo'lmaganda.
# StateFilter(None) filtr darajasida: boshqa jarayondagi xabarlarni "yutib" yubormaydi.
# Valyuta so'zlari bilan tugaydigan xabarlar ("100 usd") valyuta kalkulyatoriga qoldiriladi.
QUICK_MONEY_RE = (
    r"^(\+)?\s*\d+(?:[\s.,]\d+)*\s*(k|ming|mln)?"
    r"(?!\s*(?:\$|usd|dollar|доллар|eur|euro|yevro|евро|rub|rubl|рубл|€|₽)\s*$)(?:\s+.+)?$"
)

@transaction_router.message(StateFilter(None), F.text.regexp(QUICK_MONEY_RE, flags=2))
async def handle_quick_money_input(message: Message, state: FSMContext):
    amount, note, t_type = parse_money_input(message.text)
    if not amount or amount <= 0 or amount > MAX_AMOUNT:
        return
    if note and len(note) > MAX_NOTE:
        note = note[:MAX_NOTE]

    category = detect_category(note, t_type)

    async with async_session_maker() as session:
        wallets = await ensure_default_wallets(session, message.from_user.id, message.from_user.username)
        wallet = next((w for w in wallets if w.is_default), wallets[0])

        if not note:
            # Izohsiz yalang'och son (masalan tasodifan yozilgan PIN yoki telefon raqami) darhol
            # saqlanmaydi — avval tasdiqlash so'raladi.
            await state.update_data(
                amount=amount, transaction_type=t_type, category=category,
                wallet_id=wallet.id, voice_note=None
            )
            type_icon = "🟢 Kirim" if t_type == "income" else "🔴 Chiqim"
            await message.answer(
                f"❓ <b>{format_money(amount)}</b> {type_icon.lower()} sifatida "
                f"<b>{h(wallet.name)}</b> hamyoniga yozilsinmi?\n"
                f"📂 Kategoriya: {h(category)}\n\n"
                "<i>Maslahat: izoh bilan yozsangiz (masalan <code>35000 tushlik</code>) darhol saqlanadi.</i>",
                reply_markup=get_voice_finance_confirmation_keyboard(),
                parse_mode="HTML"
            )
            return

        tx = Transaction(
            user_id=message.from_user.id,
            wallet_id=wallet.id,
            type=t_type,
            amount=amount,
            category=category,
            note=note
        )
        session.add(tx)
        new_balance = await adjust_wallet_balance(session, wallet.id, signed_amount(t_type, amount))
        await session.commit()
        wallet_name = wallet.name

    type_icon = "🟢 Kirim" if t_type == "income" else "🔴 Chiqim"
    sign = "+" if t_type == "income" else "-"
    note_line = f"\n📝 <b>Izoh:</b> {h(note)}" if note else ""

    text = (
        f"⚡️ <b>{type_icon} qayd etildi:</b>\n\n"
        f"💵 <b>Miqdor:</b> <code>{sign}{format_money(amount)}</code>\n"
        f"📂 <b>Kategoriya:</b> {h(category)}\n"
        f"💳 <b>Hamyon:</b> {h(wallet_name)} (Qoldiq: <code>{format_money(new_balance)}</code>)"
        f"{note_line}"
    )
    await message.answer(text, reply_markup=get_finance_main_keyboard(), parse_mode="HTML")

from services.reminder_service.stt import download_and_transcribe
from services.finance_service.utils import extract_financial_from_text
from services.finance_service.keyboards import get_voice_finance_confirmation_keyboard

@transaction_router.message(StateFilter(None, FinanceState.waiting_for_amount), F.voice)
async def handle_voice_finance_input(message: Message, state: FSMContext):
    """Ovozli xabar orqali xarajat yoki daromadni kiritish"""
    status_msg = await message.answer(
        "⏳ <i>Ovozingiz tinglanmoqda va tahlil qilinmoqda...</i>",
        parse_mode="HTML"
    )

    transcribed_text, error = await download_and_transcribe(message)

    if not transcribed_text:
        await status_msg.edit_text(
            f"⚠️ <b>{h(error)}</b>" if error else
            "⚠️ <b>Ovozingizni aniqlab bo'lmadi.</b>\n\n"
            "Iltimos, shovqinsizroq joyda biroz balandroq va aniqroq gapirib ko'ring yoki matn sifatida yozing.",
            reply_markup=get_finance_main_keyboard(),
            parse_mode="HTML"
        )
        return

    amount, t_type, category, note = extract_financial_from_text(transcribed_text)

    async with async_session_maker() as session:
        wallets = await ensure_default_wallets(session, message.from_user.id, message.from_user.username)
        wallet = next((w for w in wallets if w.is_default), wallets[0])

    if not amount or amount <= 0 or amount > MAX_AMOUNT:
        # Summa aniqlanmadi, lekin mavzu tushunildi
        await state.set_state(FinanceState.waiting_for_amount)
        await state.update_data(
            transaction_type=t_type,
            category=category,
            preliminary_note=transcribed_text[:MAX_NOTE],
            wallet_id=wallet.id
        )
        await status_msg.edit_text(
            f"🎙 <b>Ovozingiz:</b> «<i>{hc(transcribed_text, 500)}</i>»\n"
            f"📂 <b>Kategoriya:</b> {h(category)}\n\n"
            "⚠️ <i>Lekin qancha summa ekanligi aniqlanmadi.</i>\n\n"
            "Summani yozing (masalan: <code>35000</code> yoki <code>50k</code>):",
            reply_markup=get_cancel_keyboard(),
            parse_mode="HTML"
        )
        return

    # Summa muvaffaqiyatli aniqlandi -> Tasdiqlashni so'raymiz
    await state.update_data(
        amount=amount,
        transaction_type=t_type,
        category=category,
        wallet_id=wallet.id,
        voice_note=transcribed_text[:MAX_NOTE]
    )

    type_icon = "🟢 Kirim" if t_type == "income" else "🔴 Chiqim"
    sign = "+" if t_type == "income" else "-"

    confirm_text = (
        "🎙 <b>Ovozli xabaringiz tushunildi:</b>\n\n"
        f"🗣 «<i>{hc(transcribed_text, 500)}</i>»\n\n"
        f"💵 <b>Miqdor:</b> <code>{sign}{format_money(amount)}</code>\n"
        f"📊 <b>Turi:</b> {type_icon}\n"
        f"📂 <b>Kategoriya:</b> {h(category)}\n"
        f"💳 <b>Hamyon:</b> {h(wallet.name)}\n\n"
        "❓ <b>Hamyonga saqlansinmi?</b>"
    )
    await status_msg.edit_text(confirm_text, reply_markup=get_voice_finance_confirmation_keyboard(), parse_mode="HTML")

@transaction_router.callback_query(F.data == "fin_v_save")
async def handle_voice_finance_save(callback: CallbackQuery, state: FSMContext):
    """Ovozli kiritilgan moliyani tasdiqlash va saqlash"""
    data = await state.get_data()
    if not data or "amount" not in data:
        await callback.answer("Ma'lumot topilmadi.", show_alert=True)
        return

    await state.clear()
    await callback.answer("✅ Saqlandi!")

    user_id = callback.from_user.id
    amount = data["amount"]
    t_type = data.get("transaction_type", "expense")
    wallet_id = data.get("wallet_id")
    category = data.get("category") or ("🔄 Boshqa daromad" if t_type == "income" else "🔄 Boshqa xarajat")
    note = data.get("voice_note")

    async with async_session_maker() as session:
        wallet = await session.get(Wallet, wallet_id) if wallet_id else None
        if not wallet or wallet.user_id != user_id:
            wallets = await ensure_default_wallets(session, user_id, callback.from_user.username)
            wallet = next((w for w in wallets if w.is_default), wallets[0])

        tx = Transaction(
            user_id=user_id,
            wallet_id=wallet.id,
            type=t_type,
            amount=amount,
            category=category,
            note=note
        )
        session.add(tx)
        new_balance = await adjust_wallet_balance(session, wallet.id, signed_amount(t_type, amount))
        await session.commit()
        wallet_name = wallet.name

    type_icon = "🟢 Kirim" if t_type == "income" else "🔴 Chiqim"
    sign = "+" if t_type == "income" else "-"
    note_line = f"\n📝 <b>Izoh:</b> «<i>{h(note)}</i>»" if note else ""

    success_text = (
        f"✅ <b>{type_icon} muvaffaqiyatli saqlandi!</b>\n\n"
        f"💵 <b>Miqdor:</b> <code>{sign}{format_money(amount)}</code>\n"
        f"📂 <b>Kategoriya:</b> {h(category)}\n"
        f"💳 <b>Hamyon:</b> {h(wallet_name)} (Qoldiq: <code>{format_money(new_balance)}</code>)"
        f"{note_line}"
    )
    await callback.message.edit_text(success_text, reply_markup=get_finance_main_keyboard(), parse_mode="HTML")
