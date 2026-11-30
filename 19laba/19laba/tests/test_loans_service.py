from datetime import date, timedelta

import pytest
from fastapi import HTTPException

from services.loans_service.app import main as loans_main
from services.loans_service.app.models import Loan


@pytest.fixture(autouse=True)
def mock_remote_services(monkeypatch):
    async def fake_get_reader(reader_id):
        if reader_id == 404:
            return None
        return {"id": reader_id, "full_name": "Иван Петров", "email": "ivan@example.com"}

    async def fake_reserve_book(book_id):
        if book_id == 404:
            raise HTTPException(status_code=404, detail="Книга не найдена")
        if book_id == 409:
            raise HTTPException(status_code=409, detail="Нет свободных экземпляров")
        return {"book_id": book_id, "title": "Чистый код", "available_copies": 1}

    async def fake_release_book(book_id):
        return {"book_id": book_id, "available_copies": 2}

    async def fake_publish_event(loan, event_type):
        return True

    monkeypatch.setattr(loans_main, "get_reader", fake_get_reader)
    monkeypatch.setattr(loans_main, "reserve_book", fake_reserve_book)
    monkeypatch.setattr(loans_main, "release_book", fake_release_book)
    monkeypatch.setattr(loans_main, "publish_loan_event", fake_publish_event)


def create_loan(client, **overrides):
    payload = {"reader_id": 1, "book_id": 1, "due_date": (date.today() + timedelta(days=14)).isoformat()}
    payload.update(overrides)
    return client.post("/loans", json=payload)


def test_create_loan_successfully(loans_setup):
    client, _ = loans_setup
    response = create_loan(client)
    assert response.status_code == 201
    assert response.json()["status"] == "ACTIVE"
    assert response.json()["event_published"] is True


def test_missing_reader_prevents_loan(loans_setup):
    client, _ = loans_setup
    response = create_loan(client, reader_id=404)
    assert response.status_code == 404


def test_unavailable_book_prevents_loan(loans_setup):
    client, _ = loans_setup
    response = create_loan(client, book_id=409)
    assert response.status_code == 409


def test_get_loan_by_id(loans_setup):
    client, _ = loans_setup
    loan_id = create_loan(client).json()["id"]
    response = client.get(f"/loans/{loan_id}")
    assert response.status_code == 200
    assert response.json()["reader_name"] == "Иван Петров"


def test_return_loan_changes_status(loans_setup):
    client, _ = loans_setup
    loan_id = create_loan(client).json()["id"]
    response = client.post(f"/loans/{loan_id}/return")
    assert response.status_code == 200
    assert response.json()["status"] == "RETURNED"
    assert response.json()["return_date"] == date.today().isoformat()


def test_second_return_is_rejected(loans_setup):
    client, _ = loans_setup
    loan_id = create_loan(client).json()["id"]
    assert client.post(f"/loans/{loan_id}/return").status_code == 200
    assert client.post(f"/loans/{loan_id}/return").status_code == 409


def test_list_loans_can_filter_by_status(loans_setup):
    client, _ = loans_setup
    create_loan(client)
    response = client.get("/loans", params={"status": "ACTIVE", "reader_id": 1})
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_delete_active_loan(loans_setup):
    client, _ = loans_setup
    loan_id = create_loan(client).json()["id"]
    assert client.delete(f"/loans/{loan_id}").status_code == 204
    assert client.get(f"/loans/{loan_id}").status_code == 404


def test_due_date_in_the_past_is_rejected(loans_setup):
    client, _ = loans_setup
    response = create_loan(client, due_date=(date.today() - timedelta(days=1)).isoformat())
    assert response.status_code == 422


def test_overdue_filter_returns_only_overdue_active_loans(loans_setup):
    client, session_factory = loans_setup
    create_loan(client)
    with session_factory() as db:
        loan = db.query(Loan).first()
        loan.due_date = date.today() - timedelta(days=1)
        db.commit()
    response = client.get("/loans", params={"overdue_only": "true"})
    assert response.status_code == 200
    assert len(response.json()) == 1
