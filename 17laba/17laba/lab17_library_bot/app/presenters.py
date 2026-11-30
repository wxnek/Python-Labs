from __future__ import annotations

from html import escape

from aiogram.types import Message

from app.keyboards.inline import PAGE_SIZE, catalog_keyboard, loans_keyboard
from app.models import Book, Loan
from app.services.library_service import LibraryService


def format_book(book: Book) -> str:
    return (
        f"📖 <b>{escape(book.title)}</b>\n"
        f"Автор: {escape(book.author)}\n"
        f"Год: {book.year}\n"
        f"Жанр: {escape(book.genre)}\n"
        f"В наличии: {book.copies_available} из {book.copies_total}"
    )


def format_loan(loan: Loan) -> str:
    if loan.returned_at:
        status = f"возвращена {loan.returned_at}"
    elif loan.is_overdue:
        status = "⚠️ просрочена"
    else:
        status = "на руках"
    return (
        f"• <b>{escape(loan.book_title)}</b> — {escape(loan.author)}\n"
        f"  Выдана: {loan.issued_at}; вернуть до: {loan.due_at}\n"
        f"  Статус: {status}"
    )


async def send_catalog(message: Message, service: LibraryService, page: int = 0) -> None:
    total = await service.count_books()
    books = await service.list_books(limit=PAGE_SIZE, offset=page * PAGE_SIZE)
    if not books:
        await message.answer("Каталог пока пуст.")
        return
    await message.answer(
        f"📚 <b>Каталог библиотеки</b>\nСтраница {page + 1}. Всего книг: {total}.",
        reply_markup=catalog_keyboard(books, page, total),
    )


async def send_loans(message: Message, loans: list[Loan], empty_text: str) -> None:
    if not loans:
        await message.answer(empty_text)
        return
    text = "📖 <b>Список выдач</b>\n\n" + "\n\n".join(
        format_loan(loan) for loan in loans[:15]
    )
    await message.answer(text, reply_markup=loans_keyboard(loans))
