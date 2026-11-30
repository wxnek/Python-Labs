from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    database_path: Path


def load_settings() -> Settings:
    """Загружает настройки из .env и переменных окружения."""
    load_dotenv(BASE_DIR / ".env")

    token = os.getenv("BOT_TOKEN", "").strip()
    admin_ids: set[int] = set()
    raw_admin_ids = os.getenv("ADMIN_IDS", "")
    for value in raw_admin_ids.split(","):
        value = value.strip()
        if not value:
            continue
        try:
            admin_ids.add(int(value))
        except ValueError as error:
            raise ValueError(f"Некорректный Telegram ID администратора: {value}") from error

    raw_database_path = os.getenv("DATABASE_PATH", "data/library.db").strip()
    database_path = Path(raw_database_path)
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path

    return Settings(
        bot_token=token,
        admin_ids=frozenset(admin_ids),
        database_path=database_path,
    )


def is_admin(user_id: int | None, admin_ids: set[int] | frozenset[int]) -> bool:
    """Проверяет, входит ли Telegram-пользователь в список администраторов."""
    return user_id is not None and user_id in admin_ids
