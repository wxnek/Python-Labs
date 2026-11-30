from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


CATALOG_BUTTON = "📚 Каталог"
SEARCH_BUTTON = "🔎 Поиск книг"
MY_LOANS_BUTTON = "📖 Мои выдачи"
OVERDUE_BUTTON = "⏰ Просроченные"
ADMIN_BUTTON = "⚙️ Администратор"
ADD_BOOK_BUTTON = "➕ Добавить книгу"


def main_menu(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text=CATALOG_BUTTON), KeyboardButton(text=SEARCH_BUTTON)],
        [KeyboardButton(text=MY_LOANS_BUTTON), KeyboardButton(text=OVERDUE_BUTTON)],
    ]
    if is_admin:
        rows.append([KeyboardButton(text=ADMIN_BUTTON)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=ADD_BOOK_BUTTON)],
            [KeyboardButton(text=CATALOG_BUTTON)],
        ],
        resize_keyboard=True,
    )
