from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints
from library_app.config import settings


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReaderCreate(BaseModel):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


class ReaderOut(ORMModel):
    id: int
    full_name: str
    email: EmailStr
    role: Literal["reader", "librarian"]
    is_active: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthorCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    biography: str | None = Field(default=None, max_length=3000)


class AuthorOut(ORMModel):
    id: int
    name: str
    biography: str | None


class BookCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    isbn: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=20)]
    publication_year: int | None = Field(default=None, ge=1450, le=2100)
    description: str | None = Field(default=None, max_length=5000)
    total_copies: int = Field(default=1, ge=1, le=10000)
    author_ids: list[int] = Field(default_factory=list, max_length=20)


class BookUpdate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)] | None = None
    isbn: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=20)] | None = None
    publication_year: int | None = Field(default=None, ge=1450, le=2100)
    description: str | None = Field(default=None, max_length=5000)
    total_copies: int | None = Field(default=None, ge=1, le=10000)
    author_ids: list[int] | None = Field(default=None, max_length=20)


class BookOut(ORMModel):
    id: int
    title: str
    isbn: str
    publication_year: int | None
    description: str | None
    total_copies: int
    available_copies: int
    created_at: datetime
    authors: list[AuthorOut]


class LoanCreate(BaseModel):
    book_id: int = Field(gt=0)
    loan_days: int = Field(default=settings.default_loan_days, ge=1, le=settings.max_loan_days)


class BookBrief(ORMModel):
    id: int
    title: str
    isbn: str


class LoanOut(ORMModel):
    id: int
    reader_id: int
    book_id: int
    book: BookBrief
    loaned_at: datetime
    due_at: datetime
    returned_at: datetime | None
    status: Literal["active", "returned"]


class HealthOut(BaseModel):
    status: Literal["healthy"] = "healthy"
