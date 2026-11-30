from __future__ import annotations

import asyncio
import logging
from logging.handlers import RotatingFileHandler

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent

from app.config import load_settings
from app.database import Database
from app.handlers.admin import router as admin_router
from app.handlers.books import router as books_router
from app.handlers.common import router as common_router
from app.handlers.loans import router as loans_router
from app.middlewares.logging_middleware import ActivityLoggingMiddleware
from app.repository import LibraryRepository
from app.services.library_service import LibraryService


def configure_logging() -> None:
    logs_dir = "logs"
    import os

    os.makedirs(logs_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(
                os.path.join(logs_dir, "bot.log"),
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8",
            ),
        ],
    )


async def main() -> None:
    configure_logging()
    logger = logging.getLogger(__name__)
    settings = load_settings()

    if not settings.bot_token or "PASTE_YOUR_TOKEN" in settings.bot_token:
        raise SystemExit(
            "Не указан BOT_TOKEN. Скопируйте .env.example в .env и добавьте токен от @BotFather."
        )

    database = Database(settings.database_path)
    await database.initialize()
    repository = LibraryRepository(database)
    await repository.seed_demo_data()
    service = LibraryService(repository)

    dispatcher = Dispatcher(storage=MemoryStorage())

    async def handle_unexpected_error(event: ErrorEvent) -> None:
        error = event.exception
        logger.error(
            "Необработанная ошибка при обработке Telegram-события",
            exc_info=(type(error), error, error.__traceback__),
        )
        update = event.update
        if update.message is not None:
            await update.message.answer(
                "Произошла внутренняя ошибка. Попробуйте повторить действие позже."
            )
        elif update.callback_query is not None:
            await update.callback_query.answer(
                "Не удалось выполнить действие. Попробуйте ещё раз.",
                show_alert=True,
            )

    dispatcher.errors.register(handle_unexpected_error)
    activity_middleware = ActivityLoggingMiddleware()
    dispatcher.message.middleware(activity_middleware)
    dispatcher.callback_query.middleware(activity_middleware)

    # Общие команды (/cancel, /start и др.) регистрируются первыми,
    # чтобы их можно было вызвать во время активного FSM-диалога.
    dispatcher.include_router(common_router)
    dispatcher.include_router(admin_router)
    dispatcher.include_router(books_router)
    dispatcher.include_router(loans_router)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    logger.info("Бот библиотеки запускается. SQLite: %s", settings.database_path)
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(
            bot,
            service=service,
            admin_ids=settings.admin_ids,
            close_bot_session=False,
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
