from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import aiosqlite

from app.database import Database
from app.models import Book, Loan


BOOK_SELECT = """
SELECT
    b.id,
    b.title,
    b.author_id,
    a.name AS author,
    b.genre,
    b.year,
    b.copies_total,
    b.copies_total - (
        SELECT COUNT(*) FROM loans AS active_loans
        WHERE active_loans.book_id = b.id AND active_loans.returned_at IS NULL
    ) AS copies_available
FROM books AS b
JOIN authors AS a ON a.id = b.author_id
"""

LOAN_SELECT = """
SELECT
    l.id,
    l.book_id,
    b.title AS book_title,
    a.name AS author,
    l.reader_id,
    r.full_name AS reader_name,
    l.issued_at,
    l.due_at,
    l.returned_at
FROM loans AS l
JOIN books AS b ON b.id = l.book_id
JOIN authors AS a ON a.id = b.author_id
JOIN readers AS r ON r.id = l.reader_id
"""


class LibraryRepository:
    """Слой доступа к данным SQLite. Бизнес-правила находятся в service."""

    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _book(row: aiosqlite.Row | None) -> Book | None:
        return Book(**dict(row)) if row is not None else None

    @staticmethod
    def _loan(row: aiosqlite.Row) -> Loan:
        return Loan(**dict(row))

    async def seed_demo_data(self) -> None:
        """Добавляет стартовый каталог из 20 книг и одну демонстрационную просрочку."""
        seed_books = [
            ("Мастер и Маргарита", "Михаил Булгаков", "Роман", 1967, 3),
            ("Преступление и наказание", "Фёдор Достоевский", "Роман", 1866, 2),
            ("Война и мир", "Лев Толстой", "Роман", 1869, 2),
            ("Анна Каренина", "Лев Толстой", "Роман", 1878, 2),
            ("Отцы и дети", "Иван Тургенев", "Роман", 1862, 2),
            ("Евгений Онегин", "Александр Пушкин", "Поэзия", 1833, 2),
            ("Капитанская дочка", "Александр Пушкин", "Повесть", 1836, 2),
            ("Герой нашего времени", "Михаил Лермонтов", "Роман", 1840, 1),
            ("Мёртвые души", "Николай Гоголь", "Сатира", 1842, 1),
            ("Ревизор", "Николай Гоголь", "Комедия", 1836, 1),
            ("Двенадцать стульев", "Илья Ильф и Евгений Петров", "Сатира", 1928, 1),
            ("Собачье сердце", "Михаил Булгаков", "Фантастика", 1925, 1),
            ("1984", "Джордж Оруэлл", "Антиутопия", 1949, 2),
            ("Скотный двор", "Джордж Оруэлл", "Сатира", 1945, 1),
            ("Маленький принц", "Антуан де Сент-Экзюпери", "Сказка", 1943, 2),
            ("Три товарища", "Эрих Мария Ремарк", "Роман", 1936, 1),
            ("Властелин колец", "Джон Рональд Руэл Толкин", "Фэнтези", 1954, 1),
            ("Убийство в Восточном экспрессе", "Агата Кристи", "Детектив", 1934, 1),
            ("Собака Баскервилей", "Артур Конан Дойл", "Детектив", 1902, 1),
            ("Цветы для Элджернона", "Дэниел Киз", "Научная фантастика", 1966, 1),
        ]

        async with self.database.connection() as connection:
            cursor = await connection.execute("SELECT COUNT(*) AS amount FROM books")
            row = await cursor.fetchone()
            if row["amount"] > 0:
                return

            await connection.execute("BEGIN IMMEDIATE")
            try:
                for title, author_name, genre, year, copies in seed_books:
                    await connection.execute(
                        "INSERT OR IGNORE INTO authors(name) VALUES (?)", (author_name,)
                    )
                    cursor = await connection.execute(
                        "SELECT id FROM authors WHERE name = ?", (author_name,)
                    )
                    author = await cursor.fetchone()
                    await connection.execute(
                        """INSERT INTO books(title, author_id, genre, year, copies_total)
                           VALUES (?, ?, ?, ?, ?)""",
                        (title, author["id"], genre, year, copies),
                    )

                # Демонстрационный читатель не связан с реальным Telegram-аккаунтом.
                await connection.execute(
                    """INSERT OR IGNORE INTO readers(telegram_id, full_name, username)
                       VALUES (?, ?, ?)""",
                    (-900001, "Демонстрационный читатель", "demo_reader"),
                )
                cursor = await connection.execute(
                    "SELECT id FROM readers WHERE telegram_id = ?", (-900001,)
                )
                demo_reader = await cursor.fetchone()
                cursor = await connection.execute(
                    "SELECT id FROM books WHERE title = ?", ("1984",)
                )
                demo_book = await cursor.fetchone()
                overdue_due = (date.today() - timedelta(days=20)).isoformat()
                overdue_issued = (date.today() - timedelta(days=35)).isoformat()
                await connection.execute(
                    """INSERT INTO loans(book_id, reader_id, issued_at, due_at)
                       VALUES (?, ?, ?, ?)""",
                    (demo_book["id"], demo_reader["id"], overdue_issued, overdue_due),
                )
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise

    async def get_or_create_author(self, name: str) -> int:
        async with self.database.connection() as connection:
            await connection.execute(
                "INSERT OR IGNORE INTO authors(name) VALUES (?)", (name.strip(),)
            )
            cursor = await connection.execute(
                "SELECT id FROM authors WHERE name = ?", (name.strip(),)
            )
            row = await cursor.fetchone()
            await connection.commit()
            return int(row["id"])

    async def create_book(
        self, title: str, author: str, genre: str, year: int, copies_total: int
    ) -> Book:
        async with self.database.connection() as connection:
            await connection.execute("BEGIN IMMEDIATE")
            try:
                await connection.execute(
                    "INSERT OR IGNORE INTO authors(name) VALUES (?)", (author.strip(),)
                )
                cursor = await connection.execute(
                    "SELECT id FROM authors WHERE name = ?", (author.strip(),)
                )
                author_row = await cursor.fetchone()
                cursor = await connection.execute(
                    """INSERT INTO books(title, author_id, genre, year, copies_total)
                       VALUES (?, ?, ?, ?, ?)""",
                    (title.strip(), author_row["id"], genre.strip(), year, copies_total),
                )
                book_id = cursor.lastrowid
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        book = await self.get_book(int(book_id))
        assert book is not None
        return book

    async def get_book(self, book_id: int) -> Book | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                BOOK_SELECT + " WHERE b.id = ?", (book_id,)
            )
            return self._book(await cursor.fetchone())

    async def list_books(self, limit: int = 8, offset: int = 0) -> list[Book]:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                BOOK_SELECT + " ORDER BY b.title COLLATE NOCASE LIMIT ? OFFSET ?",
                (limit, offset),
            )
            rows = await cursor.fetchall()
            return [self._book(row) for row in rows if row is not None]

    async def count_books(self) -> int:
        async with self.database.connection() as connection:
            cursor = await connection.execute("SELECT COUNT(*) AS amount FROM books")
            row = await cursor.fetchone()
            return int(row["amount"])

    async def search_books(self, query: str, limit: int = 20) -> list[Book]:
        pattern = f"%{query.strip()}%"
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                BOOK_SELECT
                + " WHERE b.title LIKE ? COLLATE NOCASE"
                + " OR a.name LIKE ? COLLATE NOCASE"
                + " OR b.genre LIKE ? COLLATE NOCASE"
                + " ORDER BY b.title COLLATE NOCASE LIMIT ?",
                (pattern, pattern, pattern, limit),
            )
            rows = await cursor.fetchall()
            return [self._book(row) for row in rows if row is not None]

    async def update_book(
        self,
        book_id: int,
        *,
        title: str | None = None,
        genre: str | None = None,
        year: int | None = None,
        copies_total: int | None = None,
    ) -> Book | None:
        changes: dict[str, Any] = {}
        if title is not None:
            changes["title"] = title.strip()
        if genre is not None:
            changes["genre"] = genre.strip()
        if year is not None:
            changes["year"] = year
        if copies_total is not None:
            changes["copies_total"] = copies_total
        if not changes:
            return await self.get_book(book_id)

        assignments = ", ".join(f"{column} = ?" for column in changes)
        values = list(changes.values()) + [book_id]
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                f"UPDATE books SET {assignments} WHERE id = ?", values
            )
            await connection.commit()
            if cursor.rowcount == 0:
                return None
        return await self.get_book(book_id)

    async def delete_book(self, book_id: int) -> bool:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                "DELETE FROM books WHERE id = ?", (book_id,)
            )
            await connection.commit()
            return cursor.rowcount > 0

    async def ensure_reader(
        self, telegram_id: int, full_name: str, username: str | None
    ) -> int:
        async with self.database.connection() as connection:
            await connection.execute(
                """INSERT INTO readers(telegram_id, full_name, username)
                   VALUES (?, ?, ?)
                   ON CONFLICT(telegram_id) DO UPDATE SET
                       full_name = excluded.full_name,
                       username = excluded.username""",
                (telegram_id, full_name, username),
            )
            cursor = await connection.execute(
                "SELECT id FROM readers WHERE telegram_id = ?", (telegram_id,)
            )
            row = await cursor.fetchone()
            await connection.commit()
            return int(row["id"])

    async def create_loan(
        self,
        book_id: int,
        telegram_id: int,
        full_name: str,
        username: str | None,
        days: int,
    ) -> Loan:
        async with self.database.connection() as connection:
            await connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = await connection.execute(
                    "SELECT copies_total FROM books WHERE id = ?", (book_id,)
                )
                book_row = await cursor.fetchone()
                if book_row is None:
                    raise LookupError("Книга не найдена.")

                await connection.execute(
                    """INSERT INTO readers(telegram_id, full_name, username)
                       VALUES (?, ?, ?)
                       ON CONFLICT(telegram_id) DO UPDATE SET
                           full_name = excluded.full_name,
                           username = excluded.username""",
                    (telegram_id, full_name, username),
                )
                cursor = await connection.execute(
                    "SELECT id FROM readers WHERE telegram_id = ?", (telegram_id,)
                )
                reader_row = await cursor.fetchone()
                reader_id = int(reader_row["id"])

                cursor = await connection.execute(
                    """SELECT COUNT(*) AS amount FROM loans
                       WHERE book_id = ? AND returned_at IS NULL""",
                    (book_id,),
                )
                active_row = await cursor.fetchone()
                if int(active_row["amount"]) >= int(book_row["copies_total"]):
                    raise ValueError("Все экземпляры этой книги уже выданы.")

                issued_at = date.today()
                due_at = issued_at + timedelta(days=days)
                cursor = await connection.execute(
                    """INSERT INTO loans(book_id, reader_id, issued_at, due_at)
                       VALUES (?, ?, ?, ?)""",
                    (book_id, reader_id, issued_at.isoformat(), due_at.isoformat()),
                )
                loan_id = int(cursor.lastrowid)
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        loan = await self.get_loan(loan_id)
        assert loan is not None
        return loan

    async def get_loan(self, loan_id: int) -> Loan | None:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                LOAN_SELECT + " WHERE l.id = ?", (loan_id,)
            )
            row = await cursor.fetchone()
            return self._loan(row) if row is not None else None

    async def list_reader_loans(self, telegram_id: int) -> list[Loan]:
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                LOAN_SELECT
                + " WHERE r.telegram_id = ? ORDER BY l.issued_at DESC, l.id DESC",
                (telegram_id,),
            )
            return [self._loan(row) for row in await cursor.fetchall()]

    async def list_overdue_loans(self) -> list[Loan]:
        today = date.today().isoformat()
        async with self.database.connection() as connection:
            cursor = await connection.execute(
                LOAN_SELECT
                + " WHERE l.returned_at IS NULL AND l.due_at < ?"
                + " ORDER BY l.due_at ASC",
                (today,),
            )
            return [self._loan(row) for row in await cursor.fetchall()]

    async def return_loan(self, loan_id: int, telegram_id: int) -> Loan | None:
        async with self.database.connection() as connection:
            await connection.execute("BEGIN IMMEDIATE")
            try:
                cursor = await connection.execute(
                    """SELECT l.id, l.reader_id, l.returned_at, r.telegram_id
                       FROM loans AS l JOIN readers AS r ON r.id = l.reader_id
                       WHERE l.id = ?""",
                    (loan_id,),
                )
                row = await cursor.fetchone()
                if row is None:
                    raise LookupError("Выдача не найдена.")
                if int(row["telegram_id"]) != telegram_id:
                    raise PermissionError("Эта выдача принадлежит другому читателю.")
                if row["returned_at"] is not None:
                    raise ValueError("Эта книга уже возвращена.")
                await connection.execute(
                    "UPDATE loans SET returned_at = ? WHERE id = ?",
                    (date.today().isoformat(), loan_id),
                )
                await connection.commit()
            except Exception:
                await connection.rollback()
                raise
        return await self.get_loan(loan_id)
