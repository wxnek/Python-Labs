from __future__ import annotations

import pytest

from app.config import is_admin
from app.services.library_service import ValidationError, validate_book_data, validate_search_query
from app.states.book_states import BookCreation


def test_invalid_book_title_is_rejected():
    with pytest.raises(ValidationError):
        validate_book_data(" ", "Автор", "Роман", 2020, 1)


def test_invalid_year_is_rejected():
    with pytest.raises(ValidationError):
        validate_book_data("Книга", "Автор", "Роман", "две тысячи", 1)


def test_invalid_copies_count_is_rejected():
    with pytest.raises(ValidationError):
        validate_book_data("Книга", "Автор", "Роман", 2020, 0)


def test_too_short_search_query_is_rejected():
    with pytest.raises(ValidationError):
        validate_search_query("a")


def test_search_query_is_trimmed():
    assert validate_search_query("  Пушкин  ") == "Пушкин"


def test_admin_access_is_checked_by_telegram_id():
    assert is_admin(12345, {12345}) is True
    assert is_admin(54321, {12345}) is False
    assert is_admin(None, {12345}) is False


def test_book_creation_fsm_has_at_least_four_steps():
    states = [
        BookCreation.title,
        BookCreation.author,
        BookCreation.genre,
        BookCreation.year,
        BookCreation.copies,
        BookCreation.confirm,
    ]
    assert len(states) >= 4
    assert all(state.state for state in states)


@pytest.mark.asyncio
async def test_fsm_scenario_keeps_data_between_steps():
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from aiogram.fsm.storage.memory import MemoryStorage

    storage = MemoryStorage()
    context = FSMContext(
        storage=storage,
        key=StorageKey(bot_id=1, chat_id=10, user_id=10),
    )
    await context.set_state(BookCreation.title)
    await context.update_data(title="Тестовая книга")
    await context.set_state(BookCreation.author)
    await context.update_data(author="Тестовый автор")
    await context.set_state(BookCreation.genre)
    await context.update_data(genre="Роман")
    await context.set_state(BookCreation.year)
    await context.update_data(year=2020)
    data = await context.get_data()

    assert await context.get_state() == BookCreation.year.state
    assert data == {
        "title": "Тестовая книга",
        "author": "Тестовый автор",
        "genre": "Роман",
        "year": 2020,
    }
    await context.clear()
    assert await context.get_state() is None
    await storage.close()
