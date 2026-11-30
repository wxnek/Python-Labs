"""Pydantic-схемы для создания, изменения и выдачи книг."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Title = Annotated[str, Field(min_length=1, max_length=200)]
Author = Annotated[str, Field(min_length=1, max_length=150)]
Genre = Annotated[str, Field(min_length=2, max_length=80)]
Publisher = Annotated[str, Field(min_length=1, max_length=150)]
ISBN = Annotated[str, Field(min_length=10, max_length=20, pattern=r"^[0-9Xx-]+$")]


class BookCreate(BaseModel):
    """Полный набор данных, необходимый для добавления книги."""

    title: Title
    author: Author
    genre: Genre
    publication_year: int = Field(ge=1450, le=2100)
    isbn: ISBN
    publisher: Publisher
    copies_count: int = Field(ge=0)
    rating: float = Field(ge=0, le=5)

    @field_validator("title", "author", "genre", "isbn", "publisher")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Поле не должно состоять только из пробелов")
        return value


class BookUpdate(BaseModel):
    """Схема частичного обновления книги (PATCH)."""

    title: Title | None = None
    author: Author | None = None
    genre: Genre | None = None
    publication_year: int | None = Field(default=None, ge=1450, le=2100)
    isbn: ISBN | None = None
    publisher: Publisher | None = None
    copies_count: int | None = Field(default=None, ge=0)
    rating: float | None = Field(default=None, ge=0, le=5)

    @field_validator("title", "author", "genre", "isbn", "publisher")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Поле не должно состоять только из пробелов")
        return value

    @model_validator(mode="after")
    def validate_patch(self) -> "BookUpdate":
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одно поле для изменения")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"Поле '{field_name}' не может быть null")
        return self


class BookResponse(BookCreate):
    """Публичное представление книги."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class BookPage(BaseModel):
    """Страница результатов с метаданными пагинации."""

    items: list[BookResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class GenreStatistic(BaseModel):
    genre: str
    count: int = Field(ge=0)


class BookStatistics(BaseModel):
    total_books: int = Field(ge=0)
    average_rating: float = Field(ge=0, le=5)
    genre_distribution: list[GenreStatistic]


BookSortField = Literal["title", "author", "publication_year", "rating", "genre"]
SortOrder = Literal["asc", "desc"]
