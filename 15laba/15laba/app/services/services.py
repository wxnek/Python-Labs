"""Business logic and validation for the library application."""

import re
from datetime import date, timedelta

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import Author, Book, Loan, Reader
from app.repositories import AuthorRepository, BookRepository, LoanRepository, ReaderRepository


class ServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _commit():
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ServiceError("Нарушено ограничение базы данных: проверьте уникальность и связанные записи.", 409) from exc
    except SQLAlchemyError as exc:
        db.session.rollback()
        raise ServiceError("Не удалось сохранить изменения в базе данных.", 500) from exc


def _parse_optional_int(value, label, minimum=None, maximum=None):
    if value is None or str(value).strip() == "":
        return None
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ServiceError(f"Поле «{label}» должно быть целым числом.") from exc
    if minimum is not None and result < minimum:
        raise ServiceError(f"Поле «{label}» должно быть не меньше {minimum}.")
    if maximum is not None and result > maximum:
        raise ServiceError(f"Поле «{label}» должно быть не больше {maximum}.")
    return result


def _required_text(value, label, max_length):
    result = str(value or "").strip()
    if not result:
        raise ServiceError(f"Поле «{label}» обязательно для заполнения.")
    if len(result) > max_length:
        raise ServiceError(f"Поле «{label}» не должно превышать {max_length} символов.")
    return result


class BookService:
    def __init__(self):
        self.books = BookRepository()
        self.authors = AuthorRepository()

    def list_books(self, **filters):
        return self.books.list(**filters)

    def get_book(self, book_id):
        book = self.books.get(book_id)
        if book is None:
            raise ServiceError("Книга не найдена.", 404)
        return book

    def create_book(self, data):
        title = _required_text(data.get("title"), "Название", 240)
        isbn = _required_text(data.get("isbn"), "ISBN", 17).replace("-", "").replace(" ", "").upper()
        if not re.fullmatch(r"(?:\d{9}[\dX]|\d{13})", isbn):
            raise ServiceError("ISBN должен содержать 10 или 13 символов (без учёта дефисов).")
        if self.books.find_by_isbn(isbn):
            raise ServiceError("Книга с таким ISBN уже существует.", 409)
        genre = _required_text(data.get("genre"), "Жанр", 100)
        publisher = str(data.get("publisher") or "").strip() or None
        if publisher and len(publisher) > 160:
            raise ServiceError("Название издательства слишком длинное.")
        year = _parse_optional_int(data.get("publication_year"), "Год издания", 1000, 2100)
        total = _parse_optional_int(data.get("total_copies", 1), "Количество экземпляров", 0, 100000)
        if total is None:
            total = 1
        author_ids = self._author_ids(data.get("author_ids", []))
        book = Book(
            title=title,
            isbn=isbn,
            publisher=publisher,
            genre=genre,
            publication_year=year,
            total_copies=total,
            available_copies=total,
            authors=author_ids,
        )
        db.session.add(book)
        _commit()
        return book

    def update_book(self, book_id, data):
        try:
            book = self.get_book(book_id)
            if "title" in data:
                book.title = _required_text(data.get("title"), "Название", 240)
            if "isbn" in data:
                isbn = _required_text(data.get("isbn"), "ISBN", 17).replace("-", "").replace(" ", "").upper()
                if not re.fullmatch(r"(?:\d{9}[\dX]|\d{13})", isbn):
                    raise ServiceError("ISBN должен содержать 10 или 13 символов (без учёта дефисов).")
                existing = self.books.find_by_isbn(isbn)
                if existing and existing.id != book.id:
                    raise ServiceError("Книга с таким ISBN уже существует.", 409)
                book.isbn = isbn
            if "genre" in data:
                book.genre = _required_text(data.get("genre"), "Жанр", 100)
            if "publisher" in data:
                publisher = str(data.get("publisher") or "").strip() or None
                if publisher and len(publisher) > 160:
                    raise ServiceError("Название издательства слишком длинное.")
                book.publisher = publisher
            if "publication_year" in data:
                book.publication_year = _parse_optional_int(data.get("publication_year"), "Год издания", 1000, 2100)
            if "total_copies" in data:
                new_total = _parse_optional_int(data.get("total_copies"), "Количество экземпляров", 0, 100000)
                if new_total is None:
                    new_total = 0
                active_count = book.total_copies - book.available_copies
                if new_total < active_count:
                    raise ServiceError(f"Нельзя установить меньше {active_count} экземпляров: столько книг сейчас выдано.", 409)
                book.available_copies = new_total - active_count
                book.total_copies = new_total
            if "author_ids" in data:
                book.authors = self._author_ids(data.get("author_ids", []))
            _commit()
            return book
        except ServiceError:
            db.session.rollback()
            raise

    def delete_book(self, book_id):
        book = self.get_book(book_id)
        if book.loans:
            raise ServiceError("Нельзя удалить книгу с историей выдач: это сохранит целостность библиотечного журнала.", 409)
        db.session.delete(book)
        _commit()

    def _author_ids(self, raw_ids):
        if raw_ids is None:
            raw_ids = []
        if not isinstance(raw_ids, (list, tuple, set)):
            raw_ids = [raw_ids]
        parsed = []
        for value in raw_ids:
            author_id = _parse_optional_int(value, "Автор", 1)
            if author_id is not None and author_id not in parsed:
                parsed.append(author_id)
        authors = self.authors.get_many(parsed)
        if len(authors) != len(parsed):
            raise ServiceError("Один или несколько выбранных авторов не найдены.", 404)
        return authors


class AuthorService:
    def __init__(self):
        self.repo = AuthorRepository()

    def list_authors(self):
        return self.repo.list()

    def get_author(self, author_id):
        author = self.repo.get(author_id)
        if author is None:
            raise ServiceError("Автор не найден.", 404)
        return author

    def create_author(self, data):
        author = Author(
            name=_required_text(data.get("name"), "Имя автора", 160),
            country=(str(data.get("country") or "").strip() or None),
            birth_year=_parse_optional_int(data.get("birth_year"), "Год рождения", 1, 2100),
            biography=(str(data.get("biography") or "").strip() or None),
        )
        db.session.add(author)
        _commit()
        return author

    def update_author(self, author_id, data):
        try:
            author = self.get_author(author_id)
            if "name" in data:
                author.name = _required_text(data.get("name"), "Имя автора", 160)
            if "country" in data:
                author.country = str(data.get("country") or "").strip() or None
            if "birth_year" in data:
                author.birth_year = _parse_optional_int(data.get("birth_year"), "Год рождения", 1, 2100)
            if "biography" in data:
                author.biography = str(data.get("biography") or "").strip() or None
            _commit()
            return author
        except ServiceError:
            db.session.rollback()
            raise

    def delete_author(self, author_id):
        author = self.get_author(author_id)
        if author.books:
            raise ServiceError("Сначала отвяжите автора от его книг.", 409)
        db.session.delete(author)
        _commit()


class ReaderService:
    def __init__(self):
        self.repo = ReaderRepository()

    def list_readers(self):
        return self.repo.list()

    def get_reader(self, reader_id):
        reader = self.repo.get(reader_id)
        if reader is None:
            raise ServiceError("Читатель не найден.", 404)
        return reader

    def create_reader(self, data):
        full_name = _required_text(data.get("full_name"), "ФИО читателя", 180)
        email = _required_text(data.get("email"), "Электронная почта", 254).lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise ServiceError("Укажите корректный адрес электронной почты.")
        if self.repo.find_by_email(email):
            raise ServiceError("Читатель с такой электронной почтой уже существует.", 409)
        reader = Reader(full_name=full_name, email=email, phone=str(data.get("phone") or "").strip() or None)
        db.session.add(reader)
        _commit()
        return reader

    def update_reader(self, reader_id, data):
        try:
            reader = self.get_reader(reader_id)
            if "full_name" in data:
                reader.full_name = _required_text(data.get("full_name"), "ФИО читателя", 180)
            if "email" in data:
                email = _required_text(data.get("email"), "Электронная почта", 254).lower()
                if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                    raise ServiceError("Укажите корректный адрес электронной почты.")
                existing = self.repo.find_by_email(email)
                if existing and existing.id != reader.id:
                    raise ServiceError("Читатель с такой электронной почтой уже существует.", 409)
                reader.email = email
            if "phone" in data:
                reader.phone = str(data.get("phone") or "").strip() or None
            _commit()
            return reader
        except ServiceError:
            db.session.rollback()
            raise

    def delete_reader(self, reader_id):
        reader = self.get_reader(reader_id)
        if reader.loans:
            raise ServiceError("Нельзя удалить читателя с историей выдач.", 409)
        db.session.delete(reader)
        _commit()


class LoanService:
    def __init__(self):
        self.loans = LoanRepository()
        self.books = BookRepository()
        self.readers = ReaderRepository()

    def list_loans(self, **filters):
        return self.loans.list(**filters)

    def get_loan(self, loan_id):
        loan = self.loans.get(loan_id)
        if loan is None:
            raise ServiceError("Запись о выдаче не найдена.", 404)
        return loan

    def issue_book(self, book_id, reader_id, due_date=None):
        try:
            book_id = _parse_optional_int(book_id, "Книга", 1)
            reader_id = _parse_optional_int(reader_id, "Читатель", 1)
            book = self.books.get_for_update(book_id)
            reader = self.readers.get(reader_id)
            if book is None:
                raise ServiceError("Книга не найдена.", 404)
            if reader is None:
                raise ServiceError("Читатель не найден.", 404)
            if book.available_copies <= 0:
                raise ServiceError("Свободных экземпляров этой книги нет.", 409)
            if any(loan.reader_id == reader.id and loan.book_id == book.id and loan.returned_at is None for loan in book.loans):
                raise ServiceError("Этот читатель уже получил данный экземпляр книги.", 409)
            parsed_due = self._parse_date(due_date) if due_date else date.today() + timedelta(days=14)
            if parsed_due < date.today():
                raise ServiceError("Срок возврата не может быть в прошлом.")
            loan = Loan(book=book, reader=reader, issued_at=date.today(), due_date=parsed_due)
            book.available_copies -= 1
            db.session.add(loan)
            _commit()
            return loan
        except ServiceError:
            db.session.rollback()
            raise

    def return_book(self, loan_id):
        try:
            loan = self.loans.get_for_update(loan_id)
            if loan is None:
                raise ServiceError("Запись о выдаче не найдена.", 404)
            if loan.returned_at is not None:
                raise ServiceError("Эта книга уже отмечена как возвращённая.", 409)
            # Lock the book row as well: concurrent returns must not overwrite stock changes.
            book = self.books.get_for_update(loan.book_id)
            if book is None:
                raise ServiceError("Книга из записи о выдаче не найдена.", 404)
            loan.returned_at = date.today()
            book.available_copies += 1
            if book.available_copies > book.total_copies:
                raise ServiceError("Нарушен учёт экземпляров книги. Операция отменена.", 409)
            _commit()
            return loan
        except ServiceError:
            db.session.rollback()
            raise

    def delete_loan(self, loan_id):
        loan = self.loans.get(loan_id)
        if loan is None:
            raise ServiceError("Запись о выдаче не найдена.", 404)
        if loan.returned_at is None:
            raise ServiceError("Нельзя удалить активную выдачу. Сначала верните книгу.", 409)
        db.session.delete(loan)
        _commit()

    @staticmethod
    def _parse_date(value):
        if isinstance(value, date):
            return value
        try:
            return date.fromisoformat(str(value))
        except (TypeError, ValueError) as exc:
            raise ServiceError("Дата должна быть указана в формате ГГГГ-ММ-ДД.") from exc


class LibraryDashboardService:
    def get_summary(self):
        books = BookRepository()
        authors = AuthorRepository()
        readers = ReaderRepository()
        loans = LoanRepository()
        return {
            "books_count": books.count(),
            "authors_count": authors.count(),
            "readers_count": readers.count(),
            "active_loans_count": loans.count_active(),
            "recent_loans": loans.recent(6),
        }
