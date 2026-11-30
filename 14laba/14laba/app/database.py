"""Подключение к БД и фабрика SQLAlchemy Session."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Базовый класс всех ORM-моделей."""


def build_engine(database_url: str) -> Engine:
    """Создаёт SQLAlchemy Engine с настройками для выбранной СУБД."""
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    return create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )


engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Предоставляет отдельную сессию БД на время HTTP-запроса."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_schema() -> None:
    """Создаёт таблицы, описанные ORM-моделями."""
    # Импорт нужен, чтобы модель зарегистрировалась в Base.metadata.
    from app.models.book import Book  # noqa: F401

    Base.metadata.create_all(bind=engine)
