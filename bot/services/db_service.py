from typing import Optional, Sequence

from sqlalchemy import select, func, and_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.models.models import User, Course, Lesson, UserCourse, Payment, SupportMessage


# ──────────────────────────── USER ────────────────────────────

async def get_or_create_user(session: AsyncSession, telegram_id: int, name: str,
                              username: Optional[str] = None) -> User:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()
    if not user:
        user = User(telegram_id=telegram_id, name=name, username=username)
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user


async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> Optional[User]:
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def update_user_phone(session: AsyncSession, telegram_id: int, phone: str) -> None:
    await session.execute(update(User).where(User.telegram_id == telegram_id).values(phone=phone))
    await session.commit()


async def update_user_name(session: AsyncSession, telegram_id: int, name: str) -> None:
    await session.execute(update(User).where(User.telegram_id == telegram_id).values(name=name))
    await session.commit()


async def get_all_users(session: AsyncSession) -> Sequence[User]:
    result = await session.execute(select(User).where(User.is_blocked == False))
    return result.scalars().all()


async def get_users_with_courses(session: AsyncSession) -> Sequence[User]:
    result = await session.execute(
        select(User).join(UserCourse).where(User.is_blocked == False).distinct()
    )
    return result.scalars().all()


async def get_free_users(session: AsyncSession) -> Sequence[User]:
    paid_ids_subq = select(UserCourse.user_id).join(Course).where(Course.price > 0)
    result = await session.execute(
        select(User).where(User.is_blocked == False, User.id.not_in(paid_ids_subq))
    )
    return result.scalars().all()


async def toggle_user_block(session: AsyncSession, telegram_id: int) -> bool:
    user = await get_user_by_telegram_id(session, telegram_id)
    if user:
        new_val = not user.is_blocked
        await session.execute(
            update(User).where(User.telegram_id == telegram_id).values(is_blocked=new_val)
        )
        await session.commit()
        return new_val
    return False


async def search_user(session: AsyncSession, query: str) -> Optional[User]:
    """Search by telegram_id, phone, or username."""
    q = query.strip().lstrip("@")
    try:
        tid = int(q)
        result = await session.execute(select(User).where(User.telegram_id == tid))
        user = result.scalar_one_or_none()
        if user:
            return user
    except ValueError:
        pass
    result = await session.execute(
        select(User).where((User.username == q) | (User.phone == q))
    )
    return result.scalar_one_or_none()


async def count_users(session: AsyncSession) -> int:
    result = await session.execute(select(func.count()).select_from(User))
    return result.scalar_one()


async def toggle_notifications(session: AsyncSession, telegram_id: int) -> bool:
    user = await get_user_by_telegram_id(session, telegram_id)
    if user:
        new_val = not user.notifications_enabled
        await session.execute(
            update(User).where(User.telegram_id == telegram_id).values(notifications_enabled=new_val)
        )
        await session.commit()
        return new_val
    return True


# ──────────────────────────── COURSE ────────────────────────────

async def get_active_courses(session: AsyncSession) -> Sequence[Course]:
    result = await session.execute(
        select(Course).where(Course.is_active == True).order_by(Course.order_number, Course.id)
    )
    return result.scalars().all()


async def get_all_courses_admin(session: AsyncSession) -> Sequence[Course]:
    result = await session.execute(select(Course).order_by(Course.order_number, Course.id))
    return result.scalars().all()


async def get_course(session: AsyncSession, course_id: int) -> Optional[Course]:
    result = await session.execute(
        select(Course).where(Course.id == course_id).options(selectinload(Course.lessons))
    )
    return result.scalar_one_or_none()


async def create_course(session: AsyncSession, title: str, description: str, price: int) -> Course:
    course = Course(title=title, description=description, price=price)
    session.add(course)
    await session.commit()
    await session.refresh(course)
    return course


async def update_course(session: AsyncSession, course_id: int, **kwargs) -> None:
    await session.execute(update(Course).where(Course.id == course_id).values(**kwargs))
    await session.commit()


async def toggle_course_active(session: AsyncSession, course_id: int) -> bool:
    course = await get_course(session, course_id)
    if course:
        new_val = not course.is_active
        await session.execute(update(Course).where(Course.id == course_id).values(is_active=new_val))
        await session.commit()
        return new_val
    return True


async def count_active_courses(session: AsyncSession) -> int:
    result = await session.execute(
        select(func.count()).select_from(Course).where(Course.is_active == True)
    )
    return result.scalar_one()


# ──────────────────────────── LESSON ────────────────────────────

async def get_lessons_for_course(session: AsyncSession, course_id: int) -> Sequence[Lesson]:
    result = await session.execute(
        select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.order_number)
    )
    return result.scalars().all()


async def get_lesson(session: AsyncSession, lesson_id: int) -> Optional[Lesson]:
    result = await session.execute(select(Lesson).where(Lesson.id == lesson_id))
    return result.scalar_one_or_none()


async def create_lesson(session: AsyncSession, course_id: int, title: str, description: str,
                         video_file_id: Optional[str], pdf_file_id: Optional[str],
                         zip_file_id: Optional[str], teacher_advice: Optional[str] = None) -> Lesson:
    # determine next order number
    result = await session.execute(
        select(func.max(Lesson.order_number)).where(Lesson.course_id == course_id)
    )
    max_order = result.scalar_one_or_none() or 0
    lesson = Lesson(
        course_id=course_id,
        title=title,
        description=description,
        video_file_id=video_file_id,
        pdf_file_id=pdf_file_id,
        zip_file_id=zip_file_id,
        teacher_advice=teacher_advice,
        order_number=max_order + 1,
    )
    session.add(lesson)
    await session.commit()
    await session.refresh(lesson)
    return lesson


async def delete_lesson(session: AsyncSession, lesson_id: int) -> None:
    lesson = await get_lesson(session, lesson_id)
    if lesson:
        await session.delete(lesson)
        await session.commit()


# ──────────────────────────── USER COURSE ────────────────────────────

async def enroll_user(session: AsyncSession, user_id: int, course_id: int) -> UserCourse:
    result = await session.execute(
        select(UserCourse).where(and_(UserCourse.user_id == user_id, UserCourse.course_id == course_id))
    )
    uc = result.scalar_one_or_none()
    if not uc:
        uc = UserCourse(user_id=user_id, course_id=course_id)
        session.add(uc)
        await session.commit()
        await session.refresh(uc)
    return uc


async def has_access(session: AsyncSession, user_id: int, course_id: int) -> bool:
    result = await session.execute(
        select(UserCourse).where(and_(UserCourse.user_id == user_id, UserCourse.course_id == course_id))
    )
    return result.scalar_one_or_none() is not None


async def get_user_courses(session: AsyncSession, user_id: int) -> Sequence[UserCourse]:
    result = await session.execute(
        select(UserCourse)
        .where(UserCourse.user_id == user_id)
        .options(selectinload(UserCourse.course).selectinload(Course.lessons))
    )
    return result.scalars().all()


async def increment_lesson_watch(session: AsyncSession, user_id: int, course_id: int) -> None:
    await session.execute(
        update(UserCourse)
        .where(and_(UserCourse.user_id == user_id, UserCourse.course_id == course_id))
        .values(lessons_watched=UserCourse.lessons_watched + 1)
    )
    await session.commit()


# ──────────────────────────── PAYMENT ────────────────────────────

async def create_payment(session: AsyncSession, user_id: int, course_id: int,
                          amount: int, receipt_photo_id: str) -> Payment:
    payment = Payment(user_id=user_id, course_id=course_id, amount=amount, receipt_photo_id=receipt_photo_id)
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    return payment


async def get_pending_payments(session: AsyncSession) -> Sequence[Payment]:
    result = await session.execute(
        select(Payment)
        .where(Payment.status == "pending")
        .options(selectinload(Payment.user), selectinload(Payment.course))
        .order_by(Payment.created_at)
    )
    return result.scalars().all()


async def get_payment(session: AsyncSession, payment_id: int) -> Optional[Payment]:
    result = await session.execute(
        select(Payment)
        .where(Payment.id == payment_id)
        .options(selectinload(Payment.user), selectinload(Payment.course))
    )
    return result.scalar_one_or_none()


async def approve_payment(session: AsyncSession, payment_id: int) -> Optional[Payment]:
    payment = await get_payment(session, payment_id)
    if payment:
        payment.status = "approved"
        await session.commit()
        # enroll the user
        user = await session.get(User, payment.user_id)
        if user:
            await enroll_user(session, payment.user_id, payment.course_id)
    return payment


async def reject_payment(session: AsyncSession, payment_id: int, reason: str) -> Optional[Payment]:
    payment = await get_payment(session, payment_id)
    if payment:
        payment.status = "rejected"
        payment.reject_reason = reason
        await session.commit()
    return payment


async def count_pending_payments(session: AsyncSession) -> int:
    result = await session.execute(
        select(func.count()).select_from(Payment).where(Payment.status == "pending")
    )
    return result.scalar_one()


# ──────────────────────────── SUPPORT ────────────────────────────

async def create_support_message(session: AsyncSession, user_id: int, message_text: str) -> SupportMessage:
    msg = SupportMessage(user_id=user_id, message_text=message_text)
    session.add(msg)
    await session.commit()
    await session.refresh(msg)
    return msg


async def get_open_support_messages(session: AsyncSession) -> Sequence[SupportMessage]:
    result = await session.execute(
        select(SupportMessage)
        .where(SupportMessage.is_resolved == False)
        .options(selectinload(SupportMessage.user))
        .order_by(SupportMessage.created_at)
    )
    return result.scalars().all()


async def resolve_support_message(session: AsyncSession, msg_id: int) -> None:
    await session.execute(
        update(SupportMessage).where(SupportMessage.id == msg_id).values(is_resolved=True)
    )
    await session.commit()


async def count_open_support(session: AsyncSession) -> int:
    result = await session.execute(
        select(func.count()).select_from(SupportMessage).where(SupportMessage.is_resolved == False)
    )
    return result.scalar_one()
