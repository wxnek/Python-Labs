def test_create_author_as_librarian(client, librarian_headers):
    response = client.post("/authors", json={"name": "Александр Пушкин"}, headers=librarian_headers)
    assert response.status_code == 201
    assert response.json()["name"] == "Александр Пушкин"


def test_reader_cannot_create_author(client, reader_headers):
    response = client.post("/authors", json={"name": "Новый Автор"}, headers=reader_headers)
    assert response.status_code == 403


def test_duplicate_author_is_conflict(client, create_author, librarian_headers):
    create_author("Лев Толстой")
    response = client.post("/authors", json={"name": "Лев Толстой"}, headers=librarian_headers)
    assert response.status_code == 409


def test_create_book_with_author(client, create_book):
    book = create_book()
    assert book["title"] == "Преступление и наказание"
    assert book["available_copies"] == 2
    assert len(book["authors"]) == 1


def test_duplicate_isbn_is_conflict(client, create_book, librarian_headers):
    create_book()
    response = client.post("/books", json={
        "title": "Другая книга", "isbn": "9781234567890", "total_copies": 1
    }, headers=librarian_headers)
    assert response.status_code == 409


def test_book_not_found(client):
    response = client.get("/books/987654")
    assert response.status_code == 404


def test_book_filtering_by_multiple_conditions(client, create_book):
    create_book(title="Преступление и наказание", isbn="9781111111111", year=1866)
    create_book(title="Идиот", isbn="9782222222222", year=1869)
    response = client.get("/books?q=и&year_from=1867&available_only=true")
    assert response.status_code == 200
    assert [book["title"] for book in response.json()] == ["Идиот"]


def test_book_sorting_descending_by_year(client, create_book):
    create_book(title="Книга A", isbn="9783333333333", year=1900)
    create_book(title="Книга B", isbn="9784444444444", year=2000)
    response = client.get("/books?sort_by=year&direction=desc")
    assert response.status_code == 200
    assert response.json()[0]["title"] == "Книга B"


def test_book_pagination(client, create_book):
    create_book(title="Book A", isbn="9785555555555")
    create_book(title="Book B", isbn="9786666666666")
    response = client.get("/books?limit=1&offset=1&sort_by=title")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_author_books_relationship(client, create_book, create_author):
    author = create_author("Михаил Булгаков")
    create_book(title="Мастер и Маргарита", isbn="9787777777777", author_ids=[author["id"]])
    response = client.get(f"/authors/{author['id']}/books")
    assert response.status_code == 200
    assert response.json()[0]["title"] == "Мастер и Маргарита"


def test_update_book_changes_available_count_consistently(client, create_book, librarian_headers):
    book = create_book(total_copies=3)
    response = client.patch(f"/books/{book['id']}", json={"total_copies": 5}, headers=librarian_headers)
    assert response.status_code == 200
    assert response.json()["total_copies"] == 5
    assert response.json()["available_copies"] == 5


def test_delete_book(client, create_book, librarian_headers):
    book = create_book()
    response = client.delete(f"/books/{book['id']}", headers=librarian_headers)
    assert response.status_code == 204
    assert client.get(f"/books/{book['id']}").status_code == 404


def test_book_create_rejects_unknown_author(client, librarian_headers):
    response = client.post("/books", json={
        "title": "Книга без автора", "isbn": "9788888888888", "total_copies": 1, "author_ids": [99999]
    }, headers=librarian_headers)
    assert response.status_code == 404


def test_book_update_rejects_null_required_field(client, create_book, librarian_headers):
    book = create_book()
    response = client.patch(f"/books/{book['id']}", json={"title": None}, headers=librarian_headers)
    assert response.status_code == 422


def test_book_update_rejects_duplicate_isbn(client, create_book, librarian_headers):
    first = create_book(title="Первая", isbn="9789999999001")
    create_book(title="Вторая", isbn="9789999999002")
    response = client.patch(f"/books/{first['id']}", json={"isbn": "9789999999002"}, headers=librarian_headers)
    assert response.status_code == 409


def test_delete_unknown_book_returns_not_found(client, librarian_headers):
    response = client.delete("/books/123456", headers=librarian_headers)
    assert response.status_code == 404


def test_book_filter_by_author(client, create_book, create_author):
    author_one = create_author("Иван Тургенев")
    author_two = create_author("Николай Гоголь")
    create_book(title="Отцы и дети", isbn="9789999999011", author_ids=[author_one["id"]])
    create_book(title="Мёртвые души", isbn="9789999999012", author_ids=[author_two["id"]])
    response = client.get(f"/books?author_id={author_two['id']}")
    assert response.status_code == 200
    assert [book["title"] for book in response.json()] == ["Мёртвые души"]


def test_year_range_validation_rejects_reversed_bounds(client):
    response = client.get("/books?year_from=2000&year_to=1900")
    assert response.status_code == 422
    assert response.json()["error"] == "BUSINESS_RULE_VIOLATION"


def test_author_search_by_name(client, create_author):
    create_author("Александр Грин")
    response = client.get("/authors?q=Грин")
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Александр Грин"


def test_changing_total_copies_keeps_active_loans_reserved(client, reader_headers, create_book, librarian_headers):
    book = create_book(total_copies=3)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert loan.status_code == 201
    response = client.patch(f"/books/{book['id']}", json={"total_copies": 5}, headers=librarian_headers)
    assert response.status_code == 200
    assert response.json()["total_copies"] == 5
    assert response.json()["available_copies"] == 4
