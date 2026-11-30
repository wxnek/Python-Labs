from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.models import Book, Loan, Reader


# Методы этого файла выполняют запросы к базе данных.


def add_reader(session: Session, full_name: str, email: str) -> Reader:
    reader = Reader(full_name=full_name, email=email)
    session.add(reader)
    session.flush()
    return reader


def get_reader(session: Session, reader_id: int) -> Reader | None:
    return session.get(Reader, reader_id)


def get_reader_by_email(session: Session, email: str) -> Reader | None:
    statement = select(Reader).where(Reader.email == email)
    return session.scalars(statement).first()


def list_readers(session: Session) -> list[Reader]:
    statement = select(Reader).order_by(Reader.full_name)
    return list(session.scalars(statement).all())


def add_book(
    session: Session,
    title: str,
    author: str,
    year: int,
    copies: int
) -> Book:
    book = Book(
        title=title,
        author=author,
        year=year,
        total_copies=copies,
        available_copies=copies
    )
    session.add(book)
    session.flush()
    return book


def get_book(session: Session, book_id: int) -> Book | None:
    return session.get(Book, book_id)


def list_books(session: Session) -> list[Book]:
    statement = select(Book).order_by(Book.id)
    return list(session.scalars(statement).all())


def search_books(session: Session, text: str) -> list[Book]:
    # Ищем совпадение как в названии, так и в имени автора.
    pattern = f"%{text}%"
    statement = select(Book).where(
        or_(Book.title.ilike(pattern), Book.author.ilike(pattern))
    )
    return list(session.scalars(statement).all())


def filter_books_by_author(session: Session, author: str) -> list[Book]:
    # Здесь два условия: автор подходит и есть доступный экземпляр.
    statement = select(Book).where(
        Book.author.ilike(f"%{author}%"),
        Book.available_copies > 0
    )
    return list(session.scalars(statement).all())


def sort_books(session: Session, sort_by: str) -> list[Book]:
    if sort_by == "year":
        statement = select(Book).order_by(Book.year.desc())
    else:
        statement = select(Book).order_by(Book.title.asc())

    return list(session.scalars(statement).all())


def add_loan(
    session: Session,
    reader_id: int,
    book_id: int,
    due_date: date
) -> Loan:
    loan = Loan(reader_id=reader_id, book_id=book_id, due_date=due_date)
    session.add(loan)
    session.flush()
    return loan


def get_loan(session: Session, loan_id: int) -> Loan | None:
    statement = (
        select(Loan)
        .options(joinedload(Loan.book))
        .where(Loan.id == loan_id)
    )
    return session.scalars(statement).first()


def get_loans_by_reader(session: Session, reader_id: int) -> list[Loan]:
    statement = (
        select(Loan)
        .options(joinedload(Loan.book))
        .where(Loan.reader_id == reader_id)
        .order_by(Loan.loan_date.desc())
    )
    return list(session.scalars(statement).all())


def get_overdue_loans(session: Session) -> list[Loan]:
    statement = (
        select(Loan)
        .options(joinedload(Loan.book), joinedload(Loan.reader))
        .where(Loan.due_date < date.today(), Loan.returned_at.is_(None))
        .order_by(Loan.due_date)
    )
    return list(session.scalars(statement).all())
