from sqlalchemy.exc import SQLAlchemyError

from app.database import init_db
from app import service


def read_int(prompt: str, minimum: int | None = None) -> int:
    while True:
        try:
            value = int(input(prompt))
            if minimum is not None and value < minimum:
                print(f"Введите число не меньше {minimum}.")
                continue
            return value
        except ValueError:
            print("Ошибка: необходимо ввести целое число.")


def print_book(book):
    print(
        f"ID: {book.id} | {book.title} | {book.author} | "
        f"{book.year} г. | доступно: {book.available_copies}/{book.total_copies}"
    )


def print_books(books):
    if not books:
        print("Книги не найдены.")
        return

    for book in books:
        print_book(book)


def print_readers(readers):
    if not readers:
        print("Читателей пока нет.")
        return

    for reader in readers:
        print(f"ID: {reader.id} | {reader.full_name} | {reader.email}")


def print_loans(loans):
    if not loans:
        print("Записей о выдаче нет.")
        return

    for loan in loans:
        status = "возвращена" if loan.returned_at else "на руках"
        print(
            f"Выдача ID: {loan.id} | Книга: {loan.book.title} | "
            f"выдана: {loan.loan_date} | вернуть до: {loan.due_date} | {status}"
        )


def show_menu():
    print("\n========== БИБЛИОТЕКА ==========")
    print("1. Добавить читателя")
    print("2. Добавить книгу")
    print("3. Показать все книги")
    print("4. Найти книгу по ID")
    print("5. Поиск книги по названию или автору")
    print("6. Фильтр книг по автору (только доступные)")
    print("7. Сортировка книг")
    print("8. Изменить данные книги")
    print("9. Удалить книгу")
    print("10. Показать читателей")
    print("11. Выдать книгу читателю")
    print("12. Вернуть книгу")
    print("13. Показать выдачи читателя")
    print("14. Показать просроченные выдачи")
    print("0. Выход")
    print("================================")


def main():
    try:
        init_db()
    except SQLAlchemyError as error:
        print("Не удалось подключиться к базе данных.")
        print("Проверьте настройки PostgreSQL и строку DATABASE_URL.")
        print(f"Подробности: {error}")
        return

    print("База данных библиотеки готова к работе.")

    while True:
        show_menu()
        choice = input("Выберите действие: ").strip()

        try:
            if choice == "1":
                name = input("ФИО читателя: ")
                email = input("Email читателя: ")
                reader_id = service.create_reader(name, email)
                print(f"Читатель добавлен. Его ID: {reader_id}")

            elif choice == "2":
                title = input("Название книги: ")
                author = input("Автор: ")
                year = read_int("Год издания: ", 1)
                copies = read_int("Количество экземпляров: ", 1)
                book_id = service.create_book(title, author, year, copies)
                print(f"Книга добавлена. Её ID: {book_id}")

            elif choice == "3":
                print_books(service.get_all_books())

            elif choice == "4":
                book_id = read_int("Введите ID книги: ", 1)
                print_book(service.get_book_by_id(book_id))

            elif choice == "5":
                text = input("Введите название или автора: ")
                print_books(service.find_books(text))

            elif choice == "6":
                author = input("Введите автора: ")
                print_books(service.filter_books(author))

            elif choice == "7":
                print("1. По названию (по алфавиту)")
                print("2. По году издания (от новых к старым)")
                sort_choice = input("Выберите сортировку: ").strip()
                if sort_choice == "1":
                    print_books(service.get_sorted_books("title"))
                elif sort_choice == "2":
                    print_books(service.get_sorted_books("year"))
                else:
                    print("Неизвестный вариант сортировки.")

            elif choice == "8":
                book_id = read_int("ID книги: ", 1)
                title = input("Новое название: ")
                author = input("Новый автор: ")
                year = read_int("Новый год издания: ", 1)
                service.update_book(book_id, title, author, year)
                print("Данные книги изменены.")

            elif choice == "9":
                book_id = read_int("ID книги для удаления: ", 1)
                service.delete_book(book_id)
                print("Книга удалена.")

            elif choice == "10":
                print_readers(service.get_all_readers())

            elif choice == "11":
                print("Сначала посмотрите ID читателя и книги в соответствующих списках.")
                reader_id = read_int("ID читателя: ", 1)
                book_id = read_int("ID книги: ", 1)
                loan_id = service.issue_book(reader_id, book_id)
                print(f"Книга выдана. ID записи о выдаче: {loan_id}")
                print("Срок выдачи — 14 дней.")

            elif choice == "12":
                loan_id = read_int("ID записи о выдаче: ", 1)
                service.return_book(loan_id)
                print("Книга возвращена.")

            elif choice == "13":
                reader_id = read_int("ID читателя: ", 1)
                reader, loans = service.get_reader_loans(reader_id)
                print(f"Выдачи читателя: {reader.full_name}")
                print_loans(loans)

            elif choice == "14":
                overdue = service.get_overdue_loans()
                if not overdue:
                    print("Просроченных выдач нет.")
                else:
                    for loan in overdue:
                        print(
                            f"ID выдачи: {loan.id} | Читатель: {loan.reader.full_name} | "
                            f"Книга: {loan.book.title} | срок возврата: {loan.due_date}"
                        )

            elif choice == "0":
                print("Работа программы завершена.")
                break

            else:
                print("Такого пункта меню нет.")

        except ValueError as error:
            print(f"Ошибка: {error}")
        except SQLAlchemyError as error:
            print("Ошибка при работе с базой данных.")
            print(f"Подробности: {error}")


if __name__ == "__main__":
    main()
