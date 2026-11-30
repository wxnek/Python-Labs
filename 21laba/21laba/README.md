# Система управления библиотекой — лабораторная работа №21, вариант 2

REST API для учёта читателей, авторов, книг и выдач. Основной сценарий: читатель регистрируется, просматривает каталог, получает доступный экземпляр книги и возвращает его; библиотекарь управляет книжным фондом и просматривает выдачи.

## Технологии

- Python 3.11+; FastAPI и Pydantic;
- PostgreSQL 16; SQLAlchemy 2.x ORM;
- Argon2 для хеширования паролей; JWT (HS256) для авторизации;
- pytest, httpx, pytest-cov;
- Docker, Docker Compose, GitHub Actions.

## Архитектура

```text
Client / Swagger
       | HTTP + JWT
       v
     FastAPI (api)
       |
       v
    Services  ---- бизнес-правила и транзакции
       |
       v
  Repositories ---- SQLAlchemy ORM
       |
       v
    PostgreSQL
```

Сущности: `Reader`, `Book`, `Author`, `Loan`. Между `Book` и `Author` реализована связь many-to-many через `book_authors`; между `Reader` и `Loan`, а также `Book` и `Loan` — one-to-many. Количество доступных экземпляров хранится в `Book.available_copies` и изменяется в одной транзакции с созданием/возвратом `Loan`.

## Основные бизнес-правила

1. Выдача возможна только активному читателю и при наличии свободного экземпляра.
2. Один читатель не может иметь две одновременные активные выдачи одного и того же названия.
3. Повторный возврат запрещён; при возврате экземпляр возвращается в доступный фонд.
4. Нельзя уменьшить фонд ниже количества уже выданных экземпляров.
5. Нельзя удалить книгу, по которой уже существует история выдач.

## Структура

```text
lab21_library/
├── src/library_app/
│   ├── api/                # HTTP endpoints
│   ├── repositories/       # ORM-запросы
│   ├── services/           # бизнес-логика
│   ├── config.py           # настройки из окружения
│   ├── database.py         # Engine, Session, Base
│   ├── models.py           # ORM-модели и связи
│   ├── schemas.py          # Pydantic-схемы
│   ├── security.py         # Argon2 и JWT
│   ├── dependencies.py     # авторизация и роли
│   ├── main.py             # приложение FastAPI
│   ├── init_db.py          # создание таблиц
│   └── seed_librarian.py   # создание/обновление библиотекаря
├── tests/                  # автоматические тесты
├── Dockerfile
├── docker-compose.yml
├── requirements*.txt
└── .github/workflows/ci.yml
```

## Запуск через Docker (рекомендуется)

1. Установить Docker и Docker Compose.
2. Скопировать `.env.example` в `.env`.
3. Заменить `SECRET_KEY` на случайную строку, задать надёжный `POSTGRES_PASSWORD` и указать `LIBRARIAN_EMAIL`, `LIBRARIAN_PASSWORD` (не менее 12 символов).
4. Запустить контейнеры:

```bash
docker compose up --build -d
```

5. Создать учётную запись библиотекаря:

```bash
docker compose exec api python -m library_app.seed_librarian
```

6. Открыть Swagger: http://localhost:8000/swagger. Проверка состояния: http://localhost:8000/health.

Остановить приложение: `docker compose down`. Чтобы удалить и данные БД, используется `docker compose down -v` (это действие удаляет том PostgreSQL).

## Локальный запуск без Docker

Нужен работающий PostgreSQL. Создать виртуальное окружение, установить `requirements-dev.txt`, скопировать `.env.example` в `.env` и указать `DATABASE_URL` с `localhost` вместо `db`. Затем выполнить:

```bash
# Linux/macOS
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export PYTHONPATH=src

# Windows PowerShell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Создание таблиц и запуск API
python -m library_app.init_db
python -m library_app.seed_librarian
uvicorn library_app.main:app --reload
```

Перед локальным запуском задайте `PYTHONPATH=src` (Windows PowerShell: `$env:PYTHONPATH="src"`).

## Авторизация и роли

- `POST /auth/register` — регистрация читателя. Самостоятельно назначить себе роль библиотекаря нельзя.
- `POST /auth/login` — вход по OAuth2 form fields `username` (email) и `password`; возвращает Bearer JWT.
- Для операций библиотекаря в Swagger нажать **Authorize** и вставить email в `username`, пароль; после входа токен применяется автоматически.
- Администраторская учётная запись создаётся командой `seed_librarian.py` из переменных окружения.

## Сквозной демонстрационный сценарий

1. Через `POST /auth/register` зарегистрировать читателя.
2. В терминале выполнить `docker compose exec api python -m library_app.seed_librarian`, чтобы подготовить библиотекаря.
3. В Swagger нажать **Authorize** и войти библиотекарем (email и пароль из `.env`).
4. Создать автора через `POST /authors`, затем книгу через `POST /books`, передав полученный `author_id`, ISBN и число экземпляров.
5. Выйти из Authorize и войти читателем через `POST /auth/login` либо повторно нажать Authorize с email/паролем читателя.
6. Найти книгу через `GET /books`, получить её карточку через `GET /books/{id}` и выполнить `POST /loans` с `book_id`.
7. Проверить, что `available_copies` уменьшилось на единицу и новая выдача появилась в `GET /loans`.
8. Выполнить `POST /loans/{id}/return`; проверить статус `returned` и восстановление свободного экземпляра.
9. Повторить выдачу при нулевом остатке или попробовать вернуть чужую выдачу — API должен вернуть контролируемую ошибку.

## API

| Метод | Endpoint | Назначение | Доступ |
|---|---|---|---|
| GET | `/health` | Проверка работоспособности | публичный |
| POST | `/auth/register` | Регистрация читателя | публичный |
| POST | `/auth/login` | Получение JWT | публичный |
| GET | `/auth/me`, `/readers/me` | Текущий профиль | авторизованный |
| GET | `/readers` | Список читателей | библиотекарь |
| GET/POST | `/authors` | Список / создание автора | чтение публичное, создание — библиотекарь |
| GET | `/authors/{id}/books` | Книги автора | публичный |
| GET/POST | `/books` | Каталог / добавление книги | чтение публичное, создание — библиотекарь |
| GET/PATCH/DELETE | `/books/{id}` | Карточка / изменение / удаление книги | чтение публичное, изменение — библиотекарь |
| GET/POST | `/loans` | Список выдач / выдача книги | авторизованный |
| GET | `/loans/{id}` | Информация о выдаче | владелец или библиотекарь |
| POST | `/loans/{id}/return` | Возврат книги | владелец или библиотекарь |

Фильтры каталога: `q`, `author_id`, `available_only`, `year_from`, `year_to`; сортировка: `sort_by=title|year|created_at`, `direction=asc|desc`; постраничная выборка: `limit`, `offset`. Можно сочетать несколько фильтров в одном запросе.

## Тесты

Тесты используют отдельную SQLite in-memory БД и не требуют установленного PostgreSQL. Схема и CRUD реализованы теми же ORM-моделями; в Docker рабочая БД — PostgreSQL.

```bash
pytest
pytest --cov=library_app --cov-report=term-missing
ruff check src tests
```

На подготовленной среде проверено: **51 тест пройден**, общее покрытие — **88%**.

## CI

GitHub Actions запускает установку зависимостей, Ruff, pytest, проверку покрытия с порогом 70% и сборку Docker image при каждом push/pull request в `main` или `master`. Архив содержит локальный Git-репозиторий с начальным коммитом. Для публикации проекта в собственном GitHub-репозитории выполните `git remote add origin <URL>` и `git push -u origin main`.

## Ограничения учебной версии

- Для создания схемы используется `Base.metadata.create_all`; для промышленной эксплуатации следует добавить Alembic и управлять изменениями через миграции.
- Книга и автор после появления истории выдач не удаляются, чтобы не разрушать исторические данные.
- Платёжные и почтовые интеграции не входят в предметную область варианта.
