def test_health_endpoint_is_healthy(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_register_reader(client):
    response = client.post("/auth/register", json={
        "full_name": "Анна Смирнова", "email": "anna@example.com", "password": "StrongPass123"
    })
    assert response.status_code == 201
    assert response.json()["role"] == "reader"
    assert "password_hash" not in response.json()


def test_duplicate_email_is_conflict(client, register_reader):
    register_reader()
    response = client.post("/auth/register", json={
        "full_name": "Другой Читатель", "email": "reader@example.com", "password": "AnotherPass123"
    })
    assert response.status_code == 409


def test_password_must_be_long_enough(client):
    response = client.post("/auth/register", json={
        "full_name": "Анна Смирнова", "email": "anna@example.com", "password": "short"
    })
    assert response.status_code == 422


def test_login_returns_bearer_token(client, register_reader):
    register_reader()
    response = client.post("/auth/login", data={"username": "reader@example.com", "password": "ReaderPass123"})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_rejects_wrong_password(client, register_reader):
    register_reader()
    response = client.post("/auth/login", data={"username": "reader@example.com", "password": "incorrect"})
    assert response.status_code == 401


def test_private_endpoint_requires_auth(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_reader_can_view_own_profile(client, reader_headers):
    response = client.get("/auth/me", headers=reader_headers)
    assert response.status_code == 200
    assert response.json()["email"] == "reader@example.com"


def test_reader_cannot_access_librarian_endpoint(client, reader_headers):
    response = client.get("/readers", headers=reader_headers)
    assert response.status_code == 403


def test_librarian_can_list_readers(client, reader_headers, librarian_headers):
    response = client.get("/readers", headers=librarian_headers)
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_registration_cannot_assign_librarian_role(client):
    response = client.post("/auth/register", json={
        "full_name": "Обычный Пользователь", "email": "regular@example.com",
        "password": "RegularPass123", "role": "librarian",
    })
    assert response.status_code == 201
    assert response.json()["role"] == "reader"


def test_malformed_token_is_rejected(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer not-a-valid-token"})
    assert response.status_code == 401
