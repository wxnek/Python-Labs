from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.models import Book, Loan


PAGE_SIZE = 8


def catalog_keyboard(books: list[Book], page: int, total_books: int) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{book.title[:34]} · {book.copies_available}/{book.copies_total}",
                callback_data=f"book:show:{book.id}",
            )
        ]
        for book in books
    ]
    total_pages = max(1, (total_books + PAGE_SIZE - 1) // PAGE_SIZE)
    navigation: list[InlineKeyboardButton] = []
    if page > 0:
        navigation.append(
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"catalog:page:{page - 1}")
        )
    if page + 1 < total_pages:
        navigation.append(
            InlineKeyboardButton(text="Вперёд ➡️", callback_data=f"catalog:page:{page + 1}")
        )
    if navigation:
        rows.append(navigation)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def search_results_keyboard(books: list[Book]) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{book.title[:34]} · {book.copies_available}/{book.copies_total}",
                callback_data=f"book:show:{book.id}",
            )
        ]
        for book in books
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_actions_keyboard(book: Book, is_admin: bool) -> InlineKeyboardMarkup:
    rows = []
    if book.copies_available > 0:
        rows.append(
            [InlineKeyboardButton(text="📥 Выдать книгу", callback_data=f"book:issue:{book.id}")]
        )
    if is_admin:
        rows.append(
            [
                InlineKeyboardButton(text="✏️ Изменить название", callback_data=f"book:edit:{book.id}"),
                InlineKeyboardButton(text="🗑 Удалить", callback_data=f"book:delete:{book.id}"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def delete_confirmation_keyboard(book_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, удалить", callback_data=f"book:delete_yes:{book_id}"),
                InlineKeyboardButton(text="Отмена", callback_data=f"book:delete_no:{book_id}"),
            ]
        ]
    )


def loans_keyboard(loans: list[Loan]) -> InlineKeyboardMarkup | None:
    rows = [
        [
            InlineKeyboardButton(
                text=f"Вернуть: {loan.book_title[:28]}",
                callback_data=f"loan:return:{loan.id}",
            )
        ]
        for loan in loans
        if loan.returned_at is None
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


def book_form_confirmation() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Сохранить", callback_data="bookform:save"),
                InlineKeyboardButton(text="Отмена", callback_data="bookform:cancel"),
            ]
        ]
    )
