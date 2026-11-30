# Лабораторная работа №15 — Библиотека (вариант 2)

Веб-приложение на Flask для ведения каталога книг, авторов и читателей, а также учёта выдачи и возврата экземпляров.

## Что реализовано

- Flask Application Factory и Blueprint-разделение HTML-маршрутов и REST API.
- Серверный HTML-интерфейс на Jinja2: обзор, каталог книг, карточки книг, авторы, читатели, журнал выдач и формы управления.
- SQLAlchemy 2.x ORM и PostgreSQL.
- Модели `Book`, `Author`, `Reader`, `Loan`; связь многие-ко-многим между книгами и авторами, связи один-ко-многим между книгами/читателями и записями выдачи.
- Полный CRUD для основных сущностей и API-операции для журнала выдач.
- Поиск по названию, ISBN, издательству и имени автора; фильтры по жанру, автору и наличию; сортировка по названию и году в обоих направлениях.
- Выдача книги с проверкой свободных экземпляров и автоматическим уменьшением остатка; возврат с восстановлением остатка. Операции выполняются в транзакции, строка книги/выдачи блокируется `FOR UPDATE` в PostgreSQL.
- Проверка входных данных, уникальности ISBN и e-mail, защита от удаления связанных записей, обработчики 400/404/409/500.
- CSRF-защита HTML-форм, переменные окружения, журналирование запросов.
- Демонстрационные записи, Docker Compose для PostgreSQL и Flask, pytest-тесты.

## Запуск через Docker Compose (рекомендуется)

Установите Docker Desktop или Docker Engine с Compose Plugin. В корне проекта выполните:

```bash
docker compose up --build
```

При первом запуске автоматически создаются таблицы и добавляются демонстрационные данные. Откройте:

- Интерфейс: http://localhost:5000
- Каталог: http://localhost:5000/books
- REST API: http://localhost:5000/api
- Проверка состояния: http://localhost:5000/api/health

Остановка:

```bash
docker compose down
```

Остановка с удалением локального тома базы (удалит данные):

```bash
docker compose down -v
```

## Локальный запуск без Docker

Требуются Python 3.11+ и PostgreSQL. Создайте базу и пользователя PostgreSQL либо измените строку подключения.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

Скопируйте `.env.example` в `.env`, задайте `DATABASE_URL` и `SECRET_KEY`, затем:

```bash
flask --app run.py init-db
flask --app run.py seed-demo
python run.py
```

Сервер разработки будет доступен по адресу http://127.0.0.1:5000.

## Тесты

Тесты используют отдельную SQLite in-memory базу, поэтому не требуют запущенного PostgreSQL:

```bash
pytest -v
```

## REST API

Все ответы API имеют формат JSON, кроме ответов `204 No Content` при удалении.

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/books` | список, поиск, фильтры, сортировка и пагинация |
| POST | `/api/books` | добавить книгу |
| GET | `/api/books/<id>` | получить книгу |
| PUT/PATCH | `/api/books/<id>` | изменить книгу |
| DELETE | `/api/books/<id>` | удалить книгу без истории выдач |
| GET/POST | `/api/authors` | список / добавить автора |
| GET/PUT/PATCH/DELETE | `/api/authors/<id>` | операции с автором |
| GET/POST | `/api/readers` | список / зарегистрировать читателя |
| GET/PUT/PATCH/DELETE | `/api/readers/<id>` | операции с читателем |
| GET/POST | `/api/loans` | журнал / оформить выдачу |
| GET | `/api/loans/<id>` | получить запись о выдаче |
| POST | `/api/loans/<id>/return` | зарегистрировать возврат |
| DELETE | `/api/loans/<id>` | удалить запись после возврата |

### Примеры запросов

Получить книги, содержащие «Пушкин» в названии/авторе/издательстве, только доступные, отсортировать по году:

```http
GET /api/books?search=Пушкин&available_only=true&sort=year&page=1&page_size=10
```

Создать книгу:

```json
{
  "title": "Новая книга",
  "isbn": "9781234567897",
  "genre": "Роман",
  "publisher": "Учебное издательство",
  "publication_year": 2024,
  "total_copies": 3,
  "author_ids": [1]
}
```

Оформить выдачу:

```json
{
  "book_id": 1,
  "reader_id": 1,
  "due_date": "2026-12-06"
}
```

Вернуть книгу:

```http
POST /api/loans/1/return
```

## Структура проекта

```text
lab15_library/
├── app/
│   ├── models/          # ORM-модели и связи
│   ├── repositories/    # запросы SQLAlchemy
│   ├── services/        # бизнес-логика и проверки
│   ├── routes/          # HTML и REST API
│   ├── templates/       # Jinja2-шаблоны
│   ├── static/          # CSS и JavaScript
│   ├── config.py
│   ├── database.py
│   └── extensions.py
├── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── run.py
└── README.md
```

> Данные для демонстрации вымышленные. Строка подключения и секретный ключ в `.env` не должны попадать в Git.
