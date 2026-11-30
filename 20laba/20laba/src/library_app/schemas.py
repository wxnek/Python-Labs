"""Pydantic request and response schemas."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuthorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    biography: str | None = Field(default=None, max_length=4000)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least two non-space characters")
        return normalized


class AuthorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    biography: str | None


class ReaderCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=254)
    is_active: bool = True

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Full name must contain at least two non-space characters")
        return normalized

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized


class ReaderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    is_active: bool
    created_at: datetime


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    isbn: str = Field(min_length=10, max_length=17)
    published_year: int | None = Field(default=None, ge=1450, le=2100)
    total_copies: int = Field(default=1, ge=1, le=100_000)
    author_ids: list[int] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Title cannot be empty")
        return normalized

    @field_validator("isbn")
    @classmethod
    def normalize_isbn(cls, value: str) -> str:
        normalized = value.replace("-", "").replace(" ", "").upper()
        if not re.fullmatch(r"(?:\d{10}|\d{13}|\d{9}X)", normalized):
            raise ValueError("ISBN must contain 10 or 13 digits (or 9 digits and X)")
        return normalized


class BookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    isbn: str | None = Field(default=None, min_length=10, max_length=17)
    published_year: int | None = Field(default=None, ge=1450, le=2100)
    total_copies: int | None = Field(default=None, ge=1, le=100_000)
    author_ids: list[int] | None = None

    @field_validator("title", "isbn", "total_copies", mode="before")
    @classmethod
    def required_update_values_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        normalized = value.strip()
        if not normalized:
            raise ValueError("Title cannot be empty")
        return normalized

    @field_validator("isbn")
    @classmethod
    def normalize_isbn(cls, value: str | None) -> str | None:
        if value is None:
            return value
        normalized = value.replace("-", "").replace(" ", "").upper()
        if not re.fullmatch(r"(?:\d{10}|\d{13}|\d{9}X)", normalized):
            raise ValueError("ISBN must contain 10 or 13 digits (or 9 digits and X)")
        return normalized


class AuthorBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class BookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    isbn: str
    published_year: int | None
    total_copies: int
    available_copies: int
    authors: list[AuthorBrief]
    created_at: datetime


class LoanCreate(BaseModel):
    reader_id: int = Field(gt=0)
    book_id: int = Field(gt=0)
    due_at: datetime

    @field_validator("due_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("due_at must include a timezone, for example Z or +00:00")
        return value


class LoanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reader_id: int
    book_id: int
    borrowed_at: datetime
    due_at: datetime
    returned_at: datetime | None
