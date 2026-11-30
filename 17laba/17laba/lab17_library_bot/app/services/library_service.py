from __future__ import annotations

from datetime import date

from app.models import Book, Loan
from app.repository import LibraryRepository


class LibraryError(Exception):
    """Базовая ошибка предметной области."""


class ValidationError(LibraryError):
    pass


class NotFoundError(LibraryError):
    pass


class BookUnavailableError(LibraryError):
    pass


class AccessDeniedError(LibraryError):
    pass


def validate_book_data(
    title: str, author: str, genre: str, year: str | int, copies: str | int
) -> tuple[str, str, str, int, int]:
    """Проверяет и приводит данные книги к нужным типам."""
    title = title.strip()
    author = author.strip()
    genre = genre.strip()

    if not 2 <= len(title) <= 150:
        raise ValidationError("Название должно содержать от 2 до 150 символов.")
    if not 2 <= len(author) <= 100:
        raise ValidationError("Имя автора должно содержать от 2 до 100 символов.")
    if not 2 <= len(genre) <= 60:
        raise ValidationError("Жанр должен содержать от 2 до 60 символов.")

    try:
        parsed_year = int(year)
    except (TypeError, ValueError) as error:
        raise ValidationError("Год издания нужно указать целым числом.") from error
    if not 1450 <= parsed_year <= date.today().year + 1:
        raise ValidationError("Укажите год издания от 1450 до следующего календарного года.")

    try:
        parsed_copies = int(copies)
    except (TypeError, ValueError) as error:
        raise ValidationError("Количество экземпляров нужно указать целым числом.") from error
    if not 1 <= parsed_copies <= 100:
        raise ValidationError("Количество экземпляров должно быть от 1 до 100.")

    return title, author, genre, parsed_year, parsed_copies


def validate_search_query(query: str) -> str:
    query = query.strip()
    if not 2 <= len(query) <= 100:
        raise ValidationError("Введите поисковый запрос длиной от 2 до 100 символов.")
    return query


class LibraryService:
    """Сервисный слой: проверки и правила работы библиотеки."""

    def __init__(self, repository: LibraryRepository) -> None:
        self.repository = repository

    async def register_reader(
        self, telegram_id: int, full_name: str, username: str | None
    ) -> int:
        return await self.repository.ensure_reader(telegram_id, full_name, username)

    async def create_book(
        self, title: str, author: str, genre: str, year: str | int, copies: str | int
    ) -> Book:
        values = validate_book_data(title, author, genre, year, copies)
        return await self.repository.create_book(*values)

    async def get_book(self, book_id: int) -> Book:
        book = await self.repository.get_book(book_id)
        if book is None:
            raise NotFoundError("Книга не найдена.")
        return book

    async def list_books(self, limit: int = 8, offset: int = 0) -> list[Book]:
        return await self.repository.list_books(limit=limit, offset=offset)

    async def count_books(self) -> int:
        return await self.repository.count_books()

    async def search_books(self, query: str) -> list[Book]:
        clean_query = validate_search_query(query)
        return await self.repository.search_books(clean_query)

    async def update_book_title(self, book_id: int, title: str) -> Book:
        title = title.strip()
        if not 2 <= len(title) <= 150:
            raise ValidationError("Название должно содержать от 2 до 150 символов.")
        book = await self.repository.update_book(book_id, title=title)
        if book is None:
            raise NotFoundError("Книга не найдена.")
        return book

    async def delete_book(self, book_id: int) -> None:
        try:
            deleted = await self.repository.delete_book(book_id)
        except Exception as error:
            # Внешний ключ не позволяет удалить книгу, по которой уже есть выдачи.
            if "FOREIGN KEY constraint failed" in str(error):
                raise LibraryError(
                    "Нельзя удалить книгу: в истории библиотеки уже есть её выдачи."
                ) from error
            raise
        if not deleted:
            raise NotFoundError("Книга не найдена.")

    async def issue_book(
        self,
        book_id: int,
        telegram_id: int,
        full_name: str,
        username: str | None,
        days: int = 14,
    ) -> Loan:
        if not 1 <= days <= 60:
            raise ValidationError("Срок выдачи должен быть от 1 до 60 дней.")
        try:
            return await self.repository.create_loan(
                book_id, telegram_id, full_name, username, days
            )
        except LookupError as error:
            raise NotFoundError(str(error)) from error
        except ValueError as error:
            raise BookUnavailableError(str(error)) from error

    async def return_book(self, loan_id: int, telegram_id: int) -> Loan:
        try:
            loan = await self.repository.return_loan(loan_id, telegram_id)
        except LookupError as error:
            raise NotFoundError(str(error)) from error
        except PermissionError as error:
            raise AccessDeniedError(str(error)) from error
        except ValueError as error:
            raise LibraryError(str(error)) from error
        assert loan is not None
        return loan

    async def my_loans(self, telegram_id: int) -> list[Loan]:
        return await self.repository.list_reader_loans(telegram_id)

    async def overdue_loans(self) -> list[Loan]:
        return await self.repository.list_overdue_loans()
