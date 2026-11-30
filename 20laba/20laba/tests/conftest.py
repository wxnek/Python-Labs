"""Shared pytest fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from library_app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Use PostgreSQL in CI and an isolated in-memory SQLite DB locally."""
    database_url = os.getenv("TEST_DATABASE_URL", "sqlite://")
    application = create_app(database_url, reset_schema=True)
    with TestClient(application) as test_client:
        yield test_client
