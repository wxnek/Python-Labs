from datetime import date, timedelta

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app import repository


# В этом файле находится логика работы библиотеки и проверка данных.


def create_reader(full_name: str, email: str) -> int:
    full_name = full_name.strip()
    email = email.strip()

    if not full_name:
        raise ValueError("ФИО не должно быть пустым.")
    if "@" not in email:
        raise ValueError("Введите корректный адрес электронной почты.")

    try:
        with SessionLocal.begin() as session:
            if repository.get_reader_by_email(session, email):
                raise ValueError("Читатель с таким email уже существует.")

            reader = repository.add_reader(session, full_name, email)
            reader_id = reader.id

        return reader_id
    except IntegrityError as error:
        raise ValueError("Не удалось добавить читателя: такой email уже используется.") from error


def create_book(title: str, author: str, year: int, copies: int) -> int:
    title = title.strip()
    author = author.strip()

    if not title or not author:
        raise ValueError("Название и автор не должны быть пустыми.")
    if year < 1 or year > date.today().year:
        raise ValueError("Некорректный год издания.")
    if copies < 1:
        raise ValueError("Количество экземпляров должно быть больше нуля.")

    with SessionLocal.begin() as session:
        book = repository.add_book(session, title, author, year, copies)
        book_id = book.id

    return book_id


def get_book_by_id(book_id: int):
    with SessionLocal() as session:
        book = repository.get_book(session, book_id)
        if book is None:
            raise ValueError("Книга с таким ID не найдена.")
        return book


def get_all_books():
    with SessionLocal() as session:
        return repository.list_books(session)


def get_all_readers():
    with SessionLocal() as session:
        return repository.list_readers(session)


def find_books(text: str):
    text = text.strip()
    if not text:
        raise ValueError("Введите название книги или автора для поиска.")

    with SessionLocal() as session:
        return repository.search_books(session, text)


def filter_books(author: str):
    author = author.strip()
    if not author:
        raise ValueError("Введите автора для фильтрации.")

    with SessionLocal() as session:
        return repository.filter_books_by_author(session, author)


def get_sorted_books(sort_by: str):
    with SessionLocal() as session:
        return repository.sort_books(session, sort_by)


def update_book(book_id: int, title: str, author: str, year: int):
    title = title.strip()
    author = author.strip()

    if not title or not author:
        raise ValueError("Название и автор не должны быть пустыми.")
    if year < 1 or year > date.today().year:
        raise ValueError("Некорректный год издания.")

    with SessionLocal.begin() as session:
        book = repository.get_book(session, book_id)
        if book is None:
            raise ValueError("Книга с таким ID не найдена.")

        book.title = title
        book.author = author
        book.year = year


def delete_book(book_id: int):
    with SessionLocal.begin() as session:
        book = repository.get_book(session, book_id)
        if book is None:
            raise ValueError("Книга с таким ID не найдена.")
        if book.loans:
            raise ValueError("Нельзя удалить книгу: для неё уже есть записи о выдаче.")

        session.delete(book)


def issue_book(reader_id: int, book_id: int, days: int = 14) -> int:
    """Выдаёт книгу и создаёт запись Loan в одной транзакции."""
    try:
        with SessionLocal.begin() as session:
            reader = repository.get_reader(session, reader_id)
            if reader is None:
                raise ValueError("Читатель с таким ID не найден.")

            book = repository.get_book(session, book_id)
            if book is None:
                raise ValueError("Книга с таким ID не найдена.")
            if book.available_copies <= 0:
                raise ValueError("Нет доступных экземпляров этой книги.")

            # Первое изменение транзакции: уменьшаем количество доступных книг.
            book.available_copies -= 1

            # Второе изменение: создаём запись о выдаче.
            loan = repository.add_loan(
                session,
                reader_id,
                book_id,
                date.today() + timedelta(days=days)
            )
            loan_id = loan.id

        # При успешном выходе из with() транзакция автоматически фиксируется.
        return loan_id
    except IntegrityError as error:
        # При ошибке SQLAlchemy отменяет все изменения этой транзакции.
        raise ValueError("Не удалось оформить выдачу. Проверьте ID читателя и книги.") from error


def return_book(loan_id: int):
    with SessionLocal.begin() as session:
        loan = repository.get_loan(session, loan_id)
        if loan is None:
            raise ValueError("Запись о выдаче не найдена.")
        if loan.returned_at is not None:
            raise ValueError("Эта книга уже была возвращена.")

        loan.returned_at = date.today()
        loan.book.available_copies += 1


def get_reader_loans(reader_id: int):
    with SessionLocal() as session:
        reader = repository.get_reader(session, reader_id)
        if reader is None:
            raise ValueError("Читатель с таким ID не найден.")

        return reader, repository.get_loans_by_reader(session, reader_id)


def get_overdue_loans():
    with SessionLocal() as session:
        return repository.get_overdue_loans(session)
