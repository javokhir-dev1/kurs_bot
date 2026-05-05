from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from bot.config import ADMIN_IDS
from bot.keyboards.keyboards import (
    admin_main_keyboard, admin_payment_keyboard, admin_payment_approve_confirm,
    admin_courses_keyboard, admin_course_detail_keyboard, admin_lessons_keyboard,
    admin_user_keyboard, admin_broadcast_keyboard, admin_broadcast_confirm_keyboard,
    admin_support_keyboard
)
from bot.services.db_service import (
    get_pending_payments, approve_payment, reject_payment, get_payment,
    get_all_courses_admin, create_course, toggle_course_active, update_course,
    get_course, create_lesson, delete_lesson, get_lessons_for_course,
    search_user, toggle_user_block, get_all_users, count_users,
    get_open_support_messages, resolve_support_message, count_pending_payments, count_open_support
)

router = Router()

class AdminStates(StatesGroup):
    waiting_course_title = State()
    waiting_course_desc = State()
    waiting_course_price = State()
    waiting_edit_course_info = State()
    waiting_edit_course_price = State()
    
    waiting_lesson_video = State()
    waiting_lesson_text = State()
    waiting_lesson_advice = State()
    waiting_lesson_files = State()
    
    waiting_search_user = State()
    waiting_broadcast_msg = State()
    waiting_support_reply = State()
    waiting_reject_reason = State()


# Asosiy adminni tekshirish filteri
def is_admin(telegram_id: int) -> bool:
    return telegram_id in ADMIN_IDS

@router.message(Command("admin"))
async def admin_start(message: Message, session: AsyncSession):
    if not is_admin(message.from_user.id):
        return
        
    users_count = await count_users(session)
    pending_pays = await count_pending_payments(session)
    open_support = await count_open_support(session)
    
    text = (
        "Assalomu alaykum, Xo'jayin! 👨‍💻\n"
        "JAVOKHIR.DEV boshqaruv paneliga xush kelibsiz.\n\n"
        "📊 Bugungi qisqacha statistika:\n"
        f"● Jami o'quvchilar: {users_count} ta\n"
        f"● Tasdiqlanmagan to'lovlar: {pending_pays} ta 🟢\n"
        f"● Yangi savollar/murojaatlar: {open_support} ta 🟢\n\n"
        "Kerakli bo'limni tanlang:"
    )
    await message.answer(text, reply_markup=admin_main_keyboard())


# 1. TO'LOVLARNI BOSHQARISH
@router.message(F.text == "💳 To'lovlarni boshqarish")
async def admin_payments_list(message: Message, session: AsyncSession):
    if not is_admin(message.from_user.id): return
    
    pending = await get_pending_payments(session)
    if not pending:
        await message.answer("Tasdiqlanmagan to'lovlar yo'q.")
        return
        
    p = pending[0]
    text = (
        f"Yangi to'lov so'rovi! 🔔\n"
        f"👤 O'quvchi: @{p.user.username} (ID: {p.user.telegram_id}, Ismi: {p.user.name})\n"
        f"📘 Kurs: {p.course.title}\n"
        f"💰 Summa: {p.amount:,} so'm\n"
        f"📅 Sana: {p.created_at.strftime('%d.%m.%Y | %H:%M')}\n\n"
        f"To'lovni tasdiqlaysizmi?"
    )
    await message.answer_photo(
        photo=p.receipt_photo_id,
        caption=text,
        reply_markup=admin_payment_keyboard(p.id, 0, len(pending))
    )

@router.callback_query(F.data.startswith("apay:"))
async def handle_admin_payment(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    action, payload = callback.data.split(":")[1:3]
    
    if action == "page":
        page = int(payload)
        pending = await get_pending_payments(session)
        if not pending or page >= len(pending):
            await callback.answer("Ro'yxat tugadi yoki o'zgardi", show_alert=True)
            return
        p = pending[page]
        text = (
            f"Yangi to'lov so'rovi! 🔔\n"
            f"👤 O'quvchi: @{p.user.username} (ID: {p.user.telegram_id}, Ismi: {p.user.name})\n"
            f"📘 Kurs: {p.course.title}\n"
            f"💰 Summa: {p.amount:,} so'm\n"
            f"To'lovni tasdiqlaysizmi?"
        )
        # We need to edit media, but for simplicity we just answer alert for now if photo changes
        # The best way is to delete old and send new
        await callback.message.delete()
        await callback.message.answer_photo(
            photo=p.receipt_photo_id,
            caption=text,
            reply_markup=admin_payment_keyboard(p.id, page, len(pending))
        )
        
    elif action == "approve":
        pay_id = int(payload)
        # Tasdiqlashdan oldin yana so'rash
        await callback.message.edit_reply_markup(reply_markup=admin_payment_approve_confirm(pay_id))
        
    elif action == "approve_yes":
        pay_id = int(payload)
        payment = await approve_payment(session, pay_id)
        if payment:
            await callback.message.delete()
            await callback.message.answer(f"✅ To'lov tasdiqlandi va kurs ochildi!")
            # O'quvchiga xabar yuborish
            try:
                await callback.bot.send_message(
                    chat_id=payment.user.telegram_id,
                    text=f"✅ Tabriklaymiz! Sizning to'lovingiz tasdiqlandi va {payment.course.title} kursi ochildi."
                )
            except Exception: pass
            
    elif action == "reject":
        pay_id = int(payload)
        await reject_payment(session, pay_id, "Admin tomonidan rad etildi.")
        await callback.message.delete()
        await callback.message.answer("❌ To'lov rad etildi.")


# 2. KURSLAR VA DARSLAR
@router.message(F.text == "📚 Kurslar va Darslar")
async def admin_courses(message: Message, session: AsyncSession):
    if not is_admin(message.from_user.id): return
    courses = await get_all_courses_admin(session)
    text = "📚 Kurslarni boshqarish bo'limi.\nQuyidagilardan birini tanlang yoki yangi kurs qo'shing:"
    await message.answer(text, reply_markup=admin_courses_keyboard(courses))

@router.callback_query(F.data.startswith("acourse:"))
async def admin_course_actions(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    parts = callback.data.split(":")
    action = parts[1]
    
    if action == "new":
        await state.set_state(AdminStates.waiting_course_title)
        await callback.message.answer("Yangi kurs nomini yozing:")
        
    elif action == "view":
        course_id = int(parts[2])
        course = await get_course(session, course_id)
        if course:
            text = (
                f"⚙️ Kurs sozlamalari: {course.title}\n"
                f"Holati: {'Faol ✅' if course.is_active else 'Nofaol 🛑'}\n"
                f"Narxi: {course.price:,} so'm\n\n"
                f"Nimani o'zgartiramiz?"
            )
            try:
                await callback.message.edit_text(text, reply_markup=admin_course_detail_keyboard(course.id, course.is_active))
            except Exception: pass
            
    elif action == "toggle":
        course_id = int(parts[2])
        await toggle_course_active(session, course_id)
        await callback.answer("Holati o'zgardi!")
        # Reload
        course = await get_course(session, course_id)
        text = (
            f"⚙️ Kurs sozlamalari: {course.title}\n"
            f"Holati: {'Faol ✅' if course.is_active else 'Nofaol 🛑'}\n"
            f"Narxi: {course.price:,} so'm\n\n"
            f"Nimani o'zgartiramiz?"
        )
        await callback.message.edit_text(text, reply_markup=admin_course_detail_keyboard(course.id, course.is_active))
        
    elif action == "lessons":
        course_id = int(parts[2])
        lessons = await get_lessons_for_course(session, course_id)
        text = f"📑 Kursdagi darslar ({len(lessons)} ta):\n\n"
        await callback.message.edit_text(text, reply_markup=admin_lessons_keyboard(lessons, course_id))

    elif action == "edit_title":
        course_id = int(parts[2])
        await state.update_data(edit_course_id=course_id)
        await state.set_state(AdminStates.waiting_edit_course_info)
        await callback.message.answer("✏️ Kursning yangi nomi va ma'lumotlarini qatorlarga ajratib (Enter bilan) yozing:\n1-qator: Nomi\nQolgan qatorlar: Ma'lumot (description)", reply_markup=admin_main_keyboard())
        await callback.answer()

    elif action == "edit_price":
        course_id = int(parts[2])
        await state.update_data(edit_course_id=course_id)
        await state.set_state(AdminStates.waiting_edit_course_price)
        await callback.message.answer("💰 Kursning yangi narxini raqamlarda kiriting (bepul bo'lsa 0 yozing):", reply_markup=admin_main_keyboard())
        await callback.answer()

@router.callback_query(F.data.startswith("alesson:"))
async def admin_lesson_actions(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    parts = callback.data.split(":")
    action = parts[1]
    
    if action == "new":
        course_id = int(parts[2])
        await state.update_data(course_id=course_id)
        await state.set_state(AdminStates.waiting_lesson_video)
        await callback.message.answer("Yangi dars uchun videoni yuboring (yoki videoni keyin qo'shmoqchi bo'lsangiz /skip deb yozing):")
        
    elif action == "del":
        lesson_id = int(parts[2])
        await delete_lesson(session, lesson_id)
        await callback.answer("✅ Dars o'chirildi!", show_alert=True)
        await callback.message.delete()

@router.message(AdminStates.waiting_lesson_video)
async def lesson_video_received(message: Message, state: FSMContext):
    msg_text = message.text or message.caption or ""
    desc_link = msg_text if msg_text and msg_text != "/skip" else ""
    
    if message.video:
        await state.update_data(video_file_id=message.video.file_id, desc_link=desc_link)
    elif message.document and message.document.mime_type and message.document.mime_type.startswith('video'):
        await state.update_data(video_file_id=message.document.file_id, desc_link=desc_link)
    else:
        await state.update_data(video_file_id=None, desc_link=desc_link)
            
    await state.set_state(AdminStates.waiting_lesson_text)
    await message.answer("Darsning sarlavhasini (nomini) kiriting:")

@router.message(AdminStates.waiting_lesson_text)
async def lesson_title_received(message: Message, state: FSMContext):
    await state.update_data(title=message.text)
    await state.set_state(AdminStates.waiting_lesson_advice)
    await message.answer("Dars uchun Ustoz maslahatini yuboring (masalan: Ushbu dars bo'yicha mashqlarni bajarishni unutmang!). Yo'q bo'lsa /skip deb yozing:")

@router.message(AdminStates.waiting_lesson_advice)
async def lesson_advice_received(message: Message, state: FSMContext):
    msg_text = message.text or ""
    if msg_text and msg_text != "/skip":
        await state.update_data(teacher_advice=msg_text)
    else:
        await state.update_data(teacher_advice=None)
        
    await state.set_state(AdminStates.waiting_lesson_files)
    await message.answer("Dars uchun qoshimcha fayllar (masalan source kod, PDF, yoki qo'shimcha matn) bo'lsa yuklang. Yo'q bo'lsa /skip deb yozing:")

@router.message(AdminStates.waiting_lesson_files)
async def lesson_files_received(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    course_id = data.get("course_id")
    video_id = data.get("video_file_id")
    title = data.get("title")
    desc = data.get("desc_link", "")
    teacher_advice = data.get("teacher_advice")
    
    msg_text = message.text or message.caption or ""
    if msg_text and msg_text != "/skip":
        desc += ("\n\n" + msg_text) if desc else msg_text
        
    pdf_id = None
    zip_id = None
    if message.document:
        if message.document.file_name and message.document.file_name.lower().endswith('.pdf'):
            pdf_id = message.document.file_id
        else:
            zip_id = message.document.file_id # any other file goes to zip
            
    await create_lesson(session, course_id, title, desc.strip(), video_id, pdf_id, zip_id, teacher_advice)
    await state.clear()
    await message.answer("✅ Dars muvaffaqiyatli qo'shildi! Kurslar bo'limidan ko'rishingiz mumkin.", reply_markup=admin_main_keyboard())

@router.message(AdminStates.waiting_course_title)
async def new_course_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text)
    await state.set_state(AdminStates.waiting_course_desc)
    await message.answer("Kurs haqida ma'lumot (description) kiriting:")

@router.message(AdminStates.waiting_course_desc)
async def new_course_desc(message: Message, state: FSMContext):
    await state.update_data(desc=message.text)
    await state.set_state(AdminStates.waiting_course_price)
    await message.answer("Kurs narxini kiriting (raqamlarda, masalan: 450000). Bepul bo'lsa 0 yozing:")

@router.message(AdminStates.waiting_course_price)
async def new_course_price(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    try:
        price = int(message.text)
        await create_course(session, data['title'], data['desc'], price)
        await state.clear()
        await message.answer("✅ Kurs muvaffaqiyatli yaratildi!", reply_markup=admin_main_keyboard())
    except ValueError:
        await message.answer("Faqat raqam kiriting!")

@router.message(AdminStates.waiting_edit_course_info)
async def process_edit_course_info(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    course_id = data.get("edit_course_id")
    
    parts = message.text.split("\n", 1)
    new_title = parts[0].strip()
    new_desc = parts[1].strip() if len(parts) > 1 else ""
    
    await update_course(session, course_id, title=new_title, description=new_desc)
    await state.clear()
    
    course = await get_course(session, course_id)
    text = (
        f"⚙️ Kurs sozlamalari: {course.title}\n"
        f"Holati: {'Faol ✅' if course.is_active else 'Nofaol 🛑'}\n"
        f"Narxi: {course.price:,} so'm\n\n"
        f"Nimani o'zgartiramiz?"
    )
    await message.answer("✅ Kurs ma'lumotlari yangilandi!")
    await message.answer(text, reply_markup=admin_course_detail_keyboard(course.id, course.is_active))

@router.message(AdminStates.waiting_edit_course_price)
async def process_edit_course_price(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    course_id = data.get("edit_course_id")
    
    try:
        new_price = int(message.text)
        await update_course(session, course_id, price=new_price)
        await state.clear()
        
        course = await get_course(session, course_id)
        text = (
            f"⚙️ Kurs sozlamalari: {course.title}\n"
            f"Holati: {'Faol ✅' if course.is_active else 'Nofaol 🛑'}\n"
            f"Narxi: {course.price:,} so'm\n\n"
            f"Nimani o'zgartiramiz?"
        )
        await message.answer("✅ Kurs narxi yangilandi!")
        await message.answer(text, reply_markup=admin_course_detail_keyboard(course.id, course.is_active))
    except ValueError:
        await message.answer("Faqat raqam kiriting!")

# 3. CRM O'QUVCHILAR BAZASI
@router.message(F.text == "👥 O'quvchilar bazasi")
async def admin_users(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id): return
    await state.set_state(AdminStates.waiting_search_user)
    await message.answer(
        "👥 O'quvchilarni qidirish.\n"
        "Iltimos, o'quvchining ID raqamini, telefon raqamini yoki @username'ini yuboring."
    )

@router.message(AdminStates.waiting_search_user)
async def search_user_handler(message: Message, state: FSMContext, session: AsyncSession):
    user = await search_user(session, message.text)
    await state.clear()
    
    if not user:
        await message.answer("Bunday o'quvchi topilmadi.")
        return
        
    text = (
        f"👤 Topilgan o'quvchi:\n"
        f"Ism: {user.name}\n"
        f"Username: @{user.username}\n"
        f"Telefon: {user.phone}\n"
        f"ID: {user.telegram_id}\n"
        f"Ro'yxatdan o'tgan: {user.joined_at.strftime('%d.%m.%Y')}\n\n"
        f"Bloklanganmi?: {'Ha 🛑' if user.is_blocked else 'Yoq ✅'}"
    )
    await message.answer(text, reply_markup=admin_user_keyboard(user.telegram_id, user.is_blocked))


# Boshqa menyularni to'xtatish (Orqaga)
@router.callback_query(F.data == "admin:back")
async def admin_back_btn(callback: CallbackQuery):
    await callback.message.delete()
    await callback.message.answer("Boshqaruv paneli:", reply_markup=admin_main_keyboard())

@router.callback_query(F.data == "admin:courses")
async def admin_courses_btn(callback: CallbackQuery, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    courses = await get_all_courses_admin(session)
    text = "📚 Kurslarni boshqarish bo'limi.\nQuyidagilardan birini tanlang yoki yangi kurs qo'shing:"
    try:
        await callback.message.edit_text(text, reply_markup=admin_courses_keyboard(courses))
    except Exception:
        await callback.message.delete()
        await callback.message.answer(text, reply_markup=admin_courses_keyboard(courses))


# 4. XABARNOMA (BROADCAST)
@router.message(F.text == "✉️ Xabarnoma (Broadcast)")
async def admin_broadcast(message: Message):
    if not is_admin(message.from_user.id): return
    await message.answer(
        "✉️ Ommaviy xabarnoma yuborish bo'limi.\n"
        "Kimlarga xabar yubormoqchisiz?",
        reply_markup=admin_broadcast_keyboard()
    )

@router.callback_query(F.data.startswith("broadcast:"))
async def handle_broadcast_selection(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    action = callback.data.split(":")[1]
    
    if action in ["all", "paid", "free"]:
        await state.update_data(target=action)
        await state.set_state(AdminStates.waiting_broadcast_msg)
        await callback.message.edit_text(
            "Yuboriladigan xabarni (rasm, video yoki matn) shu yerga yuboring. Xabaringiz barchaga siz yuborgan ko'rinishda boradi."
        )
    elif action == "confirm":
        data = await state.get_data()
        msg_id = data.get("msg_id")
        from_chat = data.get("from_chat")
        target = data.get("target")
        
        users = []
        if target == "all":
            users = await get_all_users(session)
        elif target == "paid":
            from bot.services.db_service import get_users_with_courses
            users = await get_users_with_courses(session)
        elif target == "free":
            from bot.services.db_service import get_free_users
            users = await get_free_users(session)
            
        await callback.message.edit_text(f"Xabar {len(users)} kishiga yuborilmoqda. Iltimos, kuting...")
        sent = 0
        for u in users:
            try:
                await callback.bot.copy_message(chat_id=u.telegram_id, from_chat_id=from_chat, message_id=msg_id)
                sent += 1
            except Exception: pass
            
        await state.clear()
        await callback.message.answer(f"✅ Xabarnoma {sent} ta o'quvchiga muvaffaqiyatli yuborildi!", reply_markup=admin_main_keyboard())
        
    elif action == "cancel":
        await state.clear()
        await callback.message.edit_text("Xabarnoma bekor qilindi.")

@router.message(AdminStates.waiting_broadcast_msg)
async def receive_broadcast_msg(message: Message, state: FSMContext, session: AsyncSession):
    await state.update_data(msg_id=message.message_id, from_chat=message.chat.id)
    data = await state.get_data()
    target = data.get("target")
    
    users = []
    if target == "all":
        users = await get_all_users(session)
    elif target == "paid":
        from bot.services.db_service import get_users_with_courses
        users = await get_users_with_courses(session)
    elif target == "free":
        from bot.services.db_service import get_free_users
        users = await get_free_users(session)
        
    await message.answer(
        f"Tasdiqlaysizmi? Ushbu xabar {len(users)} kishiga yuboriladi.",
        reply_markup=admin_broadcast_confirm_keyboard()
    )


# 5. SAVOL-JAVOBLAR (SUPPORT)
@router.message(F.text == "💬 Savol-javoblar (Support)")
async def admin_support(message: Message, session: AsyncSession):
    if not is_admin(message.from_user.id): return
    open_msgs = await get_open_support_messages(session)
    if not open_msgs:
        await message.answer("Yangi murojaatlar yo'q.")
        return
        
    for msg in open_msgs:
        text = (
            f"Yangi murojaat! 📩\n"
            f"👤 Kimdan: @{msg.user.username} (ID: {msg.user.telegram_id})\n"
            f"💬 Xabar: \"{msg.message_text}\""
        )
        await message.answer(text, reply_markup=admin_support_keyboard(msg.id, msg.user.telegram_id))

@router.callback_query(F.data.startswith("asupport:"))
async def handle_admin_support(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    if not is_admin(callback.from_user.id): return
    parts = callback.data.split(":")
    action = parts[1]
    
    if action == "resolve":
        msg_id = int(parts[2])
        await resolve_support_message(session, msg_id)
        await callback.message.edit_text(callback.message.text + "\n\n✅ Hal qilindi (Yopildi)")
        
    elif action == "reply":
        msg_id = int(parts[2])
        user_id = int(parts[3])
        await state.set_state(AdminStates.waiting_support_reply)
        await state.update_data(reply_msg_id=msg_id, reply_user_id=user_id)
        await callback.message.answer("Javob matnini yozing. U to'g'ridan-to'g'ri foydalanuvchiga yuboriladi:")

@router.message(AdminStates.waiting_support_reply)
async def send_support_reply(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    user_id = data.get("reply_user_id")
    msg_id = data.get("reply_msg_id")
    
    try:
        await message.bot.send_message(
            chat_id=user_id,
            text=f"🧑‍💻 Admin javobi:\n\n{message.text}"
        )
        await resolve_support_message(session, msg_id)
        await message.answer("✅ Javob yuborildi va murojaat yopildi!")
    except Exception:
        await message.answer("❌ Xatolik! Foydalanuvchiga xabar yuborib bo'lmadi (bloklagan bo'lishi mumkin).")
    finally:
        await state.clear()


# 6. BOSH SOZLAMALAR
@router.message(F.text == "⚙️ Bosh sozlamalar")
async def admin_settings(message: Message):
    if not is_admin(message.from_user.id): return
    await message.answer("Ushbu bo'lim hozircha ishlab chiqilmoqda 🚧")


# 7. EXCEL YUKLAB OLISH
@router.message(F.text == "📊 Excel yuklab olish")
async def admin_export_excel(message: Message, session: AsyncSession):
    if not is_admin(message.from_user.id): return
    
    import csv
    import io
    from aiogram.types import BufferedInputFile
    
    users = await get_all_users(session)
    
    # Create an in-memory string buffer
    output = io.StringIO()
    # Use CSV writer with dialect that Excel likes
    writer = csv.writer(output, delimiter=',', quoting=csv.QUOTE_MINIMAL)
    
    # Write header
    writer.writerow(['ID', 'Telegram ID', 'Ism', 'Username', 'Telefon', 'Qushilgan Sana', 'Bloklanganmi'])
    
    # Write data
    for u in users:
        writer.writerow([
            u.id, 
            u.telegram_id, 
            u.name, 
            u.username or '', 
            u.phone or '', 
            u.joined_at.strftime("%Y-%m-%d %H:%M:%S") if u.joined_at else '',
            "Ha" if u.is_blocked else "Yo'q"
        ])
        
    # Convert string to bytes with UTF-8 BOM so Excel opens it with correct encoding
    csv_bytes = output.getvalue().encode('utf-8-sig')
    
    # Send as file
    file = BufferedInputFile(csv_bytes, filename="Oquvchilar_bazasi.csv")
    await message.answer_document(
        document=file,
        caption="📊 Barcha o'quvchilar ro'yxati (CSV/Excel formati)"
    )

