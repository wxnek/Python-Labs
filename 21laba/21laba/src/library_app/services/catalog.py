from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from library_app.errors import BusinessRuleError, ConflictError, NotFoundError
from library_app.models import Author, Book, Loan
from library_app.repositories.authors import AuthorRepository
from library_app.repositories.books import BookRepository


class CatalogService:
    @staticmethod
    def create_author(db: Session, *, name: str, biography: str | None = None) -> Author:
        author = Author(name=name.strip(), biography=biography)
        db.add(author)
        try:
            db.commit()
            db.refresh(author)
        except IntegrityError:
            db.rollback()
            raise ConflictError("Автор с таким именем уже существует") from None
        return author

    @staticmethod
    def create_book(db: Session, *, title: str, isbn: str, publication_year: int | None, description: str | None, total_copies: int, author_ids: list[int]) -> Book:
        authors = []
        if author_ids:
            authors = list(db.scalars(select(Author).where(Author.id.in_(set(author_ids)))).all())
            if len(authors) != len(set(author_ids)):
                db.rollback()
                raise NotFoundError("Один или несколько указанных авторов не найдены")
        book = Book(
            title=title.strip(), isbn=isbn.strip(), publication_year=publication_year,
            description=description, total_copies=total_copies, available_copies=total_copies, authors=authors,
        )
        db.add(book)
        try:
            db.commit()
            db.refresh(book)
        except IntegrityError:
            db.rollback()
            raise ConflictError("Книга с таким ISBN уже существует") from None
        return BookRepository.get_by_id(db, book.id) or book

    @staticmethod
    def update_book(db: Session, book_id: int, changes: dict) -> Book:
        book = db.scalar(
            select(Book).options(selectinload(Book.authors)).where(Book.id == book_id).with_for_update()
        )
        if book is None:
            db.rollback()
            raise NotFoundError(f"Книга с id={book_id} не найдена")

        required_fields = {"title", "isbn", "total_copies"}
        if any(field in changes and changes[field] is None for field in required_fields):
            db.rollback()
            raise BusinessRuleError("Поля title, isbn и total_copies не могут быть пустыми")

        if "author_ids" in changes:
            ids = changes.pop("author_ids") or []
            authors = list(db.scalars(select(Author).where(Author.id.in_(set(ids)))).all()) if ids else []
            if len(authors) != len(set(ids)):
                db.rollback()
                raise NotFoundError("Один или несколько указанных авторов не найдены")
            book.authors = authors

        if "total_copies" in changes:
            active_loans = db.scalar(
                select(func.count(Loan.id)).where(Loan.book_id == book_id, Loan.status == "active")
            ) or 0
            new_total = changes["total_copies"]
            if new_total < active_loans:
                db.rollback()
                raise ConflictError("Нельзя установить количество экземпляров меньше числа выданных книг")
            book.total_copies = new_total
            book.available_copies = new_total - active_loans
            changes.pop("total_copies")

        for field, value in changes.items():
            setattr(book, field, value)
        try:
            db.commit()
            db.refresh(book)
        except IntegrityError:
            db.rollback()
            raise ConflictError("Книга с таким ISBN уже существует") from None
        return BookRepository.get_by_id(db, book.id) or book

    @staticmethod
    def delete_book(db: Session, book_id: int) -> None:
        book = db.scalar(select(Book).where(Book.id == book_id).with_for_update())
        if book is None:
            db.rollback()
            raise NotFoundError(f"Книга с id={book_id} не найдена")
        has_history = db.scalar(select(Loan.id).where(Loan.book_id == book_id).limit(1)) is not None
        if has_history:
            db.rollback()
            raise ConflictError("Нельзя удалить книгу, по которой существует история выдач")
        db.delete(book)
        db.commit()

    @staticmethod
    def get_author(db: Session, author_id: int) -> Author:
        author = AuthorRepository.get_by_id(db, author_id)
        if author is None:
            db.rollback()
            raise NotFoundError(f"Автор с id={author_id} не найден")
        return author
