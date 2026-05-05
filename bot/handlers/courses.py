from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.db_service import (
    get_active_courses, get_course, has_access, get_lessons_for_course,
    get_lesson, get_user_by_telegram_id, increment_lesson_watch
)
from bot.keyboards.keyboards import (
    courses_list_keyboard, course_detail_keyboard,
    lessons_list_keyboard, lesson_view_keyboard, COURSES_PER_PAGE
)

router = Router()




@router.message(F.text == "📚 Barcha kurslar")
async def show_courses(message: Message, session: AsyncSession):
    courses = await get_active_courses(session)
    if not courses:
        await message.answer("Hozircha kurslar mavjud emas.")
        return

    text = "📚 Platformamizdagi barcha kurslar ro'yxati:\n\n"
    for i, c in enumerate(courses, 1):
        emoji = "🆓" if c.price == 0 else "💎"
        price_str = "Bepul" if c.price == 0 else f"{c.price:,} so'm"
        text += f"{i}️⃣ {c.title} [{emoji} {price_str}]\n"
    text += "\nBatafsil ma'lumot olish uchun pastdagi raqamlardan birini tanlang:"

    await message.answer(text, reply_markup=courses_list_keyboard(courses, 0))


@router.callback_query(F.data.startswith("courses_page:"))
async def paginate_courses(callback: CallbackQuery, session: AsyncSession):
    page = int(callback.data.split(":")[1])
    courses = await get_active_courses(session)
    if not courses:
        await callback.answer("Kurslar topilmadi.", show_alert=True)
        return

    text = "📚 Platformamizdagi barcha kurslar ro'yxati:\n\n"
    start = page * COURSES_PER_PAGE
    for i, c in enumerate(courses[start:start + COURSES_PER_PAGE], start=start + 1):
        emoji = "🆓" if c.price == 0 else "💎"
        price_str = "Bepul" if c.price == 0 else f"{c.price:,} so'm"
        text += f"{i}️⃣ {c.title} [{emoji} {price_str}]\n"
    text += "\nBatafsil ma'lumot olish uchun pastdagi raqamlardan birini tanlang:"

    try:
        await callback.message.edit_text(text, reply_markup=courses_list_keyboard(courses, page))
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("course:"))
async def show_course_detail(callback: CallbackQuery, session: AsyncSession):
    course_id = int(callback.data.split(":")[1])
    course = await get_course(session, course_id)
    if not course:
        await callback.answer("Kurs topilmadi.", show_alert=True)
        return

    user = await get_user_by_telegram_id(session, callback.from_user.id)
    user_has_access = await has_access(session, user.id, course_id) if user else False
    is_free = course.price == 0

    lessons = course.lessons
    lesson_count = len(lessons)

    price_str = "Bepul 🆓" if is_free else f"{course.price:,} so'm 💎"
    status_str = "✅ Ochiq (Siz bu kursni o'qishingiz mumkin)" if (user_has_access or is_free) else "❌ Sotib olinmagan"

    text = (
        f"📘 Kurs: {course.title}\n"
        f"💰 Narxi: {price_str}\n"
        f"⏱ Davomiyligi: {lesson_count} ta dars\n\n"
        f"📝 {course.description}\n\n"
        f"Holati: {status_str}"
    )

    try:
        await callback.message.edit_text(
            text,
            reply_markup=course_detail_keyboard(course_id, user_has_access, is_free)
        )
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("lessons:"))
async def show_lessons_list(callback: CallbackQuery, session: AsyncSession):
    parts = callback.data.split(":")
    course_id = int(parts[1])
    page = int(parts[2])

    course = await get_course(session, course_id)
    if not course:
        await callback.answer("Kurs topilmadi.", show_alert=True)
        return

    user = await get_user_by_telegram_id(session, callback.from_user.id)
    is_free = course.price == 0
    user_has_access = await has_access(session, user.id, course_id) if user else False

    if not is_free and not user_has_access:
        await callback.answer("Bu kurs pullik. Avval sotib oling.", show_alert=True)
        return

    lessons = await get_lessons_for_course(session, course_id)
    if not lessons:
        await callback.answer("Bu kursda hali darslar qo'shilmagan.", show_alert=True)
        return

    from bot.keyboards.keyboards import LESSONS_PER_PAGE
    start = page * LESSONS_PER_PAGE
    text = f"📚 {course.title} — darslar ro'yxati:\n\n"
    for lesson in lessons[start:start + LESSONS_PER_PAGE]:
        text += f"{lesson.order_number}. {lesson.title}\n"
    text += "\nDarsni boshlash uchun raqamini tanlang:"

    markup = lessons_list_keyboard(lessons, course_id, page)

    if callback.message.video or callback.message.photo or callback.message.document:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=markup)
    else:
        try:
            await callback.message.edit_text(text, reply_markup=markup)
        except Exception:
            pass
    await callback.answer()


@router.callback_query(F.data.startswith("lesson:"))
async def show_lesson(callback: CallbackQuery, session: AsyncSession):
    lesson_id = int(callback.data.split(":")[1])
    lesson = await get_lesson(session, lesson_id)
    if not lesson:
        await callback.answer("Dars topilmadi.", show_alert=True)
        return

    # access check
    course = await get_course(session, lesson.course_id)
    user = await get_user_by_telegram_id(session, callback.from_user.id)
    is_free = course.price == 0
    user_has_access = await has_access(session, user.id, lesson.course_id) if user else False
    if not is_free and not user_has_access:
        await callback.answer("Bu kurs pullik. Avval sotib oling.", show_alert=True)
        return

    lessons = await get_lessons_for_course(session, lesson.course_id)

    advice_text = lesson.teacher_advice if lesson.teacher_advice else "Video davomida yozilgan kodlarni o'zingiz ham yozib ko'ring. Faqat tomosha qilish yetarli emas!"
    caption = (
        f"<b>{lesson.order_number}-Dars: {lesson.title}</b>\n\n"
        f"📝 <b>Izoh:</b>\n{lesson.description or ''}\n\n"
        f"💡 <b>Ustoz maslahati:</b>\n{advice_text}"
    )

    reply_markup = lesson_view_keyboard(lesson, lessons, lesson.course_id)

    await callback.message.delete()

    if lesson.video_file_id:
        await callback.message.answer_video(
            video=lesson.video_file_id,
            caption=caption,
            parse_mode="HTML",
            protect_content=True,
            reply_markup=reply_markup,
        )
    else:
        await callback.message.answer(
            caption,
            parse_mode="HTML",
            protect_content=True,
            reply_markup=reply_markup,
        )

    # Track lesson watch
    if user:
        await increment_lesson_watch(session, user.id, lesson.course_id)

    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop_callback(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data.startswith("file:"))
async def send_lesson_file(callback: CallbackQuery, session: AsyncSession):
    parts = callback.data.split(":")
    file_type = parts[1]
    lesson_id = int(parts[2])
    lesson = await get_lesson(session, lesson_id)
    if not lesson:
        await callback.answer("Fayl topilmadi.", show_alert=True)
        return

    if file_type == "pdf" and lesson.pdf_file_id:
        await callback.message.answer_document(
            document=lesson.pdf_file_id, protect_content=True
        )
    elif file_type == "zip" and lesson.zip_file_id:
        await callback.message.answer_document(
            document=lesson.zip_file_id, protect_content=True
        )
    else:
        await callback.answer("Fayl mavjud emas.", show_alert=True)
        return
    await callback.answer()
