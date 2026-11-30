from decimal import Decimal
from unittest.mock import Mock, call

import pytest

from src.models.entities import Order, Product
from src.models.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    OrderNotFoundError,
    ProductNotFoundError,
    ValidationError,
)
from src.services import StoreService


@pytest.fixture
def repository_mock():
    return Mock()


@pytest.fixture
def service_mock(repository_mock):
    return StoreService(repository_mock)


def test_create_product_trims_name_and_delegates_to_repository(service_mock, repository_mock):
    expected = Product(1, "Мышь", Decimal("900.00"), 8)
    repository_mock.get_product_by_name.return_value = None
    repository_mock.create_product.return_value = expected

    result = service_mock.create_product("  Мышь  ", "900", 8)

    assert result == expected
    repository_mock.get_product_by_name.assert_called_once_with("Мышь")
    repository_mock.create_product.assert_called_once_with(
        "Мышь", Decimal("900.00"), 8
    )


def test_create_product_rejects_empty_name(service_mock, repository_mock):
    with pytest.raises(ValidationError, match="Название"):
        service_mock.create_product("   ", 100, 1)
    repository_mock.create_product.assert_not_called()


@pytest.mark.parametrize("price", [-1, "-0.01", "NaN", "Infinity", "не цена"])
def test_create_product_rejects_invalid_price(service_mock, repository_mock, price):
    with pytest.raises(ValidationError):
        service_mock.create_product("Товар", price, 1)
    repository_mock.create_product.assert_not_called()


@pytest.mark.parametrize("stock", [-1, 1.5, True, "5"])
def test_create_product_rejects_invalid_stock(service_mock, repository_mock, stock):
    with pytest.raises(ValidationError):
        service_mock.create_product("Товар", 100, stock)
    repository_mock.create_product.assert_not_called()


def test_create_product_rejects_duplicate_name(service_mock, repository_mock, sample_product):
    repository_mock.get_product_by_name.return_value = sample_product
    with pytest.raises(DuplicateProductError):
        service_mock.create_product("Клавиатура", 1500, 10)
    repository_mock.create_product.assert_not_called()


def test_get_product_returns_product(service_mock, repository_mock, sample_product):
    repository_mock.get_product.return_value = sample_product
    assert service_mock.get_product(1) == sample_product
    repository_mock.get_product.assert_called_once_with(1)


def test_get_product_raises_when_missing(service_mock, repository_mock):
    repository_mock.get_product.return_value = None
    with pytest.raises(ProductNotFoundError):
        service_mock.get_product(77)


def test_get_product_rejects_invalid_id(service_mock, repository_mock):
    with pytest.raises(ValidationError):
        service_mock.get_product(0)
    repository_mock.get_product.assert_not_called()


def test_list_products_uses_repository(service_mock, repository_mock, sample_product):
    repository_mock.list_products.return_value = [sample_product]
    assert service_mock.list_products() == [sample_product]
    repository_mock.list_products.assert_called_once_with()


def test_search_products_trims_query(service_mock, repository_mock, sample_product):
    repository_mock.search_products.return_value = [sample_product]
    assert service_mock.search_products(" клав ") == [sample_product]
    repository_mock.search_products.assert_called_once_with("клав")


def test_search_products_rejects_empty_query(service_mock, repository_mock):
    with pytest.raises(ValidationError):
        service_mock.search_products(" ")
    repository_mock.search_products.assert_not_called()


def test_update_product_stock_delegates(service_mock, repository_mock, sample_product):
    updated = Product(1, "Клавиатура", Decimal("1500.00"), 4)
    repository_mock.get_product.return_value = sample_product
    repository_mock.update_product_stock.return_value = updated

    assert service_mock.update_product_stock(1, 4) == updated
    repository_mock.update_product_stock.assert_called_once_with(1, 4)


def test_update_product_stock_rejects_negative_value(service_mock, repository_mock):
    with pytest.raises(ValidationError):
        service_mock.update_product_stock(1, -2)
    repository_mock.update_product_stock.assert_not_called()


def test_update_product_stock_raises_when_product_missing(service_mock, repository_mock):
    repository_mock.get_product.return_value = None
    with pytest.raises(ProductNotFoundError):
        service_mock.update_product_stock(99, 5)
    repository_mock.update_product_stock.assert_not_called()


def test_calculate_order_total(service_mock, repository_mock):
    repository_mock.get_product.side_effect = [
        Product(1, "Клавиатура", Decimal("1500.00"), 10),
        Product(2, "Мышь", Decimal("900.00"), 10),
    ]

    total = service_mock.calculate_order_total([(1, 2), (2, 1)])

    assert total == Decimal("3900.00")
    assert repository_mock.get_product.call_args_list == [call(1), call(2)]


def test_calculate_order_total_fails_for_absent_product(service_mock, repository_mock):
    repository_mock.get_product.return_value = None
    with pytest.raises(ProductNotFoundError):
        service_mock.calculate_order_total([(404, 1)])


def test_calculate_order_total_fails_when_stock_is_insufficient(service_mock, repository_mock):
    repository_mock.get_product.return_value = Product(
        1, "Клавиатура", Decimal("1500.00"), 1
    )
    with pytest.raises(InsufficientStockError):
        service_mock.calculate_order_total([(1, 2)])


def test_create_order_validates_then_calls_repository(service_mock, repository_mock):
    product = Product(1, "Клавиатура", Decimal("1500.00"), 10)
    expected = Order(5, "2026-01-01 10:00:00", Decimal("3000.00"), ())
    repository_mock.get_product.return_value = product
    repository_mock.create_order.return_value = expected

    result = service_mock.create_order([(1, 2)])

    assert result == expected
    repository_mock.get_product.assert_called_once_with(1)
    repository_mock.create_order.assert_called_once_with([(1, 2)])


def test_create_order_rejects_empty_items(service_mock, repository_mock):
    with pytest.raises(ValidationError, match="пустой"):
        service_mock.create_order([])
    repository_mock.create_order.assert_not_called()


@pytest.mark.parametrize("quantity", [0, -1, 1.2, True, "2"])
def test_create_order_rejects_invalid_quantity(service_mock, repository_mock, quantity):
    with pytest.raises(ValidationError):
        service_mock.create_order([(1, quantity)])
    repository_mock.create_order.assert_not_called()


def test_create_order_rejects_malformed_item(service_mock, repository_mock):
    with pytest.raises(ValidationError):
        service_mock.create_order([1, 2])
    repository_mock.create_order.assert_not_called()


def test_create_order_combines_repeated_product_lines(service_mock, repository_mock):
    repository_mock.get_product.return_value = Product(
        1, "Клавиатура", Decimal("1500.00"), 10
    )
    repository_mock.create_order.return_value = Mock(id=3)

    service_mock.create_order([(1, 1), (1, 2)])

    repository_mock.get_product.assert_called_once_with(1)
    repository_mock.create_order.assert_called_once_with([(1, 3)])


def test_get_order_raises_when_missing(service_mock, repository_mock):
    repository_mock.get_order.return_value = None
    with pytest.raises(OrderNotFoundError):
        service_mock.get_order(123)


def test_list_orders_delegates_to_repository(service_mock, repository_mock):
    repository_mock.list_orders.return_value = []
    assert service_mock.list_orders() == []
    repository_mock.list_orders.assert_called_once_with()
