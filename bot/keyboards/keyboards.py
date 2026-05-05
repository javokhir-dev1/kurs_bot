from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from typing import Sequence

from bot.models.models import Course, Lesson, UserCourse, Payment, SupportMessage


# ══════════════════════════════════════════════════════════════
#  USER KEYBOARDS
# ══════════════════════════════════════════════════════════════

def contact_keyboard() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="📱 Raqamni yuborish", request_contact=True)
    kb.adjust(1)
    return kb.as_markup(resize_keyboard=True, one_time_keyboard=True)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="📚 Barcha kurslar")
    kb.button(text="💼 Mening kurslarim")
    kb.button(text="👤 Profil va Sozlamalar")
    kb.button(text="☎️ Aloqa / Yordam")
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True)


# ══════════════════════════════════════════════════════════════
#  COURSE LIST KEYBOARD (paginated)
# ══════════════════════════════════════════════════════════════

COURSES_PER_PAGE = 5


def courses_list_keyboard(courses: Sequence[Course], page: int = 0) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    start = page * COURSES_PER_PAGE
    end = start + COURSES_PER_PAGE
    page_courses = courses[start:end]

    row = []
    for i, course in enumerate(page_courses, start=start + 1):
        row.append(InlineKeyboardButton(text=str(i), callback_data=f"course:{course.id}"))
    kb.row(*row)

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"courses_page:{page - 1}"))
    total_pages = (len(courses) - 1) // COURSES_PER_PAGE + 1
    nav.append(InlineKeyboardButton(text=f"{page + 1} / {total_pages}", callback_data="noop"))
    if end < len(courses):
        nav.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"courses_page:{page + 1}"))
    if len(nav) > 1 or total_pages > 1:
        kb.row(*nav)

    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  COURSE DETAIL KEYBOARD
# ══════════════════════════════════════════════════════════════

def course_detail_keyboard(course_id: int, has_access: bool, is_free: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if has_access or is_free:
        kb.button(text="📖 Darslarni boshlash", callback_data=f"lessons:{course_id}:0")
    else:
        kb.button(text="💳 Kursni sotib olish", callback_data=f"buy:{course_id}")
    kb.button(text="🔙 Kurslar ro'yxatiga qaytish", callback_data="courses_page:0")
    kb.adjust(1)
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  LESSONS LIST KEYBOARD (paginated)
# ══════════════════════════════════════════════════════════════

LESSONS_PER_PAGE = 5


def lessons_list_keyboard(lessons: Sequence[Lesson], course_id: int, page: int = 0) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    start = page * LESSONS_PER_PAGE
    end = start + LESSONS_PER_PAGE
    page_lessons = lessons[start:end]

    row = []
    for lesson in page_lessons:
        row.append(InlineKeyboardButton(text=str(lesson.order_number), callback_data=f"lesson:{lesson.id}"))
    kb.row(*row)

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi sahifa", callback_data=f"lessons:{course_id}:{page - 1}"))
    total_pages = (len(lessons) - 1) // LESSONS_PER_PAGE + 1
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="noop"))
    if end < len(lessons):
        nav.append(InlineKeyboardButton(text="Keyingi sahifa ➡️", callback_data=f"lessons:{course_id}:{page + 1}"))
    if len(nav) > 1 or total_pages > 1:
        kb.row(*nav)

    kb.row(InlineKeyboardButton(text="🔙 Kurslar ro'yxatiga qaytish", callback_data="courses_page:0"))
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  LESSON VIEW KEYBOARD
# ══════════════════════════════════════════════════════════════

def lesson_view_keyboard(lesson: Lesson, lessons: Sequence[Lesson], course_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    idx = next((i for i, l in enumerate(lessons) if l.id == lesson.id), 0)

    file_row = []
    if lesson.pdf_file_id:
        file_row.append(InlineKeyboardButton(text="📄 Darsga oid fayllar", callback_data=f"file:pdf:{lesson.id}"))
    if lesson.zip_file_id:
        file_row.append(InlineKeyboardButton(text="📄 Darsga oid fayllar", callback_data=f"file:zip:{lesson.id}"))
    if file_row:
        kb.row(*file_row)

    nav = []
    if idx > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi dars", callback_data=f"lesson:{lessons[idx - 1].id}"))
    if idx < len(lessons) - 1:
        nav.append(InlineKeyboardButton(text="Keyingi dars ➡️", callback_data=f"lesson:{lessons[idx + 1].id}"))
    if nav:
        kb.row(*nav)

    page = idx // LESSONS_PER_PAGE
    kb.row(InlineKeyboardButton(text="🔙 Barcha darslarga qaytish", callback_data=f"lessons:{course_id}:{page}"))
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  PAYMENT KEYBOARD
# ══════════════════════════════════════════════════════════════

def cancel_payment_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="❌ Bekor qilish", callback_data="cancel_payment")
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  PROFILE KEYBOARD
# ══════════════════════════════════════════════════════════════

def profile_keyboard(notifications_on: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✏️ Ismni o'zgartirish", callback_data="profile:change_name")
    kb.button(text="📱 Raqamni yangilash", callback_data="profile:change_phone")
    notif_text = "🔕 Bildirishnomalarni o'chirish" if notifications_on else "🔔 Bildirishnomalarni yoqish"
    kb.button(text=notif_text, callback_data="profile:toggle_notif")
    kb.button(text="🔙 Asosiy menyu", callback_data="profile:back")
    kb.adjust(1)
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  SUPPORT KEYBOARD
# ══════════════════════════════════════════════════════════════

def support_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📝 Adminga xabar yozish", callback_data="support:write")
    kb.button(text="❓ Ko'p so'raladigan savollar (FAQ)", callback_data="support:faq")
    kb.button(text="🔙 Asosiy menyu", callback_data="support:back")
    kb.adjust(1)
    return kb.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔙 Asosiy menyu", callback_data="support:back")
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  MY COURSES KEYBOARD
# ══════════════════════════════════════════════════════════════

def my_courses_keyboard(user_courses: Sequence[UserCourse]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for i, uc in enumerate(user_courses, 1):
        kb.button(text=str(i), callback_data=f"lessons:{uc.course_id}:0")
    kb.adjust(5)
    kb.row(InlineKeyboardButton(text="🔙 Asosiy menyu", callback_data="support:back"))
    return kb.as_markup()


# ══════════════════════════════════════════════════════════════
#  ADMIN KEYBOARDS
# ══════════════════════════════════════════════════════════════

def admin_main_keyboard() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardBuilder()
    kb.button(text="💳 To'lovlarni boshqarish")
    kb.button(text="📚 Kurslar va Darslar")
    kb.button(text="👥 O'quvchilar bazasi")
    kb.button(text="✉️ Xabarnoma (Broadcast)")
    kb.button(text="💬 Savol-javoblar (Support)")
    kb.button(text="⚙️ Bosh sozlamalar")
    kb.button(text="📊 Excel yuklab olish")
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True)


def admin_payment_keyboard(payment_id: int, page: int, total: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Tasdiqlash va Kursni ochish", callback_data=f"apay:approve:{payment_id}")
    kb.button(text="❌ Rad etish", callback_data=f"apay:reject:{payment_id}")
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"apay:page:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1} / {total} ta kutilmoqda", callback_data="noop"))
    if page < total - 1:
        nav.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"apay:page:{page + 1}"))
    kb.adjust(1)
    if nav:
        kb.row(*nav)
    return kb.as_markup()


def admin_courses_keyboard(courses: Sequence[Course]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➕ Yangi kurs yaratish", callback_data="acourse:new")
    for i, course in enumerate(courses, 1):
        kb.button(text=str(i), callback_data=f"acourse:view:{course.id}")
    kb.adjust(1, *([5] * 10))
    kb.row(InlineKeyboardButton(text="🔙 Admin Menyuga qaytish", callback_data="admin:back"))
    return kb.as_markup()


def admin_course_detail_keyboard(course_id: int, is_active: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📑 Darslarni ko'rish/qo'shish", callback_data=f"acourse:lessons:{course_id}")
    kb.button(text="✏️ Nomini/Ma'lumotini o'zgartirish", callback_data=f"acourse:edit_title:{course_id}")
    kb.button(text="💰 Narxini o'zgartirish", callback_data=f"acourse:edit_price:{course_id}")
    status_text = "✅ Kursni faollashtirish" if not is_active else "🛑 Kursni yashirish (Nofaol qilish)"
    kb.button(text=status_text, callback_data=f"acourse:toggle:{course_id}")
    kb.button(text="🔙 Kurslar ro'yxatiga qaytish", callback_data="admin:courses")
    kb.adjust(1)
    return kb.as_markup()


def admin_lessons_keyboard(lessons: Sequence[Lesson], course_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="➕ Yangi dars qo'shish", callback_data=f"alesson:new:{course_id}")
    for lesson in lessons:
        kb.button(text=f"🗑 {lesson.order_number}. {lesson.title[:30]}", callback_data=f"alesson:del:{lesson.id}")
    kb.button(text="🔙 Kurs sozlamalariga qaytish", callback_data=f"acourse:view:{course_id}")
    kb.adjust(1)
    return kb.as_markup()


def admin_broadcast_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="👥 Barcha foydalanuvchilarga", callback_data="broadcast:all")
    kb.button(text="🎯 Faqat kurs sotib olganlarga", callback_data="broadcast:paid")
    kb.button(text="🆓 Faqat bepul o'qiydiganlarga", callback_data="broadcast:free")
    kb.adjust(1)
    return kb.as_markup()


def admin_broadcast_confirm_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Yuborish", callback_data="broadcast:confirm")
    kb.button(text="❌ Bekor qilish", callback_data="broadcast:cancel")
    kb.adjust(2)
    return kb.as_markup()


def admin_user_keyboard(telegram_id: int, is_blocked: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Kursni bepul ochib berish", callback_data=f"auser:gift:{telegram_id}")
    kb.button(text="✉️ Shaxsiy xabar yozish", callback_data=f"auser:msg:{telegram_id}")
    block_text = "✅ Blokdan chiqarish" if is_blocked else "🚫 O'quvchini bloklash"
    kb.button(text=block_text, callback_data=f"auser:block:{telegram_id}")
    kb.button(text="🔙 Qidiruvga qaytish", callback_data="admin:crm")
    kb.adjust(1)
    return kb.as_markup()


def admin_gift_course_keyboard(courses: Sequence[Course], target_telegram_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for course in courses:
        kb.button(text=course.title, callback_data=f"auser:gift_course:{target_telegram_id}:{course.id}")
    kb.button(text="🔙 Orqaga", callback_data=f"auser:back:{target_telegram_id}")
    kb.adjust(1)
    return kb.as_markup()


def admin_support_keyboard(msg_id: int, user_telegram_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✍️ Javob yozish", callback_data=f"asupport:reply:{msg_id}:{user_telegram_id}")
    kb.button(text="✅ Hal qilindi (Yopish)", callback_data=f"asupport:resolve:{msg_id}")
    kb.adjust(1)
    return kb.as_markup()


def admin_payment_approve_confirm(payment_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Ha, tasdiqlash", callback_data=f"apay:approve_yes:{payment_id}")
    kb.button(text="❌ Yo'q", callback_data="noop")
    kb.adjust(2)
    return kb.as_markup()
