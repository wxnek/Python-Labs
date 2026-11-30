from app.services import AuthorService, BookService, ReaderService


def create_author(name="Тестовый автор"):
    return AuthorService().create_author({"name": name, "country": "Россия", "birth_year": 1980})


def create_book(*, title="Тестовая книга", isbn="9780306406157", genre="Роман", total_copies=2, author_ids=None, year=2020):
    return BookService().create_book(
        {
            "title": title,
            "isbn": isbn,
            "genre": genre,
            "publisher": "Тестовое издательство",
            "publication_year": year,
            "total_copies": total_copies,
            "author_ids": author_ids or [],
        }
    )


def create_reader(name="Тестовый читатель", email="reader@example.com"):
    return ReaderService().create_reader({"full_name": name, "email": email, "phone": "+7 900 000-00-00"})
