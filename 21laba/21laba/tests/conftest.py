import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from library_app.database import Base, get_db
from library_app.main import app
from library_app import models  # noqa: F401


@pytest.fixture()
def engine():
    test_engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture()
def db_session(engine):
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = factory()
    yield db
    db.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def register_reader(client):
    def _register(email="reader@example.com", password="ReaderPass123", full_name="Тестовый Читатель"):
        response = client.post("/auth/register", json={
            "full_name": full_name, "email": email, "password": password
        })
        assert response.status_code == 201, response.text
        return response.json()
    return _register


@pytest.fixture()
def librarian(db_session):
    from library_app.models import Reader
    from library_app.security import hash_password

    reader = Reader(
        full_name="Библиотекарь", email="librarian@example.com",
        password_hash=hash_password("LibrarianPass123"), role="librarian",
    )
    db_session.add(reader)
    db_session.commit()
    db_session.refresh(reader)
    return reader


@pytest.fixture()
def librarian_headers(client, librarian):
    response = client.post("/auth/login", data={
        "username": librarian.email, "password": "LibrarianPass123"
    })
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def reader_headers(client, register_reader):
    register_reader()
    response = client.post("/auth/login", data={
        "username": "reader@example.com", "password": "ReaderPass123"
    })
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def create_author(client, librarian_headers):
    def _create(name="Фёдор Достоевский"):
        existing = client.get("/authors", params={"q": name})
        for author in existing.json():
            if author["name"] == name:
                return author
        response = client.post("/authors", json={"name": name}, headers=librarian_headers)
        assert response.status_code == 201, response.text
        return response.json()
    return _create


@pytest.fixture()
def create_book(client, librarian_headers, create_author):
    def _create(title="Преступление и наказание", isbn="9781234567890", total_copies=2, author_ids=None, year=1866):
        if author_ids is None:
            author_ids = [create_author()["id"]]
        response = client.post("/books", json={
            "title": title, "isbn": isbn, "publication_year": year,
            "total_copies": total_copies, "author_ids": author_ids,
        }, headers=librarian_headers)
        assert response.status_code == 201, response.text
        return response.json()
    return _create
