from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.services.library_service import (
    AccessDeniedError,
    BookUnavailableError,
    LibraryError,
    NotFoundError,
    ValidationError,
)


@pytest.mark.asyncio
async def test_create_and_get_book(library_service):
    created = await library_service.create_book("Тестовая книга", "Тестовый автор", "Роман", 2020, 2)
    found = await library_service.get_book(created.id)
    assert found.id == created.id
    assert found.title == "Тестовая книга"
    assert found.author == "Тестовый автор"
    assert found.copies_available == 2


@pytest.mark.asyncio
async def test_list_books_returns_records(library_service):
    await library_service.create_book("Первая книга", "Автор один", "Роман", 2001, 1)
    await library_service.create_book("Вторая книга", "Автор два", "Детектив", 2002, 1)
    books = await library_service.list_books(limit=10)
    assert len(books) == 2


@pytest.mark.asyncio
async def test_update_book_title(library_service):
    book = await library_service.create_book("Старое название", "Автор", "Роман", 2010, 1)
    updated = await library_service.update_book_title(book.id, "Новое название")
    assert updated.title == "Новое название"


@pytest.mark.asyncio
async def test_delete_book(library_service):
    book = await library_service.create_book("Книга для удаления", "Автор", "Роман", 2012, 1)
    await library_service.delete_book(book.id)
    with pytest.raises(NotFoundError):
        await library_service.get_book(book.id)


@pytest.mark.asyncio
async def test_search_by_title_author_and_genre(library_service):
    await library_service.create_book("Лабораторный Python", "Иван Авторов", "Программирование", 2021, 1)
    assert len(await library_service.search_books("Python")) == 1
    assert len(await library_service.search_books("Иван Авторов")) == 1
    assert len(await library_service.search_books("Программирование")) == 1


@pytest.mark.asyncio
async def test_issue_book_creates_loan_and_reduces_availability(library_service):
    book = await library_service.create_book("Книга для выдачи", "Автор", "Роман", 2015, 1)
    loan = await library_service.issue_book(book.id, 111, "Тестовый читатель", "reader", days=14)
    updated_book = await library_service.get_book(book.id)
    assert loan.book_id == book.id
    assert updated_book.copies_available == 0


@pytest.mark.asyncio
async def test_cannot_issue_more_copies_than_available(library_service):
    book = await library_service.create_book("Один экземпляр", "Автор", "Роман", 2015, 1)
    await library_service.issue_book(book.id, 111, "Первый читатель", None)
    with pytest.raises(BookUnavailableError):
        await library_service.issue_book(book.id, 222, "Второй читатель", None)


@pytest.mark.asyncio
async def test_return_book_restores_availability(library_service):
    book = await library_service.create_book("Книга для возврата", "Автор", "Роман", 2015, 1)
    loan = await library_service.issue_book(book.id, 111, "Читатель", None)
    returned = await library_service.return_book(loan.id, 111)
    updated_book = await library_service.get_book(book.id)
    assert returned.returned_at is not None
    assert updated_book.copies_available == 1


@pytest.mark.asyncio
async def test_reader_cannot_return_another_readers_book(library_service):
    book = await library_service.create_book("Чужая книга", "Автор", "Роман", 2015, 1)
    loan = await library_service.issue_book(book.id, 111, "Первый читатель", None)
    with pytest.raises(AccessDeniedError):
        await library_service.return_book(loan.id, 222)


@pytest.mark.asyncio
async def test_overdue_list_contains_expired_active_loan(library_service):
    book = await library_service.create_book("Просроченная книга", "Автор", "Роман", 2015, 1)
    loan = await library_service.issue_book(book.id, 111, "Читатель", None, days=1)
    repository = library_service.repository
    async with repository.database.connection() as connection:
        past_due = (date.today() - timedelta(days=2)).isoformat()
        await connection.execute("UPDATE loans SET due_at = ? WHERE id = ?", (past_due, loan.id))
        await connection.commit()
    overdue = await library_service.overdue_loans()
    assert any(item.id == loan.id for item in overdue)


@pytest.mark.asyncio
async def test_cannot_delete_book_with_loan_history(library_service):
    book = await library_service.create_book("Книга с историей", "Автор", "Роман", 2015, 1)
    await library_service.issue_book(book.id, 111, "Читатель", None)
    with pytest.raises(LibraryError):
        await library_service.delete_book(book.id)
