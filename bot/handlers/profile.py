from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.db_service import (
    get_user_by_telegram_id, get_user_courses, count_users,
    update_user_name, toggle_notifications
)
from bot.keyboards.keyboards import main_menu_keyboard, profile_keyboard, my_courses_keyboard

router = Router()


class ProfileStates(StatesGroup):
    waiting_name = State()


@router.message(F.text == "👤 Profil va Sozlamalar")
async def show_profile(message: Message, session: AsyncSession):
    user = await get_user_by_telegram_id(session, message.from_user.id)
    if not user:
        await message.answer("Avval /start bosing.")
        return

    user_courses = await get_user_courses(session, user.id)
    paid_count = sum(1 for uc in user_courses if uc.course and uc.course.price > 0)
    free_count = sum(1 for uc in user_courses if uc.course and uc.course.price == 0)
    total_watched = sum(uc.lessons_watched for uc in user_courses)
    joined = user.joined_at.strftime("%d.%m.%Y") if user.joined_at else "N/A"

    text = (
        f"👤 Sizning profilingiz:\n\n"
        f"🆔 ID raqam: <code>{user.telegram_id}</code>\n"
        f"👤 Ism: {user.name}\n"
        f"📱 Telefon: {user.phone or 'Kiritilmagan'}\n"
        f"📅 Ro'yxatdan o'tgan sana: {joined}\n\n"
        f"📊 Statistikangiz:\n"
        f"- Sotib olingan kurslar: {paid_count} ta\n"
        f"- Bepul kurslar: {free_count} ta\n"
        f"- Ko'rilgan darslar jami: {total_watched} ta"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=profile_keyboard(user.notifications_enabled))


@router.callback_query(F.data == "profile:change_name")
async def ask_new_name(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ProfileStates.waiting_name)
    await callback.message.answer("Yangi ismingizni yozing:")
    await callback.answer()


@router.message(ProfileStates.waiting_name)
async def save_new_name(message: Message, state: FSMContext, session: AsyncSession):
    await update_user_name(session, message.from_user.id, message.text.strip())
    await state.clear()
    await message.answer("✅ Ismingiz yangilandi!", reply_markup=main_menu_keyboard())


@router.callback_query(F.data == "profile:change_phone")
async def ask_new_phone(callback: CallbackQuery):
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamni yangilash", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await callback.message.answer("Yangi raqamingizni yuboring:", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "profile:toggle_notif")
async def toggle_notif(callback: CallbackQuery, session: AsyncSession):
    new_val = await toggle_notifications(session, callback.from_user.id)
    status = "yoqildi 🔔" if new_val else "o'chirildi 🔕"
    await callback.answer(f"Bildirishnomalar {status}", show_alert=True)
    user = await get_user_by_telegram_id(session, callback.from_user.id)
    if user:
        try:
            await callback.message.edit_reply_markup(reply_markup=profile_keyboard(user.notifications_enabled))
        except Exception:
            pass


@router.callback_query(F.data == "profile:back")
async def profile_back(callback: CallbackQuery):
    await callback.message.answer("Asosiy menyu:", reply_markup=main_menu_keyboard())
    await callback.answer()


# ─── My Courses ───────────────────────────────────────────────

@router.message(F.text == "💼 Mening kurslarim")
async def my_courses(message: Message, session: AsyncSession):
    user = await get_user_by_telegram_id(session, message.from_user.id)
    if not user:
        await message.answer("Avval /start bosing.")
        return

    user_courses = await get_user_courses(session, user.id)
    if not user_courses:
        await message.answer(
            "Siz hali birorta kursga yozilmagansiz.\n\n"
            "📚 Barcha kurslar bo'limidan kurs tanlang!",
            reply_markup=main_menu_keyboard()
        )
        return

    text = "💼 Sizning o'quv xonangiz.\nSiz obuna bo'lgan kurslar ro'yxati:\n\n"
    for i, uc in enumerate(user_courses, 1):
        if not uc.course:
            continue
        total = len(uc.course.lessons)
        watched = uc.lessons_watched
        status = "✅ Tugallangan" if uc.status == "completed" else f"▶️ Davom etyapti: {watched}/{total} dars"
        text += f"{i}️⃣ {uc.course.title} [{status}]\n"
    text += "\nDarslarni davom ettirish uchun kursni tanlang:"

    await message.answer(text, reply_markup=my_courses_keyboard(user_courses))
