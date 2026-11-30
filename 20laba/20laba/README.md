# Library Management API — Laboratory Work 20, Variant 2

Контейнеризованное Python-приложение для управления библиотекой. Проект демонстрирует запуск FastAPI и PostgreSQL в отдельных контейнерах, проверку готовности базы данных, постоянное хранение данных, журналирование, автоматические тесты и CI pipeline.

## 1. Реализованная предметная область

В приложении используются четыре сущности:

- **Reader** — зарегистрированный читатель;
- **Author** — автор книги;
- **Book** — книга и количество её физических экземпляров;
- **Loan** — запись о выдаче книги и её возврате.

Связи между таблицами:

- один автор может быть связан со многими книгами, одна книга может иметь нескольких авторов (many-to-many);
- один читатель может иметь много записей о выдаче (one-to-many);
- одна книга может иметь много записей о выдаче за всё время (one-to-many).

Выдача книги выполняется транзакционно: приложение проверяет читателя и книгу, атомарно уменьшает число доступных экземпляров и создаёт запись `Loan`. При возврате в той же транзакции фиксируется дата возврата и увеличивается количество доступных экземпляров. Нельзя выдать книгу неактивному читателю, выдать больше экземпляров, чем доступно, или повторно выдать ту же книгу одному читателю до возврата.

## 2. Технологии

- Python 3.12;
- FastAPI и Uvicorn;
- SQLAlchemy 2.x ORM;
- PostgreSQL 16;
- psycopg 3;
- Docker и Docker Compose;
- pytest, pytest-cov и Ruff;
- GitHub Actions.

## 3. Структура проекта

```text
lab20_library/
├── .github/
│   └── workflows/
│       └── ci.yml
├── src/
│   └── library_app/
│       ├── api/
│       │   ├── dependencies.py
│       │   └── routes.py
│       ├── models/
│       │   └── entities.py
│       ├── repositories/
│       │   └── library_repository.py
│       ├── services/
│       │   └── library_service.py
│       ├── config.py
│       ├── database.py
│       ├── errors.py
│       ├── main.py
│       └── schemas.py
├── tests/
│   ├── conftest.py
│   └── test_library_api.py
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── pytest.ini
├── README.md
├── requirements-dev.txt
└── requirements.txt
```

## 4. Запуск через Docker Compose

Требуется установленный Docker Engine с Docker Compose v2.

1. Перейдите в каталог проекта.
2. Создайте локальный файл конфигурации:

   ```bash
   cp .env.example .env
   ```

3. При необходимости измените пароль PostgreSQL и внешние порты в `.env`.
4. Соберите образ и запустите сервисы:

   ```bash
   docker compose up --build -d
   ```

5. Проверьте состояние контейнеров:

   ```bash
   docker compose ps
   ```

6. Проверьте ответ приложения:

   ```bash
   curl http://localhost:8000/health
   ```

   Ожидаемый ответ:

   ```json
   {
     "status": "healthy",
     "database": "ok"
   }
   ```

7. Откройте интерактивную документацию API: <http://localhost:8000/docs>.

Для просмотра логов:

```bash
docker compose logs -f app
docker compose logs -f db
```

Остановка контейнеров без удаления данных:

```bash
docker compose down
```

Повторный запуск:

```bash
docker compose up -d
```

Данные PostgreSQL хранятся в именованном томе `library_postgres_data`. Команда `docker compose down -v` удаляет том и все данные библиотеки — используйте её только при намеренном сбросе базы.

## 5. Конфигурация и секреты

Параметры PostgreSQL передаются через переменные окружения:

| Переменная | Назначение |
|---|---|
| `POSTGRES_DB` | Имя базы данных контейнера PostgreSQL |
| `POSTGRES_USER` | Пользователь PostgreSQL |
| `POSTGRES_PASSWORD` | Пароль PostgreSQL |
| `POSTGRES_PORT` | Порт PostgreSQL на хосте |
| `APP_PORT` | Порт HTTP API на хосте |
| `LOG_LEVEL` | Уровень журналирования приложения |

Внутри Docker Compose приложение подключается к хосту `db`, а не к `localhost`. Имя `db` — DNS-имя сервиса в созданной Compose-сети.

Файл `.env` исключён из Git и Docker build context. В репозитории находится только шаблон `.env.example`. Для CI используются отдельные тестовые учётные данные в конфигурации сервиса PostgreSQL GitHub Actions.

## 6. Docker и эксплуатация

- `Dockerfile` использует официальный `python:3.12-slim` и многоэтапную сборку.
- Runtime-контейнер запускает приложение от непривилегированного пользователя `app`.
- `docker-compose.yml` запускает приложение и PostgreSQL как отдельные сервисы.
- `depends_on: condition: service_healthy` не позволяет приложению стартовать до готовности PostgreSQL.
- При старте SQLAlchemy создаёт отсутствующие таблицы по ORM-моделям (для учебного стенда; отдельные миграции Alembic в задании не требуются).
- `postgres_data` сохраняет данные БД при пересоздании контейнера.
- `library_network` обеспечивает сетевое взаимодействие контейнеров.
- PostgreSQL и приложение имеют собственные healthcheck.
- Логи приложения формируются через стандартный модуль `logging`, включая HTTP-метод, путь, статус и длительность запроса.

## 7. API

Все основные маршруты имеют префикс `/api/v1`.

| Метод | Маршрут | Назначение |
|---|---|---|
| `POST` | `/authors` | Добавить автора |
| `GET` | `/authors` | Получить список авторов |
| `POST` | `/readers` | Зарегистрировать читателя |
| `GET` | `/readers` | Получить список читателей |
| `GET` | `/readers/{reader_id}` | Получить читателя по ID |
| `GET` | `/readers/{reader_id}/loans` | История выдач читателя |
| `POST` | `/books` | Добавить книгу |
| `GET` | `/books` | Список книг, поиск, фильтрация и сортировка |
| `GET` | `/books/{book_id}` | Получить книгу по ID |
| `PATCH` | `/books/{book_id}` | Изменить данные книги |
| `DELETE` | `/books/{book_id}` | Удалить книгу без истории выдач |
| `POST` | `/loans` | Выдать книгу читателю |
| `POST` | `/loans/{loan_id}/return` | Зарегистрировать возврат книги |
| `GET` | `/health` | Проверить приложение и подключение к БД |

Пример регистрации читателя:

```json
{
  "full_name": "Ivan Petrov",
  "email": "ivan@example.com"
}
```

Пример добавления автора и книги:

```json
{
  "full_name": "Jane Austen",
  "biography": "English novelist"
}
```

```json
{
  "title": "Pride and Prejudice",
  "isbn": "9780306406157",
  "published_year": 1813,
  "total_copies": 3,
  "author_ids": [1]
}
```

Пример выдачи:

```json
{
  "reader_id": 1,
  "book_id": 1,
  "due_at": "2030-05-01T12:00:00Z"
}
```

Поиск и фильтрация книг:

```text
GET /api/v1/books?q=pride&available_only=true&sort_by=title&sort_order=asc
GET /api/v1/books?author_id=1&sort_by=year&sort_order=desc
```

## 8. Тестирование

Локальный запуск тестов (нужен Python и зависимости из `requirements-dev.txt`):

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

python -m pip install -r requirements-dev.txt
pytest --cov=library_app --cov-report=term-missing --cov-fail-under=70
```

Если переменная `TEST_DATABASE_URL` не задана, тесты используют отдельную временную SQLite-базу. В GitHub Actions тесты выполняются с PostgreSQL 16, запущенным как сервис CI.

Проверка стиля:

```bash
ruff check src tests
```

## 9. CI pipeline

Workflow находится в `.github/workflows/ci.yml` и запускается при `push` и `pull_request`.

Последовательность:

1. Checkout исходного кода.
2. Установка Python 3.12.
3. Установка зависимостей.
4. Проверка стиля через Ruff.
5. Запуск pytest и измерение покрытия с порогом 70%.
6. После успешных проверок — сборка Docker image.

Для тестового задания GitHub Actions поднимает отдельный PostgreSQL 16 и проверяет его готовность через `pg_isready`. Сборка Docker image не публикует его в registry.

## 10. Полезные команды

```bash
# Собрать образы
docker compose build

# Запустить систему
docker compose up -d

# Состояние и health статусы
docker compose ps

# Логи всех сервисов
docker compose logs

# Остановить сервисы, сохранив базу
docker compose down

# Полностью сбросить стенд вместе с данными (ОСТОРОЖНО)
docker compose down -v
```
