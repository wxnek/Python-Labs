from __future__ import annotations

import json
import logging
from pprint import pprint

from app.benchmark import run_benchmark
from app.cache import RedisCache, connect_redis
from app.config import CACHE_TTL_SECONDS, MONGODB_COLLECTION, MONGODB_DATABASE, MONGODB_URI, REDIS_URL
from app.mongodb import connect_mongodb
from app.models import Book
from app.seed import seed_database
from app.service import LibraryService


logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")


def _csv_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _print_book(book):
    if book is None:
        print("Книга не найдена.")
        return
    print(json.dumps(book, ensure_ascii=False, indent=2, default=str))


def _ask_new_book() -> Book:
    print("Введите данные книги:")
    title = input("Название: ").strip()
    authors = _csv_list(input("Авторы (через запятую): "))
    publisher = input("Издательство: ").strip()
    city = input("Город издательства: ").strip()
    genres = _csv_list(input("Жанры (через запятую): "))
    year = int(input("Год издания: "))
    isbn = input("ISBN: ").strip()
    total = int(input("Всего экземпляров: "))
    available = int(input("Доступно экземпляров: "))
    rating = float(input("Рейтинг (0–5): "))
    status = input("Статус (available/loaned/archived) [available]: ").strip() or "available"
    return Book(title, authors, {"name": publisher, "city": city}, genres, year, isbn,
                {"total": total, "available": available}, [], status, rating)


def show_menu():
    print("\n========== БИБЛИОТЕКА / LAB 13 / VARIANT 2 ==========")
    print("1. Добавить книгу")
    print("2. Найти книгу по ID (Cache-Aside)")
    print("3. Список книг")
    print("4. Поиск по названию / автору / ISBN")
    print("5. Изменить книгу")
    print("6. Удалить книгу")
    print("7. Статистика MongoDB")
    print("8. Состояние Redis")
    print("9. Очистить кэш Redis")
    print("10. Тест производительности MongoDB / Redis")
    print("11. Показать 10 демонстрационных запросов MongoDB")
    print("12. Добавить стартовые 20 книг")
    print("0. Выход")


def main():
    client = None
    redis_client = None
    try:
        client, repository = connect_mongodb(MONGODB_URI, MONGODB_DATABASE, MONGODB_COLLECTION)
        repository.ensure_indexes()
        redis_client = connect_redis(REDIS_URL)
        service = LibraryService(repository, RedisCache(redis_client, ttl_seconds=CACHE_TTL_SECONDS))
    except Exception as exc:
        print(f"Не удалось подключиться к MongoDB или Redis: {exc}")
        print("Запустите сервисы командой: docker compose up -d")
        if client is not None:
            client.close()
        return

    print("Подключение к MongoDB и Redis выполнено.")
    try:
        while True:
            show_menu()
            choice = input("Выберите действие: ").strip()
            try:
                if choice == "1":
                    book = service.add_book(_ask_new_book())
                    print("Книга добавлена:")
                    _print_book(book)
                elif choice == "2":
                    _print_book(service.get_book(input("ID книги: ").strip()))
                elif choice == "3":
                    books = service.list_books()
                    print(f"Найдено книг: {len(books)}")
                    for book in books:
                        print(f"{book['_id']} | {book['title']} | {book['year']} | {book['isbn']}")
                elif choice == "4":
                    query = input("Поисковая строка: ").strip()
                    books = service.search_books(query)
                    print(f"Результатов: {len(books)}")
                    for book in books:
                        print(f"{book['_id']} | {book['title']} | {', '.join(book['authors'])}")
                elif choice == "5":
                    book_id = input("ID книги: ").strip()
                    print("Изменение поддерживает поля title, year, rating, status и copies.available.")
                    field = input("Поле: ").strip()
                    value = input("Новое значение: ").strip()
                    if field == "copies.available":
                        changes = {"copies.available": int(value)}
                        current = repository.get_by_id(book_id)
                        if current is None:
                            print("Книга не найдена.")
                            continue
                        current["copies"]["available"] = int(value)
                        changes = {"copies": current["copies"]}
                    elif field in {"year", "rating"}:
                        changes = {field: int(value) if field == "year" else float(value)}
                    elif field in {"title", "status"}:
                        changes = {field: value}
                    else:
                        raise ValueError("Это поле нельзя изменить через меню")
                    _print_book(service.update_book(book_id, changes))
                elif choice == "6":
                    deleted = service.delete_book(input("ID книги: ").strip())
                    print("Книга удалена." if deleted else "Книга не найдена.")
                elif choice == "7":
                    pprint(service.get_statistics(), sort_dicts=False)
                elif choice == "8":
                    pprint(service.get_cache_status(), sort_dicts=False)
                elif choice == "9":
                    print(f"Удалено ключей Redis: {service.clear_cache()}")
                elif choice == "10":
                    book_id = input("ID книги для теста (Enter — взять первую): ").strip()
                    if not book_id:
                        first = service.list_books(limit=1)
                        if not first:
                            raise ValueError("В базе нет книг. Сначала добавьте стартовые данные.")
                        book_id = first[0]["_id"]
                    results = run_benchmark(repository, service.cache, book_id)
                    print("\nЗапросов | MongoDB всего (с) | Redis всего (с) | MongoDB среднее (мс) | Redis среднее (мс)")
                    for row in results:
                        print(f"{row['requests']:>8} | {row['mongodb_total_seconds']:.6f} | {row['redis_total_seconds']:.6f} | {row['mongodb_average_ms']:.6f} | {row['redis_average_ms']:.6f}")
                    print("Результаты сохранены в benchmark_results.csv")
                elif choice == "11":
                    results = repository.run_demo_queries()
                    for name, rows in results.items():
                        print(f"\n{name}: {len(rows)} записей")
                        pprint(rows[:5], sort_dicts=False)
                elif choice == "12":
                    print(f"Добавлено новых книг: {seed_database(repository)}")
                elif choice == "0":
                    print("Работа завершена.")
                    break
                else:
                    print("Неизвестный пункт меню.")
            except (ValueError, TypeError) as exc:
                print(f"Ошибка ввода: {exc}")
            except Exception as exc:
                print(f"Операция не выполнена: {exc}")
    finally:
        client.close()
        redis_client.close()


if __name__ == "__main__":
    main()
