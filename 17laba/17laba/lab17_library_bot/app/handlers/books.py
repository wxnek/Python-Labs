from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.config import is_admin
from app.keyboards.inline import book_actions_keyboard, catalog_keyboard, search_results_keyboard
from app.presenters import format_book, send_catalog
from app.services.library_service import LibraryService, NotFoundError, ValidationError
from app.states.book_states import BookSearch

router = Router(name="books")


@router.message(BookSearch.query)
async def search_results(message: Message, state: FSMContext, service: LibraryService) -> None:
    query = message.text or ""
    try:
        books = await service.search_books(query)
    except ValidationError as error:
        await message.answer(str(error))
        return
    await state.clear()
    if not books:
        await message.answer("По вашему запросу ничего не найдено.")
        return
    await message.answer(
        f"🔎 Результаты поиска: {len(books)}\nВыберите книгу:",
        reply_markup=search_results_keyboard(books),
    )


@router.callback_query(F.data.startswith("catalog:page:"))
async def catalog_page(
    callback: CallbackQuery,
    service: LibraryService,
) -> None:
    if callback.message is None:
        await callback.answer()
        return
    try:
        page = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Некорректный номер страницы", show_alert=True)
        return
    if page < 0:
        await callback.answer("Такой страницы нет", show_alert=True)
        return
    await callback.answer()
    await send_catalog(callback.message, service, page)


@router.callback_query(F.data.startswith("book:show:"))
async def show_book(
    callback: CallbackQuery,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if callback.message is None:
        await callback.answer()
        return
    try:
        book_id = int((callback.data or "").split(":")[-1])
        book = await service.get_book(book_id)
    except (ValueError, NotFoundError) as error:
        await callback.answer(str(error) or "Книга не найдена", show_alert=True)
        return
    await callback.answer()
    await callback.message.answer(
        format_book(book),
        reply_markup=book_actions_keyboard(book, is_admin(callback.from_user.id, admin_ids)),
    )
