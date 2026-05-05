from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.db_service import get_or_create_user, update_user_phone, get_user_by_telegram_id
from bot.keyboards.keyboards import contact_keyboard, main_menu_keyboard

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession):
    user = await get_user_by_telegram_id(session, message.from_user.id)
    if user and user.phone:
        await message.answer(
            f"Asosiy menyudasiz. Kerakli bo'limni tanlang:",
            reply_markup=main_menu_keyboard()
        )
        return

    await get_or_create_user(
        session,
        telegram_id=message.from_user.id,
        name=message.from_user.full_name,
        username=message.from_user.username,
    )

    await message.answer(
        "Assalomu alaykum! 🖐\n"
        "JAVOKHIR.DEV rasmiy o'quv platformasiga xush kelibsiz!\n\n"
        "Darslarni boshlash va kurslardan foydalanish uchun telefon raqamingizni tasdiqlashingiz kerak.\n"
        "Iltimos, pastdagi \"📱 Raqamni yuborish\" tugmasini bosing.",
        reply_markup=contact_keyboard()
    )


@router.message(F.contact)
async def handle_contact(message: Message, session: AsyncSession):
    contact = message.contact
    if contact.user_id != message.from_user.id:
        await message.answer("Iltimos, o'z raqamingizni yuboring.")
        return

    await update_user_phone(session, message.from_user.id, contact.phone_number)

    await message.answer(
        "Muvaffaqiyatli ro'yxatdan o'tdingiz! 🎉\n\n"
        "Asosiy menyudasiz. Kerakli bo'limni tanlang:",
        reply_markup=main_menu_keyboard()
    )
