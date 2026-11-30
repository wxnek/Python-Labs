"""Database initialization helpers and CLI commands."""

import click
from flask import current_app

from app.extensions import db


def register_database_commands(app):
    @app.cli.command("init-db")
    def init_db_command():
        """Create all tables described by ORM models."""
        # Importing models registers their metadata before create_all().
        from app.models import Author, Book, Loan, Reader  # noqa: F401

        db.create_all()
        click.echo("База данных библиотеки успешно инициализирована.")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Insert a small set of fictional demonstration data, once."""
        from app.models import Author, Book, Reader

        if db.session.scalar(db.select(Book.id).limit(1)) is not None:
            click.echo("Демонстрационные данные уже существуют — пропуск.")
            return

        authors = [
            Author(name="Александр Пушкин", country="Россия", birth_year=1799),
            Author(name="Фёдор Достоевский", country="Россия", birth_year=1821),
            Author(name="Джордж Оруэлл", country="Великобритания", birth_year=1903),
            Author(name="Михаил Булгаков", country="Россия", birth_year=1891),
            Author(name="Джейн Остин", country="Великобритания", birth_year=1775),
        ]
        readers = [
            Reader(full_name="Анна Смирнова", email="anna@example.com", phone="+7 900 000-00-01"),
            Reader(full_name="Иван Петров", email="ivan@example.com", phone="+7 900 000-00-02"),
            Reader(full_name="Мария Иванова", email="maria@example.com"),
            Reader(full_name="Алексей Соколов", email="alex@example.com"),
        ]
        books = [
            Book(title="Евгений Онегин", isbn="9785389076606", publisher="Азбука", genre="Роман", publication_year=1833, total_copies=4, available_copies=4, authors=[authors[0]]),
            Book(title="Преступление и наказание", isbn="9785170907464", publisher="АСТ", genre="Роман", publication_year=1866, total_copies=3, available_copies=3, authors=[authors[1]]),
            Book(title="1984", isbn="9780451524935", publisher="Signet Classics", genre="Антиутопия", publication_year=1949, total_copies=5, available_copies=5, authors=[authors[2]]),
            Book(title="Мастер и Маргарита", isbn="9785171183004", publisher="АСТ", genre="Фантастика", publication_year=1967, total_copies=2, available_copies=2, authors=[authors[3]]),
            Book(title="Гордость и предубеждение", isbn="9780141439518", publisher="Penguin Classics", genre="Роман", publication_year=1813, total_copies=3, available_copies=3, authors=[authors[4]]),
            Book(title="Повести Белкина", isbn="9785171345625", publisher="АСТ", genre="Классика", publication_year=1831, total_copies=2, available_copies=2, authors=[authors[0]]),
        ]
        db.session.add_all(authors + readers + books)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
        click.echo("Добавлены демонстрационные книги, авторы и читатели.")
