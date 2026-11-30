from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookCreate(BaseModel):
    title: str = Field(min_length=1, max_length=220)
    author: str = Field(min_length=2, max_length=180)
    genre: str = Field(min_length=2, max_length=80)
    published_year: int = Field(ge=1400, le=2100)
    isbn: str = Field(min_length=10, max_length=20)
    publisher: str = Field(min_length=2, max_length=160)
    total_copies: int = Field(ge=1, le=10000)
    rating: float = Field(default=0.0, ge=0, le=5)


class BookUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=220)
    author: str | None = Field(default=None, min_length=2, max_length=180)
    genre: str | None = Field(default=None, min_length=2, max_length=80)
    published_year: int | None = Field(default=None, ge=1400, le=2100)
    isbn: str | None = Field(default=None, min_length=10, max_length=20)
    publisher: str | None = Field(default=None, min_length=2, max_length=160)
    total_copies: int | None = Field(default=None, ge=1, le=10000)
    rating: float | None = Field(default=None, ge=0, le=5)


class BookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    author: str
    genre: str
    published_year: int
    isbn: str
    publisher: str
    total_copies: int
    available_copies: int
    rating: float


class AvailabilityOut(BaseModel):
    book_id: int
    total_copies: int
    available_copies: int
    is_available: bool


class ReservationOut(BaseModel):
    book_id: int
    title: str
    available_copies: int
