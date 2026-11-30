from decimal import Decimal

import pytest

from src.models.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    ProductNotFoundError,
)
from src.services import StoreService


def test_product_creation_is_persisted(repository):
    service = StoreService(repository)
    created = service.create_product("Монитор", "12500.50", 6)

    loaded = service.get_product(created.id)

    assert loaded.name == "Монитор"
    assert loaded.price == Decimal("12500.50")
    assert loaded.stock == 6


def test_order_creation_saves_order_and_decreases_stock(repository):
    service = StoreService(repository)
    keyboard = service.create_product("Клавиатура", "1500.00", 10)
    mouse = service.create_product("Мышь", "900.00", 5)

    order = service.create_order([(keyboard.id, 2), (mouse.id, 1)])

    assert order.total == Decimal("3900.00")
    assert len(order.items) == 2
    assert service.get_product(keyboard.id).stock == 8
    assert service.get_product(mouse.id).stock == 4
    assert service.get_order(order.id) == order


def test_missing_product_does_not_create_order_or_change_stock(repository):
    service = StoreService(repository)
    keyboard = service.create_product("Клавиатура", 1500, 10)

    with pytest.raises(ProductNotFoundError):
        service.create_order([(keyboard.id, 1), (9999, 1)])

    assert service.get_product(keyboard.id).stock == 10
    assert service.list_orders() == []


def test_insufficient_stock_rolls_back_everything(repository):
    service = StoreService(repository)
    keyboard = service.create_product("Клавиатура", 1500, 10)
    mouse = service.create_product("Мышь", 900, 1)

    # Первая позиция допустима, вторая приводит к ошибке внутри транзакции.
    with pytest.raises(InsufficientStockError):
        repository.create_order([(keyboard.id, 2), (mouse.id, 3)])

    assert service.get_product(keyboard.id).stock == 10
    assert service.get_product(mouse.id).stock == 1
    assert repository.list_orders() == []


def test_duplicate_product_name_is_rejected(repository):
    service = StoreService(repository)
    service.create_product("Мышь", 900, 5)

    with pytest.raises(DuplicateProductError):
        service.create_product("Мышь", 1000, 3)


def test_stock_update_and_product_search_work_together(repository):
    service = StoreService(repository)
    mouse = service.create_product("Беспроводная мышь", 1200, 2)
    service.update_product_stock(mouse.id, 7)

    found = service.search_products("мышь")

    assert len(found) == 1
    assert found[0].id == mouse.id
    assert found[0].stock == 7
