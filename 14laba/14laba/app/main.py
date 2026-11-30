"""Точка входа FastAPI-приложения."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.cache import RedisCache
from app.core.config import settings
from app.database import create_schema
from app.repositories.book_repository import DuplicateISBNError
from app.routers.books import router as books_router
from app.services.book_service import BookNotFoundError

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("library_api")


def create_app(*, initialize_database: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if initialize_database:
            create_schema()
        application.state.cache = RedisCache()
        logger.info("Приложение запущено; окружение=%s", settings.app_env)
        try:
            yield
        finally:
            application.state.cache.close()
            logger.info("Приложение остановлено")

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "REST API учебной библиотеки. Каталог книг, поиск, фильтрация, "
            "сортировка, пагинация и статистика."
        ),
        openapi_tags=[{"name": "Книги", "description": "Операции с каталогом книг"}],
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    application.include_router(books_router)

    @application.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.exception("HTTP %s %s завершился внутренней ошибкой за %.2f мс", request.method, request.url.path, elapsed_ms)
            raise
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "HTTP %s %s -> %s (%.2f мс)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    @application.get("/", tags=["Служебные"], summary="Информация об API")
    async def root() -> dict[str, str]:
        return {"name": settings.app_name, "docs": "/docs", "redoc": "/redoc"}

    @application.get("/health", tags=["Служебные"], summary="Проверка доступности API")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.exception_handler(BookNotFoundError)
    async def book_not_found_handler(request: Request, exc: BookNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "Книга не найдена"})

    @application.exception_handler(DuplicateISBNError)
    async def duplicate_isbn_handler(request: Request, exc: DuplicateISBNError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Книга с таким ISBN уже существует"})

    @application.exception_handler(SQLAlchemyError)
    async def database_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("Ошибка базы данных при обработке %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=503,
            content={"detail": "База данных временно недоступна. Повторите запрос позже."},
        )

    return application


app = create_app()
