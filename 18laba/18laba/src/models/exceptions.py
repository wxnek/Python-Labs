class StoreError(Exception):
    """Базовая ошибка предметной области интернет-магазина."""


class ValidationError(StoreError, ValueError):
    """Ошибка входных данных."""


class ProductNotFoundError(StoreError):
    """Товар с указанным идентификатором не найден."""


class DuplicateProductError(StoreError):
    """Товар с таким названием уже существует."""


class InsufficientStockError(StoreError):
    """На складе недостаточно товара для заказа."""


class OrderNotFoundError(StoreError):
    """Заказ с указанным идентификатором не найден."""
