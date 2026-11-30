from __future__ import annotations

import json
from typing import Any


class RedisCache:
    """Redis layer: String for book cache, List for searches, Sorted Set for popularity, Hash for counters."""

    BOOK_PREFIX = "library:book:"
    RECENT_SEARCHES_KEY = "library:recent_searches"
    POPULAR_BOOKS_KEY = "library:popular_books"
    STATS_KEY = "library:stats"

    def __init__(self, client: Any, ttl_seconds: int = 120, recent_limit: int = 10):
        if ttl_seconds < 30:
            raise ValueError("TTL по требованиям лабораторной должен быть не менее 30 секунд")
        self.client = client
        self.ttl_seconds = ttl_seconds
        self.recent_limit = recent_limit

    def _book_key(self, book_id: str) -> str:
        return f"{self.BOOK_PREFIX}{book_id}"

    def get_book(self, book_id: str) -> dict[str, Any] | None:
        raw = self.client.get(self._book_key(book_id))
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            self.client.delete(self._book_key(book_id))
            return None

    def set_book(self, book_id: str, document: dict[str, Any]) -> None:
        self.client.set(self._book_key(book_id), json.dumps(document, ensure_ascii=False), ex=self.ttl_seconds)

    def delete_book(self, book_id: str) -> None:
        self.client.delete(self._book_key(book_id))

    def add_recent_search(self, query: str) -> None:
        clean_query = query.strip()
        if not clean_query:
            return
        self.client.lpush(self.RECENT_SEARCHES_KEY, clean_query)
        self.client.ltrim(self.RECENT_SEARCHES_KEY, 0, self.recent_limit - 1)

    def get_recent_searches(self) -> list[str]:
        return list(self.client.lrange(self.RECENT_SEARCHES_KEY, 0, self.recent_limit - 1))

    def record_popular_book(self, book_id: str) -> None:
        self.client.zincrby(self.POPULAR_BOOKS_KEY, 1, book_id)

    def get_popular_books(self, limit: int = 10) -> list[tuple[str, float]]:
        rows = self.client.zrevrange(self.POPULAR_BOOKS_KEY, 0, max(0, limit - 1), withscores=True)
        return [(str(book_id), float(score)) for book_id, score in rows]

    def increment_stat(self, name: str, amount: int = 1) -> None:
        self.client.hincrby(self.STATS_KEY, name, amount)

    def get_stats(self) -> dict[str, str]:
        return dict(self.client.hgetall(self.STATS_KEY))

    def get_book_ttl(self, book_id: str) -> int:
        return int(self.client.ttl(self._book_key(book_id)))

    def status(self) -> dict[str, Any]:
        return {
            "keys_count": int(self.client.dbsize()),
            "recent_searches": self.get_recent_searches(),
            "popular_books": self.get_popular_books(),
            "stats": self.get_stats(),
        }

    def clear_library_cache(self) -> int:
        keys = list(self.client.scan_iter(match="library:*"))
        return int(self.client.delete(*keys)) if keys else 0


def connect_redis(url: str):
    """Create a real Redis connection. redis-py is imported lazily."""
    try:
        import redis
    except ImportError as exc:
        raise RuntimeError("Не установлен redis-py. Выполните: pip install -r requirements.txt") from exc
    client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=5)
    client.ping()
    return client
