from aiogram.fsm.state import State, StatesGroup


class BookCreation(StatesGroup):
    title = State()
    author = State()
    genre = State()
    year = State()
    copies = State()
    confirm = State()


class BookEditing(StatesGroup):
    title = State()


class BookSearch(StatesGroup):
    query = State()
