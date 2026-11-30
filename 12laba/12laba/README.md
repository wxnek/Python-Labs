# Лабораторная работа №12 — вариант 2 «Библиотека»

Консольная программа на Python с SQLAlchemy 2.x и PostgreSQL.

## Структура проекта

```text
lab12_library/
├── app/
│   ├── __init__.py
│   ├── database.py
│   ├── models.py
│   ├── repository.py
│   ├── service.py
│   └── main.py
└── requirements.txt
```

- `models.py` — три ORM-модели: Reader, Book и Loan.
- `database.py` — подключение к PostgreSQL и создание таблиц.
- `repository.py` — получение, добавление и поиск данных в БД.
- `service.py` — проверки и логика выдачи/возврата книг.
- `main.py` — консольное меню и ввод пользователя.

## Запуск на Windows

1. Установить Python 3.10 или новее.
2. Создать базу данных `library_db` в PostgreSQL (например, через pgAdmin).
3. Открыть терминал в папке `lab12_library`.
4. Создать виртуальное окружение и установить зависимости:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

5. Указать строку подключения. Замените `postgres` и `password` на свои логин и пароль PostgreSQL:

```powershell
$env:DATABASE_URL="postgresql+psycopg://postgres:password@localhost:5432/library_db"
```

6. Запустить программу:

```powershell
python -m app.main
```

Таблицы создаются автоматически при первом запуске.

## Запуск на Linux

В каталоге проекта:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL="postgresql+psycopg://postgres:password@localhost:5432/library_db"
python -m app.main
```

## Что реализовано

- Три связанные таблицы: readers, books, loans.
- Добавление читателя и книги.
- Получение книги по ID и вывод всех книг.
- Изменение и удаление книги.
- Поиск по названию или автору.
- Фильтрация по автору и наличию доступных экземпляров.
- Сортировка по названию и году издания.
- Выдача книги читателю и возврат книги.
- Просмотр выдач читателя и просроченных выдач.
- Проверка некорректного ввода, отсутствующих записей и повторного email.
- Транзакция при выдаче: уменьшение числа доступных экземпляров и добавление записи о выдаче выполняются вместе. При ошибке изменения отменяются.

Срок выдачи установлен равным 14 дням.
