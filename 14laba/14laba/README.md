# Лабораторная работа №14 — REST API библиотеки (вариант 2)

Учебное backend-приложение на FastAPI для управления каталогом книг. Реализованы CRUD, поиск, фильтрация, сортировка, пагинация, статистика, SQLAlchemy, Pydantic, автоматическая OpenAPI-документация и тесты.

## 1. Технологии

- Python 3.11+;
- FastAPI и Uvicorn;
- Pydantic 2;
- SQLAlchemy 2;
- PostgreSQL (основной вариант) или SQLite (локальный упрощённый запуск);
- Redis для кэширования GET `/books/{id}` (необязателен для локального запуска);
- pytest и HTTPX;
- Docker Compose.

## 2. Структура проекта

```text
lab14_library/
├── app/
│   ├── core/config.py
│   ├── models/book.py
│   ├── schemas/book.py
│   ├── repositories/book_repository.py
│   ├── services/book_service.py
│   ├── routers/books.py
│   ├── cache.py
│   ├── database.py
│   ├── dependencies.py
│   ├── seed.py
│   └── main.py
├── tests/
│   ├── conftest.py
│   └── test_api.py
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
└── requirements.txt
```

## 3. Поля книги

| Поле API | Назначение |
|---|---|
| `id` | Первичный ключ |
| `title` | Название книги |
| `author` | Автор |
| `genre` | Жанр |
| `publication_year` | Год издания |
| `isbn` | Уникальный ISBN |
| `publisher` | Издательство |
| `copies_count` | Количество экземпляров |
| `rating` | Рейтинг от 0 до 5 |
| `created_at`, `updated_at` | Даты создания и изменения |

Ограничения целостности заданы как в Pydantic, так и на уровне БД: уникальный ISBN, допустимые диапазоны года и рейтинга, неотрицательное количество экземпляров, обязательные поля.

## 4. Локальный запуск (Windows PowerShell)

Требуется Python 3.11 или новее.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

При необходимости разрешите запуск скриптов PowerShell для текущего пользователя. Скопируйте `.env.example` в `.env`; для простого запуска оставьте SQLite и закомментированный Redis.

```powershell
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

При первом запуске таблица `books` создаётся автоматически. API будет доступно по адресу `http://127.0.0.1:8000`.

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Проверка работоспособности: http://127.0.0.1:8000/health

### Демонстрационные данные

В отдельном терминале с активированным виртуальным окружением выполните:

```powershell
python -m app.seed
```

Скрипт добавляет несколько книг и не создаёт дубликаты по ISBN.

## 5. Запуск через Docker Compose (PostgreSQL + Redis + FastAPI)

1. Скопируйте `.env.example` в `.env`.
2. В `.env` задайте собственный `POSTGRES_PASSWORD` вместо `CHANGE_ME`.
3. В `.env` оставьте переменные `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`.
4. Выполните:

```powershell
docker compose up --build -d
```

Compose поднимает PostgreSQL, Redis и API. Для базы настроен healthcheck; приложение запускается после готовности БД и Redis. Таблица создаётся приложением при старте.

Логи:

```powershell
docker compose logs -f api
```

Остановка:

```powershell
docker compose down
```

Для остановки с удалением данных томов (необратимо): `docker compose down -v`.

## 6. Endpoints

| Метод | URL | Назначение | Успешный код |
|---|---|---|---|
| GET | `/books` | Список, фильтрация, сортировка, пагинация | 200 |
| POST | `/books` | Добавить книгу | 201 |
| GET | `/books/{book_id}` | Получить книгу по ID | 200 |
| PUT | `/books/{book_id}` | Полностью заменить книгу | 200 |
| PATCH | `/books/{book_id}` | Изменить переданные поля | 200 |
| DELETE | `/books/{book_id}` | Удалить книгу | 204 |
| GET | `/books/search?q=...` | Поиск по текстовым полям | 200 |
| GET | `/books/async-search?q=...` | Асинхронный вариант поиска | 200 |
| GET | `/books/statistics` | Количество, средний рейтинг, жанры | 200 |

Служебные endpoints: `GET /` и `GET /health`.

### Примеры параметров списка

```text
GET /books?genre=Фантастика&author=Иванов
GET /books?min_year=1990&max_year=2025&min_rating=4
GET /books?sort_by=rating&order=desc
GET /books?limit=10&offset=20
GET /books?genre=Роман&sort_by=publication_year&order=asc&limit=5
```

Допустимые поля сортировки: `title`, `author`, `publication_year`, `rating`, `genre`. Направление: `asc` или `desc`.

### Пример POST `/books`

```json
{
  "title": "Мастер и Маргарита",
  "author": "Михаил Булгаков",
  "genre": "Роман",
  "publication_year": 1967,
  "isbn": "978-5-17-149311-6",
  "publisher": "АСТ",
  "copies_count": 4,
  "rating": 4.9
}
```

### Пример PATCH `/books/1`

```json
{
  "rating": 5.0,
  "copies_count": 6
}
```

В PATCH остальные поля сохраняются. PUT требует полный набор полей.

## 7. Статистика

`GET /books/statistics` возвращает три показателя, предусмотренные вариантом:

- общее количество книг;
- средний рейтинг;
- распределение книг по жанрам.

Пример ответа:

```json
{
  "total_books": 8,
  "average_rating": 4.7,
  "genre_distribution": [
    {"genre": "Фэнтези", "count": 2},
    {"genre": "Роман", "count": 2}
  ]
}
```

## 8. Кэширование Redis

При заданном `REDIS_URL` чтение `/books/{id}` выполняется по Cache-Aside:

1. Проверка ключа `book:{id}` в Redis.
2. При попадании в кэш возвращаются сохранённые данные.
3. При промахе данные запрашиваются из SQLAlchemy/БД и записываются в Redis.
4. TTL задаётся переменной `CACHE_TTL` (по умолчанию 300 секунд).
5. После PUT, PATCH и DELETE соответствующий ключ удаляется.

Если Redis не настроен или временно недоступен, API продолжает обращаться к БД. Redis не является единственным хранилищем данных.

## 9. Асинхронность

`GET /books/async-search` объявлен через `async def`. Для синхронной операции SQLAlchemy он использует `await run_in_threadpool(...)`: работа с БД выполняется в рабочем потоке и не блокирует event loop. `await` приостанавливает coroutine до завершения операции. Это не ускоряет CPU-bound вычисления; подход полезен для ожидания ввода-вывода.

## 10. Тестирование

Тесты используют отдельную SQLite in-memory базу; рабочая БД не изменяется.

```powershell
pytest -v
```

Проверяются создание, чтение, изменение и удаление книг, ошибки 404/409/422, уникальность ISBN, фильтрация несколькими условиями, сортировка в двух направлениях, пагинация, поиск, статистика, асинхронный endpoint, Cache-Aside и инвалидирование кэша.

## 11. HTTP-коды ошибок

- `404 Not Found` — книга отсутствует;
- `409 Conflict` — ISBN уже занят;
- `422 Unprocessable Entity` — ошибка валидации входных данных или параметров;
- `503 Service Unavailable` — ошибка доступа к базе данных.

Внутренние сведения об исключениях БД пишутся в серверный журнал, а traceback не передаётся клиенту.

## 12. Конфигурация

Настройки берутся из переменных окружения: `DATABASE_URL`, `REDIS_URL`, `CACHE_TTL`, `APP_ENV`, `LOG_LEVEL`. Секреты не следует хранить в исходном коде или коммитить `.env`.
