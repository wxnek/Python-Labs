from __future__ import annotations

import logging
from typing import Any

from app.models import Book, validate_book_document
from app.mongodb import MongoRepository
from app.cache import RedisCache


logger = logging.getLogger(__name__)


class LibraryService:
    """Business layer: validation, Cache-Aside and cache invalidation."""

    def __init__(self, repository: MongoRepository, cache: RedisCache):
        self.repository = repository
        self.cache = cache

    def _cache_call(self, method_name: str, *args, default=None):
        try:
            return getattr(self.cache, method_name)(*args)
        except Exception as exc:  # cache outage must not make the main DB unusable
            logger.warning("Redis недоступен (%s): %s", method_name, exc)
            return default

    def add_book(self, book: Book) -> dict[str, Any]:
        if not isinstance(book, Book):
            raise TypeError("Ожидается объект Book")
        return self.repository.create_book(book.to_document())

    def get_book(self, book_id: str) -> dict[str, Any] | None:
        cached = self._cache_call("get_book", book_id)
        if cached is not None:
            self._cache_call("increment_stat", "cache_hits")
            self._cache_call("record_popular_book", book_id)
            return cached

        self._cache_call("increment_stat", "cache_misses")
        document = self.repository.get_by_id(book_id)
        if document is not None:
            self._cache_call("set_book", book_id, document)
            self._cache_call("record_popular_book", book_id)
        return document

    def list_books(self, sort_by: str = "title", descending: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        return self.repository.get_all(sort_by, descending, limit)

    def search_books(self, query: str) -> list[dict[str, Any]]:
        self._cache_call("add_recent_search", query)
        return self.repository.search_books(query)

    def update_book(self, book_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.repository.get_by_id(book_id)
        if existing is None:
            return None
        merged = {key: value for key, value in existing.items() if key != "_id"}
        merged.update(changes)
        validate_book_document(merged)
        updated = self.repository.update_book(book_id, changes)
        if updated is not None:
            self._cache_call("delete_book", book_id)
        return updated

    def delete_book(self, book_id: str) -> bool:
        deleted = self.repository.delete_book(book_id)
        if deleted:
            self._cache_call("delete_book", book_id)
        return deleted

    def get_statistics(self) -> dict[str, Any]:
        return self.repository.get_statistics()

    def get_cache_status(self) -> dict[str, Any]:
        return self._cache_call("status", default={"error": "Redis недоступен"})

    def clear_cache(self) -> int:
        return self._cache_call("clear_library_cache", default=0)

    def get_popular_books(self, limit: int = 10) -> list[tuple[str, float]]:
        return self._cache_call("get_popular_books", limit, default=[])

    def get_recent_searches(self) -> list[str]:
        return self._cache_call("get_recent_searches", default=[])
