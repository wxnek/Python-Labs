from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Book:
    id: int
    title: str
    author_id: int
    author: str
    genre: str
    year: int
    copies_total: int
    copies_available: int


@dataclass(frozen=True, slots=True)
class Loan:
    id: int
    book_id: int
    book_title: str
    author: str
    reader_id: int
    reader_name: str
    issued_at: str
    due_at: str
    returned_at: str | None

    @property
    def is_overdue(self) -> bool:
        from datetime import date

        return self.returned_at is None and self.due_at < date.today().isoformat()
