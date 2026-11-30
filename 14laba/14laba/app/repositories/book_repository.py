"""SQLAlchemy-запросы к таблице books."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.book import Book
from app.schemas.book import BookSortField, SortOrder


class DuplicateISBNError(Exception):
    """ISBN уже используется другой книгой."""


class BookRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, data: dict[str, Any]) -> Book:
        book = Book(**data)
        self.session.add(book)
        try:
            self.session.commit()
            self.session.refresh(book)
        except IntegrityError as exc:
            self.session.rollback()
            message = str(exc.orig).lower()
            if "isbn" in message and ("unique" in message or "duplicate key" in message):
                raise DuplicateISBNError from exc
            raise
        return book

    def get_by_id(self, book_id: int) -> Book | None:
        return self.session.get(Book, book_id)

    def list_books(
        self,
        *,
        genre: str | None = None,
        author: str | None = None,
        publication_year: int | None = None,
        min_year: int | None = None,
        max_year: int | None = None,
        min_rating: float | None = None,
        sort_by: BookSortField = "title",
        order: SortOrder = "asc",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Book], int]:
        conditions = []
        if genre:
            conditions.append(Book.genre_normalized == genre.casefold())
        if author:
            conditions.append(Book.author_normalized.contains(author.casefold()))
        if publication_year is not None:
            conditions.append(Book.publication_year == publication_year)
        if min_year is not None:
            conditions.append(Book.publication_year >= min_year)
        if max_year is not None:
            conditions.append(Book.publication_year <= max_year)
        if min_rating is not None:
            conditions.append(Book.rating >= min_rating)

        base_stmt = select(Book).where(*conditions)
        total = self.session.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0

        sort_column = getattr(Book, sort_by)
        sort_expression = sort_column.desc() if order == "desc" else sort_column.asc()
        stmt = base_stmt.order_by(sort_expression, Book.id.asc()).offset(offset).limit(limit)
        return list(self.session.scalars(stmt).all()), int(total)

    def search(self, query: str, *, limit: int = 20, offset: int = 0) -> tuple[list[Book], int]:
        normalized = query.strip().casefold()
        condition = or_(
            Book.title_normalized.contains(normalized),
            Book.author_normalized.contains(normalized),
            Book.publisher_normalized.contains(normalized),
            Book.isbn.contains(query.strip()),
            Book.genre_normalized.contains(normalized),
        )
        stmt = select(Book).where(condition)
        total = self.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.session.scalars(
            stmt.order_by(Book.title.asc(), Book.id.asc()).offset(offset).limit(limit)
        ).all()
        return list(items), int(total)

    def update(self, book: Book, data: dict[str, Any]) -> Book:
        for field, value in data.items():
            setattr(book, field, value)
        try:
            self.session.commit()
            self.session.refresh(book)
        except IntegrityError as exc:
            self.session.rollback()
            message = str(exc.orig).lower()
            if "isbn" in message and ("unique" in message or "duplicate key" in message):
                raise DuplicateISBNError from exc
            raise
        return book

    def delete(self, book: Book) -> None:
        self.session.delete(book)
        self.session.commit()

    def statistics(self) -> dict[str, Any]:
        total = self.session.scalar(select(func.count(Book.id))) or 0
        average = self.session.scalar(select(func.avg(Book.rating))) or 0.0
        rows = self.session.execute(
            select(Book.genre, func.count(Book.id).label("count"))
            .group_by(Book.genre)
            .order_by(func.count(Book.id).desc(), Book.genre.asc())
        ).all()
        return {
            "total_books": int(total),
            "average_rating": round(float(average), 2),
            "genre_distribution": [{"genre": genre, "count": int(count)} for genre, count in rows],
        }
