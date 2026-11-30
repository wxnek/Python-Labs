"""SQLAlchemy repository methods for library entities."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from library_app.models import Author, Book, Loan, Reader


class LibraryRepository:
    """Encapsulates database reads; business rules live in the service layer."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_author(self, author_id: int) -> Author | None:
        return self.session.get(Author, author_id)

    def list_authors(self) -> list[Author]:
        statement = select(Author).order_by(Author.full_name.asc())
        return list(self.session.scalars(statement).all())

    def get_reader(self, reader_id: int) -> Reader | None:
        return self.session.get(Reader, reader_id)

    def list_readers(self) -> list[Reader]:
        statement = select(Reader).order_by(Reader.full_name.asc())
        return list(self.session.scalars(statement).all())

    def get_book(self, book_id: int) -> Book | None:
        statement = (
            select(Book)
            .options(selectinload(Book.authors))
            .where(Book.id == book_id)
        )
        return self.session.scalar(statement)

    def list_books(
        self,
        *,
        query: str | None = None,
        available_only: bool = False,
        author_id: int | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
    ) -> list[Book]:
        statement = select(Book).options(selectinload(Book.authors))
        if query:
            pattern = f"%{query.strip()}%"
            statement = statement.where(or_(Book.title.ilike(pattern), Book.isbn.ilike(pattern)))
        if available_only:
            statement = statement.where(Book.available_copies > 0)
        if author_id is not None:
            statement = statement.join(Book.authors).where(Author.id == author_id)
        sort_column = Book.published_year if sort_by == "year" else Book.title
        statement = statement.order_by(
            sort_column.desc() if sort_order == "desc" else sort_column.asc(),
            Book.id.asc(),
        )
        return list(self.session.scalars(statement).unique().all())

    def get_loan(self, loan_id: int) -> Loan | None:
        return self.session.get(Loan, loan_id)

    def list_reader_loans(self, reader_id: int) -> list[Loan]:
        statement = (
            select(Loan)
            .where(Loan.reader_id == reader_id)
            .order_by(Loan.borrowed_at.desc(), Loan.id.desc())
        )
        return list(self.session.scalars(statement).all())

    def reader_has_active_loan(self, reader_id: int, book_id: int) -> bool:
        statement = select(Loan.id).where(
            Loan.reader_id == reader_id,
            Loan.book_id == book_id,
            Loan.returned_at.is_(None),
        )
        return self.session.scalar(statement) is not None

    def book_has_loan_history(self, book_id: int) -> bool:
        statement = select(Loan.id).where(Loan.book_id == book_id).limit(1)
        return self.session.scalar(statement) is not None
