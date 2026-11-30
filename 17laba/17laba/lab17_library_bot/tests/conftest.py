from __future__ import annotations

import pytest_asyncio

from app.database import Database
from app.repository import LibraryRepository
from app.services.library_service import LibraryService


@pytest_asyncio.fixture
async def library_service(tmp_path):
    database = Database(tmp_path / "test_library.db")
    await database.initialize()
    repository = LibraryRepository(database)
    yield LibraryService(repository)
