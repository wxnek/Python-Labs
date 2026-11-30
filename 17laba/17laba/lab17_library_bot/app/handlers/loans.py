from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.presenters import format_loan
from app.services.library_service import LibraryError, LibraryService

router = Router(name="loans")


@router.callback_query(F.data.startswith("book:issue:"))
async def issue_book(callback: CallbackQuery, service: LibraryService) -> None:
    user = callback.from_user
    try:
        book_id = int((callback.data or "").split(":")[-1])
        loan = await service.issue_book(
            book_id=book_id,
            telegram_id=user.id,
            full_name=user.full_name or user.first_name or "Читатель",
            username=user.username,
            days=14,
        )
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return
    except LibraryError as error:
        await callback.answer(str(error), show_alert=True)
        return
    await callback.answer("Книга выдана")
    if callback.message is not None:
        await callback.message.answer(
            "✅ <b>Выдача оформлена</b>\n\n"
            f"{format_loan(loan)}\n\n"
            "Срок возврата — 14 дней. Посмотреть выдачи можно в разделе «Мои выдачи»."
        )


@router.callback_query(F.data.startswith("loan:return:"))
async def return_book(callback: CallbackQuery, service: LibraryService) -> None:
    try:
        loan_id = int((callback.data or "").split(":")[-1])
        loan = await service.return_book(loan_id, callback.from_user.id)
    except ValueError as error:
        await callback.answer(str(error), show_alert=True)
        return
    except LibraryError as error:
        await callback.answer(str(error) or "Не удалось вернуть книгу", show_alert=True)
        return
    await callback.answer("Книга возвращена")
    if callback.message is not None:
        await callback.message.answer(
            f"✅ Книга «{escape(loan.book_title)}» возвращена. Спасибо!"
        )
