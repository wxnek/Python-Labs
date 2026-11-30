"""Бизнес-правила работы с каталогом книг."""

from __future__ import annotations

from typing import Any

from app.cache import BookCache
from app.repositories.book_repository import BookRepository, DuplicateISBNError
from app.schemas.book import BookResponse, BookSortField, SortOrder


class BookNotFoundError(Exception):
    """Книга с указанным идентификатором не найдена."""


class BookService:
    def __init__(self, repository: BookRepository, cache: BookCache) -> None:
        self.repository = repository
        self.cache = cache

    @staticmethod
    def _serialize(book: Any) -> dict[str, Any]:
        return BookResponse.model_validate(book).model_dump(mode="json")

    def create_book(self, data: dict[str, Any]) -> Any:
        return self.repository.create(data)

    def get_book(self, book_id: int) -> Any:
        cached = self.cache.get_book(book_id)
        if cached is not None:
            try:
                return BookResponse.model_validate(cached)
            except Exception:
                # Устаревшее или повреждённое содержимое кэша не должно ломать API.
                self.cache.invalidate_book(book_id)
        book = self.repository.get_by_id(book_id)
        if book is None:
            raise BookNotFoundError
        self.cache.set_book(book_id, self._serialize(book))
        return book

    def list_books(self, **filters: Any) -> tuple[list[Any], int]:
        return self.repository.list_books(**filters)

    def search_books(self, query: str, *, limit: int = 20, offset: int = 0) -> tuple[list[Any], int]:
        return self.repository.search(query, limit=limit, offset=offset)

    def update_book(self, book_id: int, data: dict[str, Any]) -> Any:
        book = self.repository.get_by_id(book_id)
        if book is None:
            raise BookNotFoundError
        updated = self.repository.update(book, data)
        self.cache.invalidate_book(book_id)
        return updated

    def delete_book(self, book_id: int) -> None:
        book = self.repository.get_by_id(book_id)
        if book is None:
            raise BookNotFoundError
        self.repository.delete(book)
        self.cache.invalidate_book(book_id)

    def get_statistics(self) -> dict[str, Any]:
        return self.repository.statistics()
