from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.db_service import (
    get_user_by_telegram_id, get_course, has_access, create_payment
)
from bot.keyboards.keyboards import cancel_payment_keyboard, main_menu_keyboard
from bot.config import PAYMENT_CARD, PAYMENT_CARD_OWNER, ADMIN_IDS

router = Router()


class PaymentStates(StatesGroup):
    waiting_for_receipt = State()
    waiting_reject_reason = State()


@router.callback_query(F.data.startswith("buy:"))
async def start_payment(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    course_id = int(callback.data.split(":")[1])
    course = await get_course(session, course_id)
    if not course:
        await callback.answer("Kurs topilmadi.", show_alert=True)
        return

    user = await get_user_by_telegram_id(session, callback.from_user.id)
    if user and await has_access(session, user.id, course_id):
        await callback.answer("Siz bu kursni allaqachon sotib olgansiz!", show_alert=True)
        return

    await state.set_state(PaymentStates.waiting_for_receipt)
    await state.update_data(course_id=course_id, amount=course.price)

    text = (
        f"💳 \"{course.title}\" kursini sotib olish.\n\n"
        f"To'lov uchun karta ma'lumotlari:\n"
        f"Karta: <code>{PAYMENT_CARD}</code> ({PAYMENT_CARD_OWNER})\n"
        f"Summa: <b>{course.price:,} so'm</b>\n\n"
        f"⚠️ Iltimos, to'lovni amalga oshirgandan so'ng, to'lov cheki (skrinshot)ni shu yerga "
        f"rasm ko'rinishida yuboring."
    )
    try:
        await callback.message.edit_text(
            text, parse_mode="HTML", reply_markup=cancel_payment_keyboard()
        )
    except Exception:
        await callback.message.answer(text, parse_mode="HTML", reply_markup=cancel_payment_keyboard())
    await callback.answer()


@router.callback_query(F.data == "cancel_payment")
async def cancel_payment(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("To'lov bekor qilindi.")
    await callback.answer()


@router.message(PaymentStates.waiting_for_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    course_id = data.get("course_id")
    amount = data.get("amount")

    photo_file_id = message.photo[-1].file_id
    user = await get_user_by_telegram_id(session, message.from_user.id)
    if not user:
        await message.answer("Xatolik yuz berdi. /start dan qayta bosing.")
        return

    payment = await create_payment(session, user.id, course_id, amount, photo_file_id)

    course = await get_course(session, course_id)
    await state.clear()

    await message.answer(
        "✅ Chek qabul qilindi!\n"
        "Ma'lumotlar adminga tasdiqlash uchun yuborildi.\n"
        "Admin tasdiqlashi bilan kurs \"Mening kurslarim\" bo'limida ochiladi. Iltimos, kuting...",
        reply_markup=main_menu_keyboard()
    )

    # Notify all admins
    admin_text = (
        f"🔔 <b>Yangi to'lov so'rovi!</b>\n\n"
        f"👤 O'quvchi: @{user.username or 'N/A'} (ID: <code>{user.telegram_id}</code>, Ism: {user.name})\n"
        f"📘 Kurs: {course.title if course else 'N/A'}\n"
        f"💰 Summa: {amount:,} so'm\n\n"
        f"To'lovni tasdiqlaysizmi?"
    )
    from bot.keyboards.keyboards import admin_payment_keyboard
    from bot.services.db_service import get_pending_payments

    pending = await get_pending_payments(session)
    pending_ids = [p.id for p in pending]
    pay_index = pending_ids.index(payment.id) if payment.id in pending_ids else len(pending_ids) - 1

    for admin_id in ADMIN_IDS:
        try:
            await message.bot.send_photo(
                chat_id=admin_id,
                photo=photo_file_id,
                caption=admin_text,
                parse_mode="HTML",
                reply_markup=admin_payment_keyboard(payment.id, pay_index, len(pending)),
            )
        except Exception:
            pass
