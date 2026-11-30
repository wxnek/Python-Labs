"""JSON serialization helpers for the REST API."""


def author_to_dict(author):
    return {
        "id": author.id,
        "name": author.name,
        "country": author.country,
        "birth_year": author.birth_year,
        "biography": author.biography,
    }


def book_to_dict(book):
    return {
        "id": book.id,
        "title": book.title,
        "isbn": book.isbn,
        "publisher": book.publisher,
        "genre": book.genre,
        "publication_year": book.publication_year,
        "total_copies": book.total_copies,
        "available_copies": book.available_copies,
        "authors": [author_to_dict(author) for author in book.authors],
        "author_ids": [author.id for author in book.authors],
    }


def reader_to_dict(reader):
    return {
        "id": reader.id,
        "full_name": reader.full_name,
        "email": reader.email,
        "phone": reader.phone,
        "registered_at": reader.registered_at.isoformat(),
    }


def loan_to_dict(loan):
    return {
        "id": loan.id,
        "book_id": loan.book_id,
        "book_title": loan.book.title,
        "reader_id": loan.reader_id,
        "reader_name": loan.reader.full_name,
        "issued_at": loan.issued_at.isoformat(),
        "due_date": loan.due_date.isoformat(),
        "returned_at": loan.returned_at.isoformat() if loan.returned_at else None,
        "status": "returned" if loan.returned_at else ("overdue" if loan.is_overdue else "active"),
    }
