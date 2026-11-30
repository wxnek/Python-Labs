from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.cache import NoOpCache
from app.database import Base, get_db
from app.dependencies import get_cache, get_session_factory
from app.main import create_app


@pytest.fixture()
def test_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def session_factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture()
def client(session_factory):
    test_app = create_app(initialize_database=False)

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    test_app.dependency_overrides[get_db] = override_get_db
    test_app.dependency_overrides[get_cache] = lambda: NoOpCache()
    test_app.dependency_overrides[get_session_factory] = lambda: session_factory
    with TestClient(test_app) as test_client:
        yield test_client
    test_app.dependency_overrides.clear()


@pytest.fixture()
def sample_book():
    return {
        "title": "Тестовая книга",
        "author": "Иван Иванов",
        "genre": "Фантастика",
        "publication_year": 2020,
        "isbn": "978-5-00000-000-1",
        "publisher": "Тестовое издательство",
        "copies_count": 3,
        "rating": 4.5,
    }


@pytest.fixture()
def create_book(client):
    def _create(**overrides):
        payload = {
            "title": "Тестовая книга",
            "author": "Иван Иванов",
            "genre": "Фантастика",
            "publication_year": 2020,
            "isbn": "978-5-00000-000-1",
            "publisher": "Тестовое издательство",
            "copies_count": 3,
            "rating": 4.5,
        }
        payload.update(overrides)
        response = client.post("/books", json=payload)
        assert response.status_code == 201, response.text
        return response.json()

    return _create
