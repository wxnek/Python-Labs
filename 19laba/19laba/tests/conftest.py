from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def make_test_database(base):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    return engine, session_factory, override_get_db


@pytest.fixture
def readers_setup():
    from services.readers_service.app.database import Base, get_db
    from services.readers_service.app.main import app

    engine, session_factory, override = make_test_database(Base)
    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client, session_factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def books_setup():
    from services.books_service.app.database import Base, get_db
    from services.books_service.app.main import app

    engine, session_factory, override = make_test_database(Base)
    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client, session_factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def loans_setup():
    from services.loans_service.app.database import Base, get_db
    from services.loans_service.app.main import app

    engine, session_factory, override = make_test_database(Base)
    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client, session_factory
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
