"""FastAPI dependencies: сессия БД, кэш и сервис."""

from fastapi import Depends, Request
from sqlalchemy.orm import Session, sessionmaker

from app.cache import BookCache
from app.database import SessionLocal, get_db
from app.repositories.book_repository import BookRepository
from app.services.book_service import BookService


def get_session_factory() -> sessionmaker[Session]:
    """Возвращает фабрику сессий для фонового/поточного выполнения БД."""
    return SessionLocal


def get_cache(request: Request) -> BookCache:
    return request.app.state.cache


def get_book_service(
    session: Session = Depends(get_db),
    cache: BookCache = Depends(get_cache),
) -> BookService:
    return BookService(BookRepository(session), cache)
