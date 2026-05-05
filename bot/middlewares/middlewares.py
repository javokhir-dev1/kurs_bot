from typing import Callable, Awaitable, Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery

from bot.database import async_session_maker
from bot.services.db_service import get_user_by_telegram_id


class DbSessionMiddleware(BaseMiddleware):
    """Injects an async DB session into every handler's data dict."""
            
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with async_session_maker() as session:
            data["session"] = session
            return await handler(event, data)


class CheckBlockedMiddleware(BaseMiddleware):
    """Silently ignore updates from blocked users."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session = data.get("session")
        user_id: int | None = None
        if isinstance(event, Message) and event.from_user:
            user_id = event.from_user.id
        elif isinstance(event, CallbackQuery) and event.from_user:
            user_id = event.from_user.id

        if user_id and session:
            user = await get_user_by_telegram_id(session, user_id)
            if user and user.is_blocked:
                return  # drop the update

        return await handler(event, data)
