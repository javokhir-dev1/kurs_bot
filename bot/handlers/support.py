from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.db_service import (
    get_user_by_telegram_id, create_support_message, count_open_support
)
from bot.keyboards.keyboards import support_keyboard, back_to_menu_keyboard, main_menu_keyboard
from bot.config import ADMIN_IDS

router = Router()

FAQ_TEXT = """❓ Ko'p so'raladigan savollar (FAQ)

<b>1. To'lovimni qildim, lekin kurs ochilmadi?</b>
Admin to'lovni tekshiradi va 1-24 soat ichida tasdiqlaydi. Kuting yoki @javokhir_dev_admin ga murojaat qiling.

<b>2. Kurs videolari yuklanmayapti?</b>
Internet aloqangizni tekshiring. Muammo davom etsa admin bilan bog'laning.

<b>3. Kurs qancha vaqtga ochiq bo'ladi?</b>
Kurs abadiy saqlanadi, umr bo'yi foydalanishingiz mumkin.

<b>4. To'lov orqali qaysi kartaga o'tkazish kerak?</b>
Botga \"/start\" yuboring va \"Kursni sotib olish\" tugmasini bosganingizda karta raqami ko'rsatiladi.

<b>5. Guruhga a'zo bo'lish kerakmi?</b>
Guruhga a'zo bo'lish ixtiyoriy, lekin yangiliklar uchun tavsiya etiladi."""


class SupportStates(StatesGroup):
    waiting_message = State()


@router.message(F.text == "☎️ Aloqa / Yordam")
async def show_support(message: Message):
    text = (
        "☎️ Aloqa va Texnik Yordam\n\n"
        "Agar sizda platforma bo'yicha savollar, to'lov bilan bog'liq muammolar yoki "
        "takliflar bo'lsa, biz bilan bog'laning.\n\n"
        "🧑‍💻 Admin: @javokhir_dev_admin\n"
        "🌐 Rasmiy kanal: @javokhir_dev\n"
        "💬 Savol-javob guruhi: @javokhir_dev_community\n\n"
        "Shuningdek, savolingizni to'g'ridan-to'g'ri shu yerda botga yozib yuborishingiz mumkin, "
        "biz tez orada javob beramiz."
    )
    await message.answer(text, reply_markup=support_keyboard())


@router.callback_query(F.data == "support:write")
async def ask_support_message(callback: CallbackQuery, state: FSMContext):
    await state.set_state(SupportStates.waiting_message)
    await callback.message.answer(
        "📝 Savolingizni yoki muammongizni yozing. Biz tez orada javob beramiz:",
        reply_markup=back_to_menu_keyboard()
    )
    await callback.answer()


@router.message(SupportStates.waiting_message, F.text)
async def receive_support_message(message: Message, state: FSMContext, session: AsyncSession):
    user = await get_user_by_telegram_id(session, message.from_user.id)
    if not user:
        await message.answer("Avval /start bosing.")
        await state.clear()
        return

    support_msg = await create_support_message(session, user.id, message.text)
    await state.clear()

    await message.answer(
        "✅ Xabaringiz adminga yuborildi! Tez orada javob beramiz.",
        reply_markup=main_menu_keyboard()
    )

    # Notify admins
    from bot.keyboards.keyboards import admin_support_keyboard
    admin_text = (
        f"📩 <b>Yangi murojaat!</b>\n\n"
        f"👤 Kimdan: @{user.username or 'N/A'} (ID: <code>{user.telegram_id}</code>)\n"
        f"💬 Xabar: {message.text}"
    )
    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_message(
                chat_id=admin_id,
                text=admin_text,
                parse_mode="HTML",
                reply_markup=admin_support_keyboard(support_msg.id, user.telegram_id)
            )
        except Exception:
            pass


@router.callback_query(F.data == "support:faq")
async def show_faq(callback: CallbackQuery):
    await callback.message.answer(FAQ_TEXT, parse_mode="HTML", reply_markup=back_to_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "support:back")
async def support_back(callback: CallbackQuery):
    await callback.message.answer("Asosiy menyu:", reply_markup=main_menu_keyboard())
    await callback.answer()
