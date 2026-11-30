"""Заполнение локальной БД демонстрационными книгами: python -m app.seed."""

from app.database import SessionLocal, create_schema
from app.models.book import Book

SAMPLE_BOOKS = [
    {"title": "Мастер и Маргарита", "author": "Михаил Булгаков", "genre": "Роман", "publication_year": 1967, "isbn": "978-5-17-149311-6", "publisher": "АСТ", "copies_count": 4, "rating": 4.9},
    {"title": "Преступление и наказание", "author": "Фёдор Достоевский", "genre": "Роман", "publication_year": 1866, "isbn": "978-5-17-090510-0", "publisher": "АСТ", "copies_count": 3, "rating": 4.8},
    {"title": "1984", "author": "Джордж Оруэлл", "genre": "Антиутопия", "publication_year": 1949, "isbn": "978-0-452-28423-4", "publisher": "Signet Classic", "copies_count": 5, "rating": 4.7},
    {"title": "Властелин колец", "author": "Джон Рональд Руэл Толкин", "genre": "Фэнтези", "publication_year": 1954, "isbn": "978-0-261-10235-4", "publisher": "HarperCollins", "copies_count": 2, "rating": 4.9},
    {"title": "Трудно быть богом", "author": "Аркадий и Борис Стругацкие", "genre": "Научная фантастика", "publication_year": 1964, "isbn": "978-5-17-090700-5", "publisher": "АСТ", "copies_count": 2, "rating": 4.6},
    {"title": "Шерлок Холмс: Собака Баскервилей", "author": "Артур Конан Дойл", "genre": "Детектив", "publication_year": 1902, "isbn": "978-5-17-112345-0", "publisher": "АСТ", "copies_count": 1, "rating": 4.5},
    {"title": "Гарри Поттер и философский камень", "author": "Джоан Роулинг", "genre": "Фэнтези", "publication_year": 1997, "isbn": "978-0-7475-3269-9", "publisher": "Bloomsbury", "copies_count": 6, "rating": 4.8},
    {"title": "Краткая история времени", "author": "Стивен Хокинг", "genre": "Научно-популярная литература", "publication_year": 1988, "isbn": "978-0-553-10953-5", "publisher": "Bantam Books", "copies_count": 2, "rating": 4.4},
]


def main() -> None:
    create_schema()
    with SessionLocal() as session:
        added = 0
        for data in SAMPLE_BOOKS:
            exists = session.query(Book).filter_by(isbn=data["isbn"]).first()
            if exists is None:
                session.add(Book(**data))
                added += 1
        session.commit()
    print(f"Демонстрационные данные готовы. Добавлено новых книг: {added}.")


if __name__ == "__main__":
    main()
