from services.readers_service.app import events as reader_events
from services.readers_service.app.models import LoanNotification, Reader


def create_reader(client, **overrides):
    payload = {
        "full_name": "Иван Петров",
        "email": "ivan@example.com",
        "phone": "+7-900-111-22-33",
    }
    payload.update(overrides)
    return client.post("/readers", json=payload)


def test_reader_can_be_created(readers_setup):
    client, _ = readers_setup
    response = create_reader(client)
    assert response.status_code == 201
    assert response.json()["full_name"] == "Иван Петров"
    assert response.json()["id"] == 1


def test_duplicate_email_returns_conflict(readers_setup):
    client, _ = readers_setup
    assert create_reader(client).status_code == 201
    duplicate = create_reader(client, full_name="Пётр Иванов")
    assert duplicate.status_code == 409


def test_get_reader_by_id(readers_setup):
    client, _ = readers_setup
    reader_id = create_reader(client).json()["id"]
    response = client.get(f"/readers/{reader_id}")
    assert response.status_code == 200
    assert response.json()["email"] == "ivan@example.com"


def test_unknown_reader_returns_404(readers_setup):
    client, _ = readers_setup
    assert client.get("/readers/999").status_code == 404


def test_update_reader(readers_setup):
    client, _ = readers_setup
    reader_id = create_reader(client).json()["id"]
    response = client.put(f"/readers/{reader_id}", json={"full_name": "Иван Сергеев"})
    assert response.status_code == 200
    assert response.json()["full_name"] == "Иван Сергеев"


def test_search_readers(readers_setup):
    client, _ = readers_setup
    create_reader(client)
    create_reader(client, full_name="Мария Смирнова", email="maria@example.com")
    response = client.get("/readers", params={"search": "Мария"})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["full_name"] == "Мария Смирнова"


def test_delete_reader(readers_setup):
    client, _ = readers_setup
    reader_id = create_reader(client).json()["id"]
    assert client.delete(f"/readers/{reader_id}").status_code == 204
    assert client.get(f"/readers/{reader_id}").status_code == 404


def test_invalid_reader_data_is_rejected(readers_setup):
    client, _ = readers_setup
    response = client.post("/readers", json={"full_name": "A", "email": "not-an-email"})
    assert response.status_code == 422


def test_loan_event_is_saved_as_notification(readers_setup, monkeypatch):
    client, session_factory = readers_setup
    reader_id = create_reader(client).json()["id"]
    monkeypatch.setattr(reader_events, "SessionLocal", session_factory)
    processed = reader_events.process_loan_event({
        "reader_id": reader_id,
        "loan_id": 17,
        "book_id": 8,
        "book_title": "Чистый код",
        "event_type": "LoanIssued",
        "due_date": "2026-12-01",
    })
    assert processed is True
    response = client.get("/notifications", params={"reader_id": reader_id})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert "Чистый код" in response.json()[0]["message"]


def test_event_for_unknown_reader_is_ignored(readers_setup, monkeypatch):
    _, session_factory = readers_setup
    monkeypatch.setattr(reader_events, "SessionLocal", session_factory)
    assert reader_events.process_loan_event({
        "reader_id": 999, "loan_id": 1, "book_id": 2, "event_type": "LoanIssued"
    }) is False


def test_notifications_route_is_available_under_readers_prefix(readers_setup):
    client, _ = readers_setup
    response = client.get("/readers/notifications")
    assert response.status_code == 200
    assert response.json() == []
