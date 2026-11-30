from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


ALLOWED_STATUSES = {"available", "loaned", "archived"}


def validate_book_document(data: dict[str, Any]) -> None:
    """Validate a book document before it is sent to MongoDB."""
    required_text = ("title", "isbn")
    for key in required_text:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Поле '{key}' должно быть непустой строкой")

    authors = data.get("authors")
    if not isinstance(authors, list) or not authors or any(not isinstance(x, str) or not x.strip() for x in authors):
        raise ValueError("Поле 'authors' должно содержать хотя бы одного автора")

    genres = data.get("genres")
    if not isinstance(genres, list) or not genres or any(not isinstance(x, str) or not x.strip() for x in genres):
        raise ValueError("Поле 'genres' должно содержать хотя бы один жанр")

    publisher = data.get("publisher")
    if not isinstance(publisher, dict) or not publisher.get("name") or not publisher.get("city"):
        raise ValueError("Поле 'publisher' должно содержать name и city")

    year = data.get("year")
    current_year = datetime.now().year
    if isinstance(year, bool) or not isinstance(year, int) or not 1450 <= year <= current_year + 1:
        raise ValueError(f"Год издания должен быть в диапазоне 1450–{current_year + 1}")

    copies = data.get("copies")
    if not isinstance(copies, dict):
        raise ValueError("Поле 'copies' должно быть объектом с total и available")
    total, available = copies.get("total"), copies.get("available")
    for name, value in (("total", total), ("available", available)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"copies.{name} должно быть целым неотрицательным числом")
    if available > total:
        raise ValueError("Количество доступных экземпляров не может превышать общее количество")

    readers = data.get("readers", [])
    if not isinstance(readers, list):
        raise ValueError("Поле 'readers' должно быть массивом")

    status = data.get("status", "available")
    if status not in ALLOWED_STATUSES:
        raise ValueError(f"Недопустимый статус книги: {status}")

    rating = data.get("rating", 0.0)
    if isinstance(rating, bool) or not isinstance(rating, (int, float)) or not 0 <= rating <= 5:
        raise ValueError("Рейтинг должен находиться в диапазоне от 0 до 5")


@dataclass(slots=True)
class Book:
    title: str
    authors: list[str]
    publisher: dict[str, str]
    genres: list[str]
    year: int
    isbn: str
    copies: dict[str, int]
    readers: list[dict[str, Any]] = field(default_factory=list)
    status: str = "available"
    rating: float = 0.0

    def __post_init__(self) -> None:
        validate_book_document(self.to_document())

    def to_document(self) -> dict[str, Any]:
        return {
            "title": self.title.strip(),
            "authors": list(self.authors),
            "publisher": dict(self.publisher),
            "genres": list(self.genres),
            "year": self.year,
            "isbn": self.isbn.strip(),
            "copies": dict(self.copies),
            "readers": list(self.readers),
            "status": self.status,
            "rating": float(self.rating),
        }

    @classmethod
    def from_document(cls, data: dict[str, Any]) -> "Book":
        return cls(
            title=data["title"],
            authors=list(data["authors"]),
            publisher=dict(data["publisher"]),
            genres=list(data["genres"]),
            year=data["year"],
            isbn=data["isbn"],
            copies=dict(data["copies"]),
            readers=list(data.get("readers", [])),
            status=data.get("status", "available"),
            rating=float(data.get("rating", 0.0)),
        )
