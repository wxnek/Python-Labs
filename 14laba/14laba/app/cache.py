"""Redis Cache-Aside для GET /books/{id}; API работает и без Redis."""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

from app.core.config import settings

logger = logging.getLogger(__name__)


class BookCache(Protocol):
    def get_book(self, book_id: int) -> dict[str, Any] | None: ...
    def set_book(self, book_id: int, data: dict[str, Any]) -> None: ...
    def invalidate_book(self, book_id: int) -> None: ...


class NoOpCache:
    """Заглушка: сохраняет работоспособность API без Redis."""

    def get_book(self, book_id: int) -> dict[str, Any] | None:
        return None

    def set_book(self, book_id: int, data: dict[str, Any]) -> None:
        return None

    def invalidate_book(self, book_id: int) -> None:
        return None


class RedisCache:
    """Тонкая обёртка над redis-py с TTL и безопасным fallback."""

    def __init__(self, redis_url: str | None = None, ttl: int | None = None) -> None:
        self.ttl = ttl or settings.cache_ttl
        self._client = None
        url = redis_url if redis_url is not None else settings.redis_url
        if not url:
            logger.info("Redis не настроен: кэширование отключено")
            return
        try:
            import redis

            self._client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=1)
        except ImportError:
            logger.warning("Пакет redis не установлен: кэширование отключено")
        except Exception:
            logger.exception("Не удалось создать Redis-клиент; API продолжит работу без кэша")
            self._client = None

    def get_book(self, book_id: int) -> dict[str, Any] | None:
        if self._client is None:
            return None
        try:
            raw = self._client.get(f"book:{book_id}")
            return json.loads(raw) if raw else None
        except Exception:
            logger.warning("Ошибка чтения кэша книги id=%s", book_id, exc_info=True)
            return None

    def set_book(self, book_id: int, data: dict[str, Any]) -> None:
        if self._client is None:
            return
        try:
            self._client.set(f"book:{book_id}", json.dumps(data, ensure_ascii=False), ex=self.ttl)
        except Exception:
            logger.warning("Ошибка записи кэша книги id=%s", book_id, exc_info=True)

    def invalidate_book(self, book_id: int) -> None:
        if self._client is None:
            return
        try:
            self._client.delete(f"book:{book_id}")
        except Exception:
            logger.warning("Ошибка очистки кэша книги id=%s", book_id, exc_info=True)

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                logger.debug("Не удалось корректно закрыть Redis-клиент", exc_info=True)
