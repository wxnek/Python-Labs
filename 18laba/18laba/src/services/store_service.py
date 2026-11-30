from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from src.models.entities import Order, Product
from src.models.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    OrderNotFoundError,
    ProductNotFoundError,
    ValidationError,
)


class StoreService:
    """Бизнес-логика интернет-магазина."""

    def __init__(self, repository) -> None:
        self.repository = repository

    @staticmethod
    def _positive_id(value: int, field_name: str = "ID") -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValidationError(f"{field_name} должен быть положительным целым числом.")
        return value

    @staticmethod
    def _money(value: Decimal | str | int | float) -> Decimal:
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValidationError("Цена должна быть корректным числом.") from exc
        if not amount.is_finite() or amount < 0:
            raise ValidationError("Цена должна быть конечным неотрицательным числом.")
        try:
            return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise ValidationError("Цена выходит за допустимый числовой диапазон.") from exc

    @staticmethod
    def _non_negative_int(value: int, field_name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValidationError(f"{field_name} должно быть целым неотрицательным числом.")
        return value

    def create_product(
        self, name: str, price: Decimal | str | int | float, stock: int
    ) -> Product:
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("Название товара не должно быть пустым.")
        clean_name = name.strip()
        clean_price = self._money(price)
        clean_stock = self._non_negative_int(stock, "Количество на складе")

        if self.repository.get_product_by_name(clean_name) is not None:
            raise DuplicateProductError(
                f"Товар с названием «{clean_name}» уже существует."
            )
        return self.repository.create_product(clean_name, clean_price, clean_stock)

    def get_product(self, product_id: int) -> Product:
        product_id = self._positive_id(product_id, "ID товара")
        product = self.repository.get_product(product_id)
        if product is None:
            raise ProductNotFoundError(f"Товар с ID {product_id} не найден.")
        return product

    def list_products(self) -> list[Product]:
        return self.repository.list_products()

    def search_products(self, query: str) -> list[Product]:
        if not isinstance(query, str) or not query.strip():
            raise ValidationError("Поисковый запрос не должен быть пустым.")
        return self.repository.search_products(query.strip())

    def update_product_stock(self, product_id: int, new_stock: int) -> Product:
        product_id = self._positive_id(product_id, "ID товара")
        new_stock = self._non_negative_int(new_stock, "Количество на складе")
        self.get_product(product_id)
        updated = self.repository.update_product_stock(product_id, new_stock)
        if updated is None:
            raise ProductNotFoundError(f"Товар с ID {product_id} не найден.")
        return updated

    def _normalize_order_items(
        self, items: Iterable[tuple[int, int]]
    ) -> list[tuple[int, int]]:
        if isinstance(items, (str, bytes)):
            raise ValidationError("Позиции заказа должны быть списком пар (ID, количество).")
        try:
            raw_items = list(items)
        except TypeError as exc:
            raise ValidationError("Позиции заказа должны быть итерируемым списком.") from exc
        if not raw_items:
            raise ValidationError("Нельзя создать пустой заказ.")

        aggregated: dict[int, int] = {}
        for item in raw_items:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValidationError("Каждая позиция должна содержать ID товара и количество.")
            product_id, quantity = item
            product_id = self._positive_id(product_id, "ID товара")
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
                raise ValidationError("Количество товара в заказе должно быть положительным целым числом.")
            aggregated[product_id] = aggregated.get(product_id, 0) + quantity
        return list(aggregated.items())

    def calculate_order_total(self, items: Iterable[tuple[int, int]]) -> Decimal:
        normalized = self._normalize_order_items(items)
        total = Decimal("0.00")
        for product_id, quantity in normalized:
            product = self.get_product(product_id)
            if product.stock < quantity:
                raise InsufficientStockError(
                    f"Недостаточно товара «{product.name}»: доступно {product.stock}, "
                    f"запрошено {quantity}."
                )
            total += product.price * quantity
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def create_order(self, items: Iterable[tuple[int, int]]) -> Order:
        normalized = self._normalize_order_items(items)
        # Предварительная бизнес-проверка даёт понятную ошибку пользователю.
        # Repository повторно проверяет остатки внутри транзакции.
        self.calculate_order_total(normalized)
        return self.repository.create_order(normalized)

    def get_order(self, order_id: int) -> Order:
        order_id = self._positive_id(order_id, "ID заказа")
        order = self.repository.get_order(order_id)
        if order is None:
            raise OrderNotFoundError(f"Заказ с ID {order_id} не найден.")
        return order

    def list_orders(self) -> list[Order]:
        return self.repository.list_orders()
