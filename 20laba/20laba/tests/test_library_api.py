"""API and service integration tests for the library application."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient


def create_author(client: TestClient, full_name: str = "Jane Austen") -> int:
    response = client.post("/api/v1/authors", json={"full_name": full_name})
    assert response.status_code == 201
    return response.json()["id"]


def create_reader(
    client: TestClient,
    email: str = "reader@example.com",
    *,
    is_active: bool = True,
) -> int:
    response = client.post(
        "/api/v1/readers",
        json={"full_name": "Alex Reader", "email": email, "is_active": is_active},
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_book(
    client: TestClient,
    *,
    isbn: str = "9780306406157",
    title: str = "Pride and Prejudice",
    copies: int = 2,
    author_ids: list[int] | None = None,
) -> int:
    response = client.post(
        "/api/v1/books",
        json={
            "title": title,
            "isbn": isbn,
            "published_year": 1813,
            "total_copies": copies,
            "author_ids": author_ids or [],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def create_loan(client: TestClient, reader_id: int, book_id: int):
    return client.post(
        "/api/v1/loans",
        json={
            "reader_id": reader_id,
            "book_id": book_id,
            "due_at": (datetime.now(UTC) + timedelta(days=14)).isoformat(),
        },
    )


def test_root_and_health_endpoints(client: TestClient) -> None:
    assert client.get("/").json()["service"] == "library-management-api"
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "ok"}


def test_create_and_list_authors(client: TestClient) -> None:
    author_id = create_author(client)
    response = client.get("/api/v1/authors")
    assert response.status_code == 200
    assert response.json()[0]["id"] == author_id


def test_create_reader_normalizes_email(client: TestClient) -> None:
    response = client.post(
        "/api/v1/readers",
        json={"full_name": "Alex Reader", "email": "  READER@EXAMPLE.COM "},
    )
    assert response.status_code == 201
    assert response.json()["email"] == "reader@example.com"


def test_duplicate_reader_email_returns_conflict(client: TestClient) -> None:
    create_reader(client)
    response = client.post(
        "/api/v1/readers",
        json={"full_name": "Another Reader", "email": "reader@example.com"},
    )
    assert response.status_code == 409
    assert response.json()["error"] == "CONFLICT"


def test_invalid_reader_email_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/readers",
        json={"full_name": "Alex Reader", "email": "not-an-email"},
    )
    assert response.status_code == 422


def test_create_book_with_author_relationship(client: TestClient) -> None:
    author_id = create_author(client)
    book_id = create_book(client, author_ids=[author_id])
    response = client.get(f"/api/v1/books/{book_id}")
    assert response.status_code == 200
    assert response.json()["authors"][0]["full_name"] == "Jane Austen"


def test_duplicate_isbn_returns_conflict(client: TestClient) -> None:
    create_book(client)
    response = client.post(
        "/api/v1/books",
        json={"title": "Another title", "isbn": "9780306406157", "total_copies": 1},
    )
    assert response.status_code == 409


def test_missing_author_reference_returns_not_found(client: TestClient) -> None:
    response = client.post(
        "/api/v1/books",
        json={"title": "Unknown Author Book", "isbn": "9780131103627", "author_ids": [999]},
    )
    assert response.status_code == 404


def test_book_search_filter_and_sort(client: TestClient) -> None:
    author_id = create_author(client)
    create_book(client, isbn="9780306406157", title="Pride and Prejudice", author_ids=[author_id])
    create_book(client, isbn="9780131103627", title="The C Programming Language")

    search = client.get("/api/v1/books", params={"q": "pride", "author_id": author_id})
    assert search.status_code == 200
    assert [book["title"] for book in search.json()] == ["Pride and Prejudice"]

    sorted_books = client.get("/api/v1/books", params={"sort_by": "title", "sort_order": "desc"})
    assert [book["title"] for book in sorted_books.json()] == [
        "The C Programming Language",
        "Pride and Prejudice",
    ]


def test_update_book_and_change_copy_count(client: TestClient) -> None:
    book_id = create_book(client, copies=2)
    response = client.patch(f"/api/v1/books/{book_id}", json={"title": "Updated title", "total_copies": 4})
    assert response.status_code == 200
    assert response.json()["title"] == "Updated title"
    assert response.json()["available_copies"] == 4


def test_get_missing_book_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/books/999")
    assert response.status_code == 404


def test_delete_book_without_loan_history(client: TestClient) -> None:
    book_id = create_book(client)
    response = client.delete(f"/api/v1/books/{book_id}")
    assert response.status_code == 204
    assert client.get(f"/api/v1/books/{book_id}").status_code == 404


def test_cannot_delete_book_with_loan_history(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client)
    assert create_loan(client, reader_id, book_id).status_code == 201
    response = client.delete(f"/api/v1/books/{book_id}")
    assert response.status_code == 409


def test_issue_book_decreases_available_copies(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=2)
    response = create_loan(client, reader_id, book_id)
    assert response.status_code == 201
    assert client.get(f"/api/v1/books/{book_id}").json()["available_copies"] == 1


def test_cannot_issue_more_copies_than_available(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=1)
    assert create_loan(client, reader_id, book_id).status_code == 201
    second_reader_id = create_reader(client, "second@example.com")
    response = create_loan(client, second_reader_id, book_id)
    assert response.status_code == 422
    assert "No available copies" in response.json()["message"]


def test_reader_cannot_borrow_same_book_twice_at_once(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=3)
    assert create_loan(client, reader_id, book_id).status_code == 201
    response = create_loan(client, reader_id, book_id)
    assert response.status_code == 409


def test_inactive_reader_cannot_borrow(client: TestClient) -> None:
    reader_id = create_reader(client, is_active=False)
    book_id = create_book(client)
    response = create_loan(client, reader_id, book_id)
    assert response.status_code == 422


def test_return_book_restores_available_copy(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=1)
    loan = create_loan(client, reader_id, book_id).json()
    response = client.post(f"/api/v1/loans/{loan['id']}/return")
    assert response.status_code == 200
    assert response.json()["returned_at"] is not None
    assert client.get(f"/api/v1/books/{book_id}").json()["available_copies"] == 1


def test_cannot_return_same_loan_twice(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client)
    loan = create_loan(client, reader_id, book_id).json()
    assert client.post(f"/api/v1/loans/{loan['id']}/return").status_code == 200
    response = client.post(f"/api/v1/loans/{loan['id']}/return")
    assert response.status_code == 409


def test_reader_can_view_loan_history(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client)
    assert create_loan(client, reader_id, book_id).status_code == 201
    response = client.get(f"/api/v1/readers/{reader_id}/loans")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_due_date_must_be_in_the_future(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client)
    response = client.post(
        "/api/v1/loans",
        json={
            "reader_id": reader_id,
            "book_id": book_id,
            "due_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 422


def test_cannot_reduce_copies_below_number_currently_on_loan(client: TestClient) -> None:
    first_reader_id = create_reader(client)
    second_reader_id = create_reader(client, "second@example.com")
    book_id = create_book(client, copies=2)
    assert create_loan(client, first_reader_id, book_id).status_code == 201
    assert create_loan(client, second_reader_id, book_id).status_code == 201
    response = client.patch(f"/api/v1/books/{book_id}", json={"total_copies": 1})
    assert response.status_code == 422
    unchanged_book = client.get(f"/api/v1/books/{book_id}").json()
    assert unchanged_book["total_copies"] == 2
    assert unchanged_book["available_copies"] == 0


def test_can_adjust_copy_count_while_a_copy_is_on_loan(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=2)
    assert create_loan(client, reader_id, book_id).status_code == 201
    response = client.patch(f"/api/v1/books/{book_id}", json={"total_copies": 3})
    assert response.status_code == 200
    assert response.json()["available_copies"] == 2


def test_loan_due_date_requires_timezone(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client)
    response = client.post(
        "/api/v1/loans",
        json={"reader_id": reader_id, "book_id": book_id, "due_at": "2030-05-01T12:00:00"},
    )
    assert response.status_code == 422


def test_book_update_rejects_null_required_fields(client: TestClient) -> None:
    book_id = create_book(client)
    response = client.patch(f"/api/v1/books/{book_id}", json={"title": None})
    assert response.status_code == 422


def test_reader_can_borrow_book_again_after_return(client: TestClient) -> None:
    reader_id = create_reader(client)
    book_id = create_book(client, copies=1)
    first_loan = create_loan(client, reader_id, book_id).json()
    assert client.post(f"/api/v1/loans/{first_loan['id']}/return").status_code == 200
    second_loan_response = create_loan(client, reader_id, book_id)
    assert second_loan_response.status_code == 201
    assert second_loan_response.json()["id"] != first_loan["id"]
