from datetime import date, timedelta

import pytest

from app.services import (
    AuthorService,
    BookService,
    LoanService,
    ReaderService,
    ServiceError,
)
from tests.helpers import create_author, create_book, create_reader


def test_home_page_renders_dashboard(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Библиотека в цифрах".encode() in response.data


def test_book_catalog_html_and_detail(client):
    book = create_book(title="1984")
    listing = client.get("/books")
    detail = client.get(f"/books/{book.id}")
    assert listing.status_code == 200
    assert "1984".encode() in listing.data
    assert detail.status_code == 200
    assert "Карточка издания".encode() in detail.data


def test_book_create_get_update_delete_api(client):
    response = client.post(
        "/api/books",
        json={
            "title": "Новая книга",
            "isbn": "9783161484100",
            "genre": "Научная литература",
            "publication_year": 2024,
            "total_copies": 3,
        },
    )
    assert response.status_code == 201
    book_id = response.json["item"]["id"]

    fetched = client.get(f"/api/books/{book_id}")
    assert fetched.status_code == 200
    assert fetched.json["item"]["available_copies"] == 3

    updated = client.patch(f"/api/books/{book_id}", json={"title": "Обновлённая книга"})
    assert updated.status_code == 200
    assert updated.json["item"]["title"] == "Обновлённая книга"

    deleted = client.delete(f"/api/books/{book_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/books/{book_id}").status_code == 404


def test_search_filters_and_sorting_use_multiple_conditions(client):
    author = create_author("Автор фантастики")
    create_book(title="Альфа", isbn="9780306406157", genre="Фантастика", total_copies=2, author_ids=[author.id], year=2001)
    create_book(title="Бета", isbn="9780306406158", genre="Фантастика", total_copies=0, author_ids=[author.id], year=2020)
    create_book(title="Гамма", isbn="9780306406159", genre="Роман", total_copies=4, year=2015)

    filtered = client.get(f"/api/books?genre=Фантастика&author_id={author.id}&available_only=true")
    assert filtered.status_code == 200
    assert [item["title"] for item in filtered.json["items"]] == ["Альфа"]

    search = client.get("/api/books?search=Альфа")
    assert search.status_code == 200
    assert len(search.json["items"]) == 1

    descending = client.get("/api/books?sort=title_desc")
    titles = [item["title"] for item in descending.json["items"]]
    assert titles[0] == "Гамма"


def test_issue_and_return_book_update_stock_atomically(client):
    book = create_book(total_copies=1)
    reader = create_reader()

    issue = client.post("/api/loans", json={"book_id": book.id, "reader_id": reader.id, "due_date": (date.today() + timedelta(days=14)).isoformat()})
    assert issue.status_code == 201
    loan_id = issue.json["item"]["id"]
    book_json = client.get(f"/api/books/{book.id}").json["item"]
    assert book_json["available_copies"] == 0

    return_response = client.post(f"/api/loans/{loan_id}/return")
    assert return_response.status_code == 200
    assert return_response.json["item"]["status"] == "returned"
    assert client.get(f"/api/books/{book.id}").json["item"]["available_copies"] == 1

    duplicate_return = client.post(f"/api/loans/{loan_id}/return")
    assert duplicate_return.status_code == 409


def test_cannot_issue_book_when_no_copies_are_available():
    book = create_book(total_copies=0)
    reader = create_reader()
    with pytest.raises(ServiceError) as error:
        LoanService().issue_book(book.id, reader.id)
    assert error.value.status_code == 409


def test_same_reader_cannot_have_duplicate_active_loan_for_same_book():
    book = create_book(total_copies=2)
    reader = create_reader()
    service = LoanService()
    service.issue_book(book.id, reader.id)
    with pytest.raises(ServiceError) as error:
        service.issue_book(book.id, reader.id)
    assert error.value.status_code == 409


def test_duplicate_isbn_and_email_are_rejected():
    create_book(isbn="9780306406157")
    with pytest.raises(ServiceError) as isbn_error:
        create_book(title="Другая книга", isbn="9780306406157")
    assert isbn_error.value.status_code == 409

    create_reader(email="same@example.com")
    with pytest.raises(ServiceError) as email_error:
        create_reader(name="Другой читатель", email="same@example.com")
    assert email_error.value.status_code == 409


def test_author_cannot_be_deleted_while_linked_to_book():
    author = create_author()
    create_book(author_ids=[author.id])
    with pytest.raises(ServiceError) as error:
        AuthorService().delete_author(author.id)
    assert error.value.status_code == 409


def test_reader_cannot_be_deleted_while_loan_history_exists():
    book = create_book()
    reader = create_reader()
    LoanService().issue_book(book.id, reader.id)
    with pytest.raises(ServiceError) as error:
        ReaderService().delete_reader(reader.id)
    assert error.value.status_code == 409


def test_api_errors_return_json_and_correct_status(client):
    missing = client.get("/api/books/999")
    assert missing.status_code == 404
    assert missing.is_json
    assert missing.json["error"]["status"] == 404

    invalid = client.post("/api/books", json={"title": "", "isbn": "x", "genre": ""})
    assert invalid.status_code == 400
    assert invalid.is_json


def test_author_and_reader_api_crud(client):
    author_response = client.post("/api/authors", json={"name": "Новый автор", "country": "Россия"})
    assert author_response.status_code == 201
    author_id = author_response.json["item"]["id"]
    assert client.patch(f"/api/authors/{author_id}", json={"name": "Автор обновлён"}).status_code == 200
    assert client.delete(f"/api/authors/{author_id}").status_code == 204

    reader_response = client.post("/api/readers", json={"full_name": "Новый читатель", "email": "new@example.com"})
    assert reader_response.status_code == 201
    reader_id = reader_response.json["item"]["id"]
    assert client.patch(f"/api/readers/{reader_id}", json={"phone": "+7 999 123-45-67"}).status_code == 200
    assert client.delete(f"/api/readers/{reader_id}").status_code == 204


def test_api_can_filter_loans_by_status_and_reader(client):
    book = create_book()
    reader = create_reader()
    loan = LoanService().issue_book(book.id, reader.id)
    active = client.get(f"/api/loans?active_only=true&reader_id={reader.id}")
    assert active.status_code == 200
    assert len(active.json["items"]) == 1
    assert active.json["items"][0]["id"] == loan.id


def test_html_form_creates_reader(client):
    response = client.post(
        "/readers/new",
        data={"full_name": "Анна Тестова", "email": "anna.test@example.com", "phone": ""},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Анна Тестова".encode() in response.data


def test_api_health_and_documentation(client):
    assert client.get("/api/health").json == {"status": "ok"}
    docs = client.get("/api")
    assert docs.status_code == 200
    assert "books" in docs.json["resources"]


def test_failed_book_update_rolls_back_all_field_changes(client):
    first = create_book(title="Первая", isbn="9780306406157")
    second = create_book(title="Вторая", isbn="9780306406158")

    response = client.patch(
        f"/api/books/{second.id}",
        json={"title": "Изменение не должно сохраниться", "isbn": first.isbn},
    )
    assert response.status_code == 409
    saved = client.get(f"/api/books/{second.id}").json["item"]
    assert saved["title"] == "Вторая"
    assert saved["isbn"] == "9780306406158"


def test_failed_issue_does_not_change_available_stock():
    book = create_book(total_copies=0)
    reader = create_reader()
    with pytest.raises(ServiceError):
        LoanService().issue_book(book.id, reader.id)
    refreshed = BookService().get_book(book.id)
    assert refreshed.available_copies == 0
    assert refreshed.total_copies == 0
