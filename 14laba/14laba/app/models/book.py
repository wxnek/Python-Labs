"""ORM-модель книги."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, Float, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.database import Base


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("publication_year >= 1450 AND publication_year <= 2100", name="ck_books_publication_year"),
        CheckConstraint("copies_count >= 0", name="ck_books_copies_count"),
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_books_rating"),
        Index("ix_books_title_normalized", "title_normalized"),
        Index("ix_books_author_normalized", "author_normalized"),
        Index("ix_books_genre_normalized", "genre_normalized"),
        Index("ix_books_publication_year", "publication_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    title_normalized: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str] = mapped_column(String(150), nullable=False)
    author_normalized: Mapped[str] = mapped_column(String(150), nullable=False)
    genre: Mapped[str] = mapped_column(String(80), nullable=False)
    genre_normalized: Mapped[str] = mapped_column(String(80), nullable=False)
    publication_year: Mapped[int] = mapped_column(Integer, nullable=False)
    isbn: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    publisher: Mapped[str] = mapped_column(String(150), nullable=False)
    publisher_normalized: Mapped[str] = mapped_column(String(150), nullable=False)
    copies_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @validates("title")
    def normalize_title(self, key: str, value: str) -> str:
        self.title_normalized = value.casefold()
        return value

    @validates("author")
    def normalize_author(self, key: str, value: str) -> str:
        self.author_normalized = value.casefold()
        return value

    @validates("genre")
    def normalize_genre(self, key: str, value: str) -> str:
        self.genre_normalized = value.casefold()
        return value

    @validates("publisher")
    def normalize_publisher(self, key: str, value: str) -> str:
        self.publisher_normalized = value.casefold()
        return value

    def __repr__(self) -> str:
        return f"Book(id={self.id!r}, title={self.title!r}, isbn={self.isbn!r})"
