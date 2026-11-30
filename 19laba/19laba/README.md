# Лабораторная работа №19 — библиотека (вариант 2)

Учебная микросервисная система библиотеки. Реализованы отдельные сервисы читателей, книг и выдачи книг, API Gateway, собственная PostgreSQL-база данных для каждого сервиса и асинхронное событие через RabbitMQ.

## Архитектура

- **Readers Service** (`:8001`) — читатели и уведомления о событиях выдачи/возврата.
- **Books Service** (`:8002`) — каталог, поиск, фильтрация, сортировка, учёт доступных экземпляров.
- **Loans Service** (`:8003`) — выдача и возврат, проверка читателя, обращение к Books Service для резервирования экземпляра.
- **API Gateway** (`:8000`) — единая точка входа, маршрутизация и агрегированная проверка состояния.
- **RabbitMQ** — очередь `library.loan_events`; Loans Service публикует `LoanIssued`/`LoanReturned`, Readers Service получает событие и сохраняет уведомление в своей БД.

Межсервисные HTTP-вызовы в Loans Service используют ограниченный Retry и Circuit Breaker. При ошибке сохранения новой выдачи выполняется компенсирующий вызов возврата экземпляра в каталог.

## Запуск

Нужны Docker Engine и Docker Compose. Перед запуском скопировать `.env.example` в `.env` и задать собственные пароли PostgreSQL и RabbitMQ. Файл `.env` исключён из Git.

```bash
# Windows PowerShell
Copy-Item .env.example .env
# Linux / macOS: cp .env.example .env

docker compose up --build
```

После запуска:

- API Gateway: http://localhost:8000
- Swagger UI шлюза: http://localhost:8000/docs
- Swagger Readers Service: http://localhost:8001/docs
- Swagger Books Service: http://localhost:8002/docs
- Swagger Loans Service: http://localhost:8003/docs
- RabbitMQ Management: http://localhost:15672 (логин и пароль задаются в `.env`).

Проверка состояния системы: `GET http://localhost:8000/health`.

Остановка:

```bash
docker compose down
```

Удаление сохранённых данных БД:

```bash
docker compose down -v
```

## Основные REST-маршруты

Все маршруты доступны через Gateway на `http://localhost:8000`; префикс сервиса сохраняется при проксировании. Также каждый сервис имеет собственный Swagger UI на опубликованном порту.

**Readers Service**

- `POST /readers`, `GET /readers`, `GET /readers/{id}`, `PUT /readers/{id}`, `DELETE /readers/{id}`;
- `GET /readers/notifications?reader_id=...` — уведомления, полученные из RabbitMQ.

**Books Service**

- `POST /books`, `GET /books`, `GET /books/{id}`, `PUT /books/{id}`, `DELETE /books/{id}`;
- `GET /books/{id}/availability` — доступность экземпляров;
- `POST /books/{id}/reserve` и `POST /books/{id}/release` — резервирование и освобождение экземпляра.

Для списка книг доступны параметры `search`, `genre`, `available_only`, `sort_by` (`title`, `published_year`, `rating`) и `descending`.

**Loans Service**

- `POST /loans`, `GET /loans`, `GET /loans/{id}`, `DELETE /loans/{id}`;
- `POST /loans/{id}/return` — регистрация возврата;
- параметры списка: `reader_id`, `book_id`, `status` (`ACTIVE` или `RETURNED`), `overdue_only`.

## Основной сценарий

1. Через `POST /readers` зарегистрировать читателя.
2. Через `POST /books` добавить книгу и число экземпляров.
3. Через `POST /loans` с `reader_id`, `book_id` и (необязательно) `due_date` оформить выдачу.
4. Loans Service проверит читателя, попросит Books Service атомарно зарезервировать экземпляр, сохранит выдачу и отправит `LoanIssued` в RabbitMQ.
5. Readers Service получит событие и создаст уведомление. Его можно посмотреть через `GET /readers/notifications?reader_id=...`.
6. Для возврата вызвать `POST /loans/{loan_id}/return`; Books Service увеличит доступный остаток, а Readers Service получит `LoanReturned`.

Все запросы к сервисам выполняются через Gateway, например `POST /readers`, `POST /books`, `POST /loans`.

## Примеры запросов

Создать читателя:

```json
{
  "full_name": "Иван Петров",
  "email": "ivan@example.com",
  "phone": "+7-900-111-22-33"
}
```

Добавить книгу:

```json
{
  "title": "Чистый код",
  "author": "Роберт Мартин",
  "genre": "Программирование",
  "published_year": 2008,
  "isbn": "9780132350884",
  "publisher": "Prentice Hall",
  "total_copies": 3,
  "rating": 4.8
}
```

Оформить выдачу:

```json
{
  "reader_id": 1,
  "book_id": 1,
  "due_date": "2026-12-06"
}
```

## Тестирование

Установить зависимости из корневого `requirements.txt` (или `requirements-dev.txt`) и выполнить тесты:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

Тесты используют SQLite in-memory и не требуют работающих PostgreSQL и RabbitMQ. Проверяются CRUD-операции сервисов, обработка ошибок, резервирование и возврат экземпляров, события, межсервисный сценарий, API Gateway, Retry и Circuit Breaker. В текущем наборе — 42 автоматических теста.

## Переменные окружения

Пример переменных находится в `.env.example`. Пароли и URL подключения в реальном окружении следует задавать через переменные окружения или файл `.env`, не добавляя его в систему контроля версий.
