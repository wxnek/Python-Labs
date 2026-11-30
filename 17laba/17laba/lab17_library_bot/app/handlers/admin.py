from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.config import is_admin
from app.keyboards.inline import book_form_confirmation, delete_confirmation_keyboard
from app.keyboards.menu import ADD_BOOK_BUTTON, ADMIN_BUTTON, admin_menu
from app.services.library_service import (
    LibraryError,
    LibraryService,
    ValidationError,
    validate_book_data,
)
from app.states.book_states import BookCreation, BookEditing

router = Router(name="admin")


def _allowed(user_id: int, admin_ids: set[int] | frozenset[int]) -> bool:
    return is_admin(user_id, admin_ids)


@router.message(Command("admin"))
@router.message(F.text == ADMIN_BUTTON)
async def admin_panel(
    message: Message,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if message.from_user is None or not _allowed(message.from_user.id, admin_ids):
        await message.answer("Доступ запрещён. Раздел предназначен только для администратора.")
        return
    await message.answer(
        "⚙️ <b>Панель администратора</b>\n"
        "Здесь можно добавлять книги, изменять их названия и удалять записи каталога.",
        reply_markup=admin_menu(),
    )


@router.message(Command("addbook"))
@router.message(F.text == ADD_BOOK_BUTTON)
async def add_book_start(
    message: Message,
    state: FSMContext,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if message.from_user is None or not _allowed(message.from_user.id, admin_ids):
        await message.answer("Добавлять книги может только администратор.")
        return
    await state.clear()
    await state.set_state(BookCreation.title)
    await message.answer("Введите название книги (от 2 до 150 символов). Для отмены — /cancel.")


@router.message(BookCreation.title)
async def book_title_step(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not 2 <= len(title) <= 150:
        await message.answer("Название должно содержать от 2 до 150 символов. Повторите ввод.")
        return
    await state.update_data(title=title)
    await state.set_state(BookCreation.author)
    await message.answer("Введите имя автора.")


@router.message(BookCreation.author)
async def book_author_step(message: Message, state: FSMContext) -> None:
    author = (message.text or "").strip()
    if not 2 <= len(author) <= 100:
        await message.answer("Имя автора должно содержать от 2 до 100 символов. Повторите ввод.")
        return
    await state.update_data(author=author)
    await state.set_state(BookCreation.genre)
    await message.answer("Укажите жанр книги.")


@router.message(BookCreation.genre)
async def book_genre_step(message: Message, state: FSMContext) -> None:
    genre = (message.text or "").strip()
    if not 2 <= len(genre) <= 60:
        await message.answer("Жанр должен содержать от 2 до 60 символов. Повторите ввод.")
        return
    await state.update_data(genre=genre)
    await state.set_state(BookCreation.year)
    await message.answer("Введите год издания целым числом.")


@router.message(BookCreation.year)
async def book_year_step(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    try:
        year = int(value)
        validate_book_data("Название", "Автор", "Жанр", year, 1)
    except (ValueError, ValidationError):
        await message.answer("Год должен быть числом от 1450 до следующего календарного года.")
        return
    await state.update_data(year=year)
    await state.set_state(BookCreation.copies)
    await message.answer("Сколько экземпляров добавить? Укажите число от 1 до 100.")


@router.message(BookCreation.copies)
async def book_copies_step(message: Message, state: FSMContext) -> None:
    value = (message.text or "").strip()
    try:
        copies = int(value)
    except ValueError:
        await message.answer("Количество экземпляров должно быть целым числом от 1 до 100.")
        return
    if not 1 <= copies <= 100:
        await message.answer("Количество экземпляров должно быть от 1 до 100.")
        return
    await state.update_data(copies=copies)
    data = await state.get_data()
    await state.set_state(BookCreation.confirm)
    await message.answer(
        "Проверьте данные новой книги:\n\n"
        f"Название: <b>{escape(data['title'])}</b>\n"
        f"Автор: {escape(data['author'])}\n"
        f"Жанр: {escape(data['genre'])}\n"
        f"Год: {data['year']}\n"
        f"Экземпляров: {data['copies']}\n\n"
        "Сохранить запись?",
        reply_markup=book_form_confirmation(),
    )


@router.callback_query(F.data == "bookform:save")
async def save_book(
    callback: CallbackQuery,
    state: FSMContext,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if not _allowed(callback.from_user.id, admin_ids):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    data = await state.get_data()
    if not all(key in data for key in ("title", "author", "genre", "year", "copies")):
        await callback.answer("Данные формы устарели. Начните добавление заново.", show_alert=True)
        await state.clear()
        return
    try:
        book = await service.create_book(
            data["title"], data["author"], data["genre"], data["year"], data["copies"]
        )
    except (LibraryError, ValueError) as error:
        await callback.answer(str(error), show_alert=True)
        return
    await state.clear()
    await callback.answer("Книга добавлена")
    if callback.message is not None:
        await callback.message.answer(f"✅ Книга «{escape(book.title)}» добавлена в каталог.")


@router.callback_query(F.data == "bookform:cancel")
async def cancel_book_form(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer("Добавление отменено")
    if callback.message is not None:
        await callback.message.answer("Добавление книги отменено.")


@router.callback_query(F.data.startswith("book:edit:"))
async def edit_book_start(
    callback: CallbackQuery,
    state: FSMContext,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if not _allowed(callback.from_user.id, admin_ids):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    try:
        book_id = int((callback.data or "").split(":")[-1])
        book = await service.get_book(book_id)
    except (ValueError, LibraryError) as error:
        await callback.answer(str(error) or "Книга не найдена", show_alert=True)
        return
    await state.clear()
    await state.update_data(edit_book_id=book_id)
    await state.set_state(BookEditing.title)
    await callback.answer()
    if callback.message is not None:
        await callback.message.answer(
            f"Введите новое название для книги «{escape(book.title)}» (2–150 символов)."
        )


@router.message(BookEditing.title)
async def edit_book_title(
    message: Message,
    state: FSMContext,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if message.from_user is None or not _allowed(message.from_user.id, admin_ids):
        await state.clear()
        await message.answer("Доступ запрещён.")
        return
    data = await state.get_data()
    try:
        book = await service.update_book_title(int(data["edit_book_id"]), message.text or "")
    except (LibraryError, KeyError, ValueError) as error:
        await message.answer(str(error))
        return
    await state.clear()
    await message.answer(f"✅ Название изменено. Теперь книга называется «{escape(book.title)}».")


@router.callback_query(F.data.startswith("book:delete:"))
async def delete_book_prompt(
    callback: CallbackQuery,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if not _allowed(callback.from_user.id, admin_ids):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    try:
        book_id = int((callback.data or "").split(":")[-1])
    except ValueError:
        await callback.answer("Некорректный идентификатор", show_alert=True)
        return
    await callback.answer()
    if callback.message is not None:
        await callback.message.answer(
            "Вы действительно хотите удалить эту книгу из каталога?",
            reply_markup=delete_confirmation_keyboard(book_id),
        )


@router.callback_query(F.data.startswith("book:delete_yes:"))
async def delete_book_confirm(
    callback: CallbackQuery,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    if not _allowed(callback.from_user.id, admin_ids):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    try:
        book_id = int((callback.data or "").split(":")[-1])
        await service.delete_book(book_id)
    except (ValueError, LibraryError) as error:
        await callback.answer(str(error), show_alert=True)
        return
    await callback.answer("Книга удалена")
    if callback.message is not None:
        await callback.message.answer("Запись удалена из каталога.")


@router.callback_query(F.data.startswith("book:delete_no:"))
async def delete_book_cancel(callback: CallbackQuery) -> None:
    await callback.answer("Удаление отменено")
    if callback.message is not None:
        await callback.message.answer("Удаление книги отменено.")
