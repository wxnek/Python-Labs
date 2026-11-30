def test_reader_can_borrow_available_book(client, reader_headers, create_book):
    book = create_book(total_copies=2)
    response = client.post("/loans", json={"book_id": book["id"], "loan_days": 10}, headers=reader_headers)
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert response.json()["book"]["id"] == book["id"]
    updated = client.get(f"/books/{book['id']}").json()
    assert updated["available_copies"] == 1


def test_cannot_borrow_when_no_copies_available(client, reader_headers, create_book):
    book = create_book(total_copies=1)
    assert client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).status_code == 201
    register = client.post("/auth/register", json={
        "full_name": "Второй Читатель", "email": "second@example.com", "password": "ReaderPass123"
    })
    assert register.status_code == 201
    token = client.post("/auth/login", data={"username": "second@example.com", "password": "ReaderPass123"}).json()["access_token"]
    response = client.post("/loans", json={"book_id": book["id"]}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 422


def test_reader_cannot_borrow_same_book_twice(client, reader_headers, create_book):
    book = create_book(total_copies=2)
    assert client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).status_code == 201
    response = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert response.status_code == 409
    assert client.get(f"/books/{book['id']}").json()["available_copies"] == 1


def test_unknown_book_cannot_be_borrowed(client, reader_headers):
    response = client.post("/loans", json={"book_id": 98765}, headers=reader_headers)
    assert response.status_code == 404


def test_loan_days_validation(client, reader_headers, create_book):
    book = create_book()
    response = client.post("/loans", json={"book_id": book["id"], "loan_days": 90}, headers=reader_headers)
    assert response.status_code == 422


def test_reader_can_return_own_book(client, reader_headers, create_book):
    book = create_book(total_copies=1)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    response = client.post(f"/loans/{loan['id']}/return", headers=reader_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "returned"
    assert client.get(f"/books/{book['id']}").json()["available_copies"] == 1


def test_cannot_return_loan_twice(client, reader_headers, create_book):
    book = create_book(total_copies=1)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    assert client.post(f"/loans/{loan['id']}/return", headers=reader_headers).status_code == 200
    response = client.post(f"/loans/{loan['id']}/return", headers=reader_headers)
    assert response.status_code == 409


def test_reader_cannot_return_another_readers_loan(client, reader_headers, create_book):
    book = create_book(total_copies=2)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    client.post("/auth/register", json={"full_name": "Другой", "email": "other@example.com", "password": "ReaderPass123"})
    token = client.post("/auth/login", data={"username": "other@example.com", "password": "ReaderPass123"}).json()["access_token"]
    response = client.post(f"/loans/{loan['id']}/return", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_reader_can_list_own_loans(client, reader_headers, create_book):
    book = create_book()
    client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    response = client.get("/loans?status=active", headers=reader_headers)
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_deleting_book_with_loan_history_is_forbidden(client, reader_headers, create_book, librarian_headers):
    book = create_book(total_copies=1)
    client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    response = client.delete(f"/books/{book['id']}", headers=librarian_headers)
    assert response.status_code == 409


def test_cannot_reduce_stock_below_active_loans(client, reader_headers, create_book, librarian_headers):
    book = create_book(total_copies=1)
    client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    response = client.patch(f"/books/{book['id']}", json={"total_copies": 0}, headers=librarian_headers)
    assert response.status_code == 422


def test_failed_issue_does_not_change_stock_or_create_loan(client, reader_headers, create_book):
    book = create_book(total_copies=1)
    first = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert first.status_code == 201
    second_reader = client.post("/auth/register", json={
        "full_name": "Читатель 2", "email": "reader2@example.com", "password": "ReaderPass123"
    })
    assert second_reader.status_code == 201
    token = client.post("/auth/login", data={
        "username": "reader2@example.com", "password": "ReaderPass123"
    }).json()["access_token"]
    second_headers = {"Authorization": f"Bearer {token}"}
    failed = client.post("/loans", json={"book_id": book["id"]}, headers=second_headers)
    assert failed.status_code == 422
    assert client.get(f"/books/{book['id']}").json()["available_copies"] == 0
    assert len(client.get("/loans", headers=reader_headers).json()) == 1


def test_librarian_can_return_another_readers_loan(client, reader_headers, create_book, librarian_headers):
    book = create_book(total_copies=1)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    response = client.post(f"/loans/{loan['id']}/return", headers=librarian_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "returned"


def test_librarian_can_list_all_loans(client, reader_headers, create_book, librarian_headers):
    book = create_book(total_copies=1)
    client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    response = client.get("/loans?status=active", headers=librarian_headers)
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_reader_cannot_query_another_readers_loan_list(client, reader_headers):
    response = client.get("/loans?reader_id=999", headers=reader_headers)
    assert response.status_code == 403


def test_reader_can_access_own_loan_by_id(client, reader_headers, create_book):
    book = create_book()
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    response = client.get(f"/loans/{loan['id']}", headers=reader_headers)
    assert response.status_code == 200


def test_reader_cannot_access_someone_elses_loan_by_id(client, reader_headers, create_book):
    book = create_book(total_copies=2)
    loan = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers).json()
    client.post("/auth/register", json={
        "full_name": "Читатель 3", "email": "reader3@example.com", "password": "ReaderPass123"
    })
    token = client.post("/auth/login", data={
        "username": "reader3@example.com", "password": "ReaderPass123"
    }).json()["access_token"]
    response = client.get(f"/loans/{loan['id']}", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_inactive_reader_cannot_borrow(client, reader_headers, create_book, db_session):
    from library_app.models import Reader

    reader = db_session.query(Reader).filter(Reader.email == "reader@example.com").one()
    reader.is_active = False
    db_session.commit()
    book = create_book()
    response = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert response.status_code == 401


def test_reader_can_borrow_same_book_again_after_return(client, reader_headers, create_book):
    book = create_book(total_copies=1)
    first = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert first.status_code == 201
    returned = client.post(f"/loans/{first.json()['id']}/return", headers=reader_headers)
    assert returned.status_code == 200
    second = client.post("/loans", json={"book_id": book["id"]}, headers=reader_headers)
    assert second.status_code == 201
    assert second.json()["status"] == "active"
