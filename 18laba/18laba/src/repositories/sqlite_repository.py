from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from src.models.entities import Order, OrderItem, Product
from src.models.exceptions import (
    DuplicateProductError,
    InsufficientStockError,
    OrderNotFoundError,
    ProductNotFoundError,
)


def _to_cents(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal("1")))


def _from_cents(value: int) -> Decimal:
    return (Decimal(value) / Decimal(100)).quantize(Decimal("0.01"))


class SQLiteStoreRepository:
    """Репозиторий товаров и заказов на SQLite.

    SQLite используется как постоянное хранилище, а SQL транзакция при
    оформлении заказа обеспечивает атомарное списание остатков и создание
    заказа вместе с его позициями.
    """

    def __init__(self, database_path: str | Path = "store.db") -> None:
        self.database_path = str(database_path)
        self._connection = sqlite3.connect(self.database_path, timeout=10)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._create_schema()

    def _create_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
                stock INTEGER NOT NULL CHECK (stock >= 0)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                total_cents INTEGER NOT NULL CHECK (total_cents >= 0)
            );

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0)
            );

            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_order_items_order_id
                ON order_items(order_id);
            """
        )

    @staticmethod
    def _product_from_row(row: sqlite3.Row | None) -> Product | None:
        if row is None:
            return None
        return Product(
            id=int(row["id"]),
            name=str(row["name"]),
            price=_from_cents(int(row["price_cents"])),
            stock=int(row["stock"]),
        )

    def create_product(self, name: str, price: Decimal, stock: int) -> Product:
        try:
            cursor = self._connection.execute(
                "INSERT INTO products(name, price_cents, stock) VALUES (?, ?, ?)",
                (name, _to_cents(price), stock),
            )
            self._connection.commit()
        except sqlite3.IntegrityError as exc:
            self._connection.rollback()
            if "products.name" in str(exc).lower() or "unique constraint" in str(exc).lower():
                raise DuplicateProductError(
                    f"Товар с названием «{name}» уже существует."
                ) from exc
            raise
        product = self.get_product(int(cursor.lastrowid))
        assert product is not None
        return product

    def get_product(self, product_id: int) -> Product | None:
        row = self._connection.execute(
            "SELECT id, name, price_cents, stock FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
        return self._product_from_row(row)

    def get_product_by_name(self, name: str) -> Product | None:
        row = self._connection.execute(
            "SELECT id, name, price_cents, stock FROM products WHERE name = ?",
            (name,),
        ).fetchone()
        return self._product_from_row(row)

    def list_products(self) -> list[Product]:
        rows = self._connection.execute(
            "SELECT id, name, price_cents, stock FROM products ORDER BY id"
        ).fetchall()
        return [self._product_from_row(row) for row in rows if row is not None]  # type: ignore[list-item]

    def search_products(self, query: str) -> list[Product]:
        rows = self._connection.execute(
            """SELECT id, name, price_cents, stock
               FROM products WHERE name LIKE ? COLLATE NOCASE ORDER BY name""",
            (f"%{query}%",),
        ).fetchall()
        return [self._product_from_row(row) for row in rows if row is not None]  # type: ignore[list-item]

    def update_product_stock(self, product_id: int, new_stock: int) -> Product | None:
        cursor = self._connection.execute(
            "UPDATE products SET stock = ? WHERE id = ?",
            (new_stock, product_id),
        )
        self._connection.commit()
        if cursor.rowcount == 0:
            return None
        return self.get_product(product_id)

    def delete_product(self, product_id: int) -> bool:
        try:
            cursor = self._connection.execute(
                "DELETE FROM products WHERE id = ?", (product_id,)
            )
            self._connection.commit()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            self._connection.rollback()
            raise

    def create_order(self, items: Iterable[tuple[int, int]]) -> Order:
        """Создать заказ и списать остатки в одной транзакции.

        Повторная проверка наличия внутри BEGIN IMMEDIATE защищает от ситуации,
        когда остаток изменился после предварительной проверки в Service.
        При любой ошибке все изменения откатываются.
        """
        normalized: dict[int, int] = {}
        for product_id, quantity in items:
            normalized[product_id] = normalized.get(product_id, 0) + quantity
        if not normalized:
            raise ValueError("Нельзя создать пустой заказ.")

        try:
            self._connection.execute("BEGIN IMMEDIATE")
            snapshots: list[tuple[int, str, int, int]] = []
            total_cents = 0

            for product_id, quantity in normalized.items():
                row = self._connection.execute(
                    "SELECT id, name, price_cents, stock FROM products WHERE id = ?",
                    (product_id,),
                ).fetchone()
                if row is None:
                    raise ProductNotFoundError(
                        f"Товар с ID {product_id} не найден."
                    )
                available = int(row["stock"])
                if available < quantity:
                    raise InsufficientStockError(
                        f"Недостаточно товара «{row['name']}»: доступно {available}, "
                        f"запрошено {quantity}."
                    )

                unit_price_cents = int(row["price_cents"])
                total_cents += unit_price_cents * quantity
                snapshots.append(
                    (product_id, str(row["name"]), quantity, unit_price_cents)
                )

            for product_id, _name, quantity, _price in snapshots:
                self._connection.execute(
                    "UPDATE products SET stock = stock - ? WHERE id = ?",
                    (quantity, product_id),
                )

            cursor = self._connection.execute(
                "INSERT INTO orders(total_cents) VALUES (?)", (total_cents,)
            )
            order_id = int(cursor.lastrowid)

            self._connection.executemany(
                """INSERT INTO order_items
                   (order_id, product_id, product_name, quantity, unit_price_cents)
                   VALUES (?, ?, ?, ?, ?)""",
                [
                    (order_id, product_id, name, quantity, unit_price)
                    for product_id, name, quantity, unit_price in snapshots
                ],
            )
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

        order = self.get_order(order_id)
        assert order is not None
        return order

    def get_order(self, order_id: int) -> Order | None:
        row = self._connection.execute(
            "SELECT id, created_at, total_cents FROM orders WHERE id = ?",
            (order_id,),
        ).fetchone()
        if row is None:
            return None
        item_rows = self._connection.execute(
            """SELECT product_id, product_name, quantity, unit_price_cents
               FROM order_items WHERE order_id = ? ORDER BY id""",
            (order_id,),
        ).fetchall()
        order_items = tuple(
            OrderItem(
                product_id=int(item["product_id"]),
                product_name=str(item["product_name"]),
                quantity=int(item["quantity"]),
                unit_price=_from_cents(int(item["unit_price_cents"])),
            )
            for item in item_rows
        )
        return Order(
            id=int(row["id"]),
            created_at=str(row["created_at"]),
            total=_from_cents(int(row["total_cents"])),
            items=order_items,
        )

    def list_orders(self) -> list[Order]:
        rows = self._connection.execute(
            "SELECT id FROM orders ORDER BY id DESC"
        ).fetchall()
        orders: list[Order] = []
        for row in rows:
            order = self.get_order(int(row["id"]))
            if order is not None:
                orders.append(order)
        return orders

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "SQLiteStoreRepository":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
