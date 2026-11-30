from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Product:
    """Товар интернет-магазина."""

    id: int
    name: str
    price: Decimal
    stock: int


@dataclass(frozen=True, slots=True)
class OrderItem:
    """Позиция заказа с сохранённой на момент покупки ценой."""

    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass(frozen=True, slots=True)
class Order:
    """Заказ покупателя."""

    id: int
    created_at: str
    total: Decimal
    items: tuple[OrderItem, ...]
