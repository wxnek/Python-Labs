"""FastAPI application factory and process entry point."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from library_app.api.dependencies import get_db
from library_app.api.routes import router
from library_app.config import Settings
from library_app.database import Base, build_engine
from library_app.errors import BusinessRuleError, ConflictError, NotFoundError

logger = logging.getLogger(__name__)


def create_app(
    database_url: str | None = None,
    *,
    reset_schema: bool = False,
) -> FastAPI:
    """Create an app. DB connections are opened only when the app starts."""
    settings = Settings.from_env()
    resolved_database_url = database_url or settings.sqlalchemy_url()
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = build_engine(resolved_database_url)
        if reset_schema:
            Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        application.state.engine = engine
        application.state.session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )
        logger.info("library_application_started database_driver=%s", engine.dialect.name)
        try:
            yield
        finally:
            engine.dispose()
            logger.info("library_application_stopped")

    application = FastAPI(
        title="Library Management API",
        description=(
            "Laboratory Work 20, variant 2: a containerized library application "
            "with readers, books, authors and borrowing records."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.session_factory = None
    application.include_router(router)

    @application.middleware("http")
    async def log_http_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "http_request method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    @application.exception_handler(NotFoundError)
    async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "NOT_FOUND", "message": str(exc)},
        )

    @application.exception_handler(ConflictError)
    async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "CONFLICT", "message": str(exc)},
        )

    @application.exception_handler(BusinessRuleError)
    async def business_rule_handler(_: Request, exc: BusinessRuleError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": "BUSINESS_RULE_VIOLATION", "message": str(exc)},
        )

    @application.get("/health", tags=["operations"])
    def health_check(db=Depends(get_db)) -> dict[str, str]:
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            logger.exception("database_health_check_failed")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database is unavailable",
            ) from exc
        return {"status": "healthy", "database": "ok"}

    @application.get("/", tags=["operations"])
    def root() -> dict[str, str]:
        return {"service": "library-management-api", "docs": "/docs", "health": "/health"}

    return application


app = create_app()
