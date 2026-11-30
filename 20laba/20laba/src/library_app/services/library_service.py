"""Library business operations and transactional workflows."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_app.errors import BusinessRuleError, ConflictError, NotFoundError
from library_app.models import Author, Book, Loan, Reader
from library_app.repositories.library_repository import LibraryRepository
from library_app.schemas import AuthorCreate, BookCreate, BookUpdate, LoanCreate, ReaderCreate

logger = logging.getLogger(__name__)


class LibraryService:
    """Coordinates repositories and applies library business rules."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = LibraryRepository(session)

    def _commit(self, conflict_message: str) -> None:
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError(conflict_message) from exc

    def create_author(self, data: AuthorCreate) -> Author:
        author = Author(full_name=data.full_name.strip(), biography=data.biography)
        self.session.add(author)
        self._commit("Author could not be saved because a constraint was violated")
        self.session.refresh(author)
        logger.info("author_created author_id=%s", author.id)
        return author

    def list_authors(self) -> list[Author]:
        return self.repository.list_authors()

    def create_reader(self, data: ReaderCreate) -> Reader:
        reader = Reader(
            full_name=data.full_name.strip(),
            email=data.email,
            is_active=data.is_active,
        )
        self.session.add(reader)
        self._commit("A reader with this email already exists")
        self.session.refresh(reader)
        logger.info("reader_created reader_id=%s", reader.id)
        return reader

    def get_reader(self, reader_id: int) -> Reader:
        reader = self.repository.get_reader(reader_id)
        if reader is None:
            raise NotFoundError(f"Reader with id {reader_id} was not found")
        return reader

    def list_readers(self) -> list[Reader]:
        return self.repository.list_readers()

    def create_book(self, data: BookCreate) -> Book:
        author_ids = list(dict.fromkeys(data.author_ids))
        authors = [self.repository.get_author(author_id) for author_id in author_ids]
        if any(author is None for author in authors):
            raise NotFoundError("One or more authors were not found")
        book = Book(
            title=data.title,
            isbn=data.isbn,
            published_year=data.published_year,
            total_copies=data.total_copies,
            available_copies=data.total_copies,
            authors=[author for author in authors if author is not None],
        )
        self.session.add(book)
        self._commit("A book with this ISBN already exists")
        result = self.repository.get_book(book.id)
        if result is None:  # Defensive: a successful commit must make the row visible.
            raise NotFoundError("Created book could not be reloaded")
        logger.info("book_created book_id=%s isbn=%s", result.id, result.isbn)
        return result

    def get_book(self, book_id: int) -> Book:
        book = self.repository.get_book(book_id)
        if book is None:
            raise NotFoundError(f"Book with id {book_id} was not found")
        return book

    def list_books(
        self,
        *,
        query: str | None = None,
        available_only: bool = False,
        author_id: int | None = None,
        sort_by: str = "title",
        sort_order: str = "asc",
    ) -> list[Book]:
        return self.repository.list_books(
            query=query,
            available_only=available_only,
            author_id=author_id,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    def update_book(self, book_id: int, data: BookUpdate) -> Book:
        book = self.get_book(book_id)
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise BusinessRuleError("At least one field must be provided for update")

        if "author_ids" in changes:
            author_ids = list(dict.fromkeys(changes.pop("author_ids") or []))
            authors = [self.repository.get_author(author_id) for author_id in author_ids]
            if any(author is None for author in authors):
                raise NotFoundError("One or more authors were not found")
            book.authors = [author for author in authors if author is not None]

        if "total_copies" in changes:
            new_total = changes.pop("total_copies")
            currently_loaned = book.total_copies - book.available_copies
            if new_total < currently_loaned:
                raise BusinessRuleError(
                    f"Cannot reduce total copies below the {currently_loaned} copies currently on loan"
                )
            book.total_copies = new_total
            book.available_copies = new_total - currently_loaned

        for field, value in changes.items():
            setattr(book, field, value)

        self._commit("Book update conflicts with existing data")
        result = self.repository.get_book(book_id)
        if result is None:
            raise NotFoundError(f"Book with id {book_id} was not found after update")
        logger.info("book_updated book_id=%s", book_id)
        return result

    def delete_book(self, book_id: int) -> None:
        book = self.get_book(book_id)
        if self.repository.book_has_loan_history(book_id):
            raise ConflictError("A book with loan history cannot be deleted")
        self.session.delete(book)
        self._commit("Book could not be deleted because it is referenced by other data")
        logger.info("book_deleted book_id=%s", book_id)

    def create_loan(self, data: LoanCreate) -> Loan:
        """Issue a book and create its loan record in one DB transaction."""
        reader = self.repository.get_reader(data.reader_id)
        if reader is None:
            raise NotFoundError(f"Reader with id {data.reader_id} was not found")
        if not reader.is_active:
            raise BusinessRuleError("Inactive readers cannot borrow books")

        book = self.repository.get_book(data.book_id)
        if book is None:
            raise NotFoundError(f"Book with id {data.book_id} was not found")
        if data.due_at <= datetime.now(UTC):
            raise BusinessRuleError("The due date must be in the future")
        if self.repository.reader_has_active_loan(data.reader_id, data.book_id):
            raise ConflictError("This reader already has an active loan for this book")

        try:
            # The conditional UPDATE atomically reserves one available copy.
            # The UPDATE and INSERT are committed together or rolled back together.
            result = self.session.execute(
                update(Book)
                .where(Book.id == data.book_id, Book.available_copies > 0)
                .values(available_copies=Book.available_copies - 1)
            )
            if result.rowcount != 1:
                raise BusinessRuleError("No available copies of this book")

            loan = Loan(
                reader_id=data.reader_id,
                book_id=data.book_id,
                borrowed_at=datetime.now(UTC),
                due_at=data.due_at,
            )
            self.session.add(loan)
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError("Loan could not be created because the data conflicts with an existing record") from exc
        except Exception:
            self.session.rollback()
            raise

        self.session.refresh(loan)
        logger.info(
            "book_issued loan_id=%s reader_id=%s book_id=%s",
            loan.id,
            loan.reader_id,
            loan.book_id,
        )
        return loan

    def return_loan(self, loan_id: int) -> Loan:
        """Return a loan and increase the available copy count atomically."""
        loan = self.repository.get_loan(loan_id)
        if loan is None:
            raise NotFoundError(f"Loan with id {loan_id} was not found")
        if loan.returned_at is not None:
            raise ConflictError("This book has already been returned")

        try:
            book = self.repository.get_book(loan.book_id)
            if book is None:
                raise NotFoundError(f"Book with id {loan.book_id} was not found")
            loan.returned_at = datetime.now(UTC)
            book.available_copies += 1
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError("Book return could not be saved") from exc
        except Exception:
            self.session.rollback()
            raise

        self.session.refresh(loan)
        logger.info("book_returned loan_id=%s book_id=%s", loan.id, loan.book_id)
        return loan

    def list_reader_loans(self, reader_id: int) -> list[Loan]:
        self.get_reader(reader_id)
        return self.repository.list_reader_loans(reader_id)
