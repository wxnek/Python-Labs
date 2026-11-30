"""FastAPI dependencies shared by API routers."""

from collections.abc import Generator

from fastapi import Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    if session_factory is None:
        raise RuntimeError("Database is not initialized")
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
