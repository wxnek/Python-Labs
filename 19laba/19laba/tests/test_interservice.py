from datetime import date, timedelta

from fastapi.testclient import TestClient

from services.books_service.app.database import Base as BooksBase, get_db as get_books_db
from services.books_service.app.main import app as books_app
from services.loans_service.app.database import Base as LoansBase, get_db as get_loans_db
from services.loans_service.app import main as loans_main
from services.loans_service.app.main import app as loans_app
from services.readers_service.app.database import Base as ReadersBase, get_db as get_readers_db
from services.readers_service.app.main import app as readers_app
from tests.conftest import make_test_database


def test_reader_book_and_loan_services_work_together(monkeypatch):
    readers_engine, readers_factory, readers_override = make_test_database(ReadersBase)
    books_engine, books_factory, books_override = make_test_database(BooksBase)
    loans_engine, loans_factory, loans_override = make_test_database(LoansBase)
    readers_app.dependency_overrides[get_readers_db] = readers_override
    books_app.dependency_overrides[get_books_db] = books_override
    loans_app.dependency_overrides[get_loans_db] = loans_override

    with TestClient(readers_app) as reader_client, TestClient(books_app) as book_client:
        reader = reader_client.post("/readers", json={
            "full_name": "Анна Смирнова", "email": "anna@example.com"
        }).json()
        book = book_client.post("/books", json={
            "title": "Алгоритмы", "author": "Томас Кормен", "genre": "Учебная литература",
            "published_year": 2009, "isbn": "9780262033848", "publisher": "MIT Press",
            "total_copies": 1, "rating": 4.7
        }).json()

        async def get_reader(reader_id):
            response = reader_client.get(f"/readers/{reader_id}")
            return response.json() if response.status_code == 200 else None

        async def reserve_book(book_id):
            response = book_client.post(f"/books/{book_id}/reserve")
            if response.status_code >= 400:
                from fastapi import HTTPException
                raise HTTPException(status_code=response.status_code, detail=response.json()["detail"])
            return response.json()

        async def release_book(book_id):
            return book_client.post(f"/books/{book_id}/release").json()

        async def publish_event(loan, event_type):
            return True

        monkeypatch.setattr(loans_main, "get_reader", get_reader)
        monkeypatch.setattr(loans_main, "reserve_book", reserve_book)
        monkeypatch.setattr(loans_main, "release_book", release_book)
        monkeypatch.setattr(loans_main, "publish_loan_event", publish_event)

        with TestClient(loans_app) as loan_client:
            response = loan_client.post("/loans", json={
                "reader_id": reader["id"], "book_id": book["id"],
                "due_date": (date.today() + timedelta(days=7)).isoformat()
            })
            assert response.status_code == 201
            assert response.json()["reader_name"] == "Анна Смирнова"
            assert book_client.get(f"/books/{book['id']}/availability").json()["available_copies"] == 0
            returned = loan_client.post(f"/loans/{response.json()['id']}/return")
            assert returned.status_code == 200
            assert book_client.get(f"/books/{book['id']}/availability").json()["available_copies"] == 1

    readers_app.dependency_overrides.clear()
    books_app.dependency_overrides.clear()
    loans_app.dependency_overrides.clear()
    for base, engine in [(ReadersBase, readers_engine), (BooksBase, books_engine), (LoansBase, loans_engine)]:
        base.metadata.drop_all(engine)
        engine.dispose()
