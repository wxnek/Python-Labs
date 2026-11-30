def create_book(client, **overrides):
    payload = {
        "title": "Чистый код",
        "author": "Роберт Мартин",
        "genre": "Программирование",
        "published_year": 2008,
        "isbn": "9780132350884",
        "publisher": "Prentice Hall",
        "total_copies": 2,
        "rating": 4.8,
    }
    payload.update(overrides)
    return client.post("/books", json=payload)


def test_book_can_be_created(books_setup):
    client, _ = books_setup
    response = create_book(client)
    assert response.status_code == 201
    assert response.json()["available_copies"] == 2


def test_duplicate_isbn_returns_conflict(books_setup):
    client, _ = books_setup
    assert create_book(client).status_code == 201
    assert create_book(client, title="Другая книга").status_code == 409


def test_get_book_by_id(books_setup):
    client, _ = books_setup
    book_id = create_book(client).json()["id"]
    response = client.get(f"/books/{book_id}")
    assert response.status_code == 200
    assert response.json()["title"] == "Чистый код"


def test_missing_book_returns_404(books_setup):
    client, _ = books_setup
    assert client.get("/books/777").status_code == 404


def test_filter_by_genre_and_availability(books_setup):
    client, _ = books_setup
    create_book(client)
    create_book(client, title="Властелин колец", author="Толкин", genre="Фэнтези", isbn="9780261103573")
    response = client.get("/books", params={"genre": "Фэнтези", "available_only": "true"})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Властелин колец"


def test_sort_books_by_rating_descending(books_setup):
    client, _ = books_setup
    create_book(client)
    create_book(client, title="Властелин колец", author="Толкин", genre="Фэнтези", isbn="9780261103573", rating=4.9)
    response = client.get("/books", params={"sort_by": "rating", "descending": "true"})
    assert response.status_code == 200
    assert response.json()[0]["rating"] == 4.9


def test_update_book_metadata(books_setup):
    client, _ = books_setup
    book_id = create_book(client).json()["id"]
    response = client.put(f"/books/{book_id}", json={"rating": 4.5})
    assert response.status_code == 200
    assert response.json()["rating"] == 4.5


def test_reservation_reduces_available_copies(books_setup):
    client, _ = books_setup
    book_id = create_book(client, total_copies=1).json()["id"]
    response = client.post(f"/books/{book_id}/reserve")
    assert response.status_code == 200
    assert response.json()["available_copies"] == 0


def test_second_reservation_is_rejected_when_no_copies_left(books_setup):
    client, _ = books_setup
    book_id = create_book(client, total_copies=1).json()["id"]
    assert client.post(f"/books/{book_id}/reserve").status_code == 200
    assert client.post(f"/books/{book_id}/reserve").status_code == 409


def test_release_increases_available_copies(books_setup):
    client, _ = books_setup
    book_id = create_book(client, total_copies=1).json()["id"]
    client.post(f"/books/{book_id}/reserve")
    response = client.post(f"/books/{book_id}/release")
    assert response.status_code == 200
    assert response.json()["available_copies"] == 1


def test_book_cannot_be_deleted_while_issued(books_setup):
    client, _ = books_setup
    book_id = create_book(client, total_copies=1).json()["id"]
    client.post(f"/books/{book_id}/reserve")
    assert client.delete(f"/books/{book_id}").status_code == 409


def test_book_can_be_deleted_when_all_copies_returned(books_setup):
    client, _ = books_setup
    book_id = create_book(client).json()["id"]
    assert client.delete(f"/books/{book_id}").status_code == 204
