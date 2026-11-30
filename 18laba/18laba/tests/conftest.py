from decimal import Decimal

import pytest

from src.models.entities import Product
from src.repositories import SQLiteStoreRepository
from src.services import StoreService


@pytest.fixture
def sample_product() -> Product:
    return Product(id=1, name="Клавиатура", price=Decimal("1500.00"), stock=10)


@pytest.fixture
def repository(tmp_path):
    repo = SQLiteStoreRepository(tmp_path / "test_store.sqlite3")
    yield repo
    repo.close()


@pytest.fixture
def service(repository):
    return StoreService(repository)
