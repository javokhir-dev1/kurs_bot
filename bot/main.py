import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import BOT_TOKEN, REDIS_HOST, REDIS_PORT
from bot.database import engine, Base
from bot.middlewares.middlewares import DbSessionMiddleware, CheckBlockedMiddleware

from bot.handlers.start import router as start_router
from bot.handlers.courses import router as courses_router
from bot.handlers.payment import router as payment_router
from bot.handlers.profile import router as profile_router
from bot.handlers.support import router as support_router


async def main():
    logging.basicConfig(level=logging.DEBUG)

    # Initialize DB (for production, use Alembic)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Initialize bot and dispatcher
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    
    storage = RedisStorage.from_url(f"redis://{REDIS_HOST}:{REDIS_PORT}/0")
    dp = Dispatcher(storage=storage)

    # Middlewares
    dp.update.middleware(DbSessionMiddleware())
    dp.update.middleware(CheckBlockedMiddleware())

    # Routers
    dp.include_router(start_router)
    dp.include_router(courses_router)
    dp.include_router(payment_router)
    dp.include_router(profile_router)
    dp.include_router(support_router)
    
    # Optional: include admin router if you create it
    from bot.handlers.admin import router as admin_router
    dp.include_router(admin_router)

    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Bot started!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
