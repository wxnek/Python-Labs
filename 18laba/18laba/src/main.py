from decimal import Decimal, InvalidOperation
from pathlib import Path

from src.models.exceptions import StoreError
from src.repositories import SQLiteStoreRepository
from src.services import StoreService


DB_PATH = Path(__file__).resolve().parents[1] / "store.db"


def _print_products(service: StoreService) -> None:
    products = service.list_products()
    if not products:
        print("Каталог пока пуст.")
        return
    print("\nID | Название | Цена | Остаток")
    print("-" * 54)
    for product in products:
        print(f"{product.id} | {product.name} | {product.price:.2f} | {product.stock}")


def _print_order(order) -> None:
    print(f"\nЗаказ №{order.id} от {order.created_at}")
    for item in order.items:
        print(
            f"  {item.product_name}: {item.quantity} x {item.unit_price:.2f} "
            f"= {item.subtotal:.2f}"
        )
    print(f"Итого: {order.total:.2f}")


def run() -> None:
    repository = SQLiteStoreRepository(DB_PATH)
    service = StoreService(repository)
    actions = {
        "1": "Показать каталог",
        "2": "Добавить товар",
        "3": "Найти товар",
        "4": "Изменить остаток товара",
        "5": "Оформить заказ",
        "6": "Показать заказ",
        "7": "Показать все заказы",
        "0": "Выход",
    }

    try:
        while True:
            print("\n=== Интернет-магазин ===")
            for key, title in actions.items():
                print(f"{key}. {title}")
            choice = input("Выберите действие: ").strip()

            try:
                if choice == "1":
                    _print_products(service)
                elif choice == "2":
                    name = input("Название: ")
                    price = Decimal(input("Цена: ").replace(",", "."))
                    stock = int(input("Количество на складе: "))
                    product = service.create_product(name, price, stock)
                    print(f"Товар добавлен. ID: {product.id}")
                elif choice == "3":
                    query = input("Название или часть названия: ")
                    results = service.search_products(query)
                    for product in results:
                        print(f"{product.id}: {product.name} — {product.price:.2f}; остаток {product.stock}")
                    if not results:
                        print("Ничего не найдено.")
                elif choice == "4":
                    product_id = int(input("ID товара: "))
                    quantity = int(input("Новое количество: "))
                    product = service.update_product_stock(product_id, quantity)
                    print(f"Остаток товара «{product.name}» обновлён: {product.stock}")
                elif choice == "5":
                    raw = input("Позиции в формате ID:количество,ID:количество: ")
                    items = []
                    for part in raw.split(","):
                        product_id, quantity = part.split(":", maxsplit=1)
                        items.append((int(product_id), int(quantity)))
                    order = service.create_order(items)
                    print("Заказ успешно оформлен.")
                    _print_order(order)
                elif choice == "6":
                    order = service.get_order(int(input("ID заказа: ")))
                    _print_order(order)
                elif choice == "7":
                    orders = service.list_orders()
                    if not orders:
                        print("Заказов пока нет.")
                    for order in orders:
                        _print_order(order)
                elif choice == "0":
                    print("Работа завершена.")
                    break
                else:
                    print("Неизвестный пункт меню.")
            except (StoreError, ValueError, InvalidOperation) as exc:
                print(f"Ошибка: {exc}")
    finally:
        repository.close()


if __name__ == "__main__":
    run()
