from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import is_admin
from app.keyboards.menu import (
    CATALOG_BUTTON,
    MY_LOANS_BUTTON,
    OVERDUE_BUTTON,
    SEARCH_BUTTON,
    main_menu,
)
from app.presenters import send_catalog, send_loans
from app.services.library_service import LibraryService
from app.states.book_states import BookSearch

router = Router(name="common")


@router.message(Command("start"))
async def start_command(
    message: Message,
    state: FSMContext,
    service: LibraryService,
    admin_ids: set[int] | frozenset[int],
) -> None:
    await state.clear()
    user = message.from_user
    if user is not None:
        full_name = user.full_name or user.first_name or "Читатель"
        await service.register_reader(user.id, full_name, user.username)
    admin = is_admin(user.id if user else None, admin_ids)
    await message.answer(
        "Здравствуйте! Это бот библиотеки. Здесь можно просматривать каталог, "
        "искать книги, оформлять выдачу и возвращать литературу.\n\n"
        "Выберите нужный раздел в меню ниже.",
        reply_markup=main_menu(admin),
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "<b>Справка по боту</b>\n"
        "/start — главное меню\n"
        "/books — каталог книг\n"
        "/search — поиск книги\n"
        "/loans — мои выдачи\n"
        "/overdue — список просроченных выдач\n"
        "/myid — показать ваш Telegram ID\n"
        "/cancel — отменить текущий диалог\n\n"
        "Выдача оформляется на 14 дней. Возврат можно выполнить в разделе «Мои выдачи»."
    )


@router.message(Command("cancel"))
async def cancel_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Текущая операция отменена.")


@router.message(Command("myid"))
async def my_id_command(message: Message) -> None:
    if message.from_user is None:
        return
    await message.answer(f"Ваш Telegram ID: <code>{message.from_user.id}</code>")


@router.message(Command("books"))
@router.message(F.text == CATALOG_BUTTON)
async def catalog_command(
    message: Message, state: FSMContext, service: LibraryService
) -> None:
    await state.clear()
    await send_catalog(message, service)


@router.message(Command("search"))
@router.message(F.text == SEARCH_BUTTON)
async def search_command(message: Message, state: FSMContext) -> None:
    await state.set_state(BookSearch.query)
    await message.answer("Введите название книги, автора или жанр для поиска.\nДля отмены используйте /cancel.")


@router.message(Command("loans"))
@router.message(F.text == MY_LOANS_BUTTON)
async def my_loans_command(
    message: Message, state: FSMContext, service: LibraryService
) -> None:
    await state.clear()
    if message.from_user is None:
        return
    loans = await service.my_loans(message.from_user.id)
    await send_loans(message, loans, "У вас пока нет выдач. Выберите книгу в каталоге.")


@router.message(Command("overdue"))
@router.message(F.text == OVERDUE_BUTTON)
async def overdue_command(
    message: Message, state: FSMContext, service: LibraryService
) -> None:
    await state.clear()
    loans = await service.overdue_loans()
    if not loans:
        await message.answer("Просроченных выдач нет.")
        return
    text = "⏰ <b>Просроченные книги</b>\n\n" + "\n\n".join(
        f"• <b>{escape(loan.book_title)}</b> — {escape(loan.author)}\n"
        f"  Читатель: {escape(loan.reader_name)}\n"
        f"  Срок возврата: {loan.due_at}"
        for loan in loans[:20]
    )
    await message.answer(text)
