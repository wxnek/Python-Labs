from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

logger = logging.getLogger("library_bot.activity")


class ActivityLoggingMiddleware(BaseMiddleware):
    """Записывает тип события и Telegram ID пользователя перед handler."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        event_name = type(event).__name__
        user_id = getattr(user, "id", "unknown")
        logger.info("telegram_event user_id=%s event=%s", user_id, event_name)
        return await handler(event, data)
