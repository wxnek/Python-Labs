import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from library_app.api import auth, authors, books, loans, readers
from library_app.config import settings
from library_app.errors import LibraryError
from library_app.schemas import HealthOut

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("library_api")

app = FastAPI(
    title=settings.app_name,
    description="REST API для учёта читателей, книжного фонда, авторов и выдач книг.",
    version="1.0.0",
    docs_url="/swagger",
    redoc_url="/redoc",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
        duration_ms = (time.perf_counter() - started) * 1000
        logger.info("%s %s status=%s duration_ms=%.2f", request.method, request.url.path, response.status_code, duration_ms)
        return response
    except Exception:
        logger.exception("Unhandled error while processing %s %s", request.method, request.url.path)
        raise


@app.exception_handler(LibraryError)
async def library_error_handler(_request: Request, exc: LibraryError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.error_code, "message": exc.message},
    )


@app.get("/health", response_model=HealthOut, tags=["System"])
def health_check():
    return HealthOut()


app.include_router(auth.router)
app.include_router(readers.router)
app.include_router(authors.router)
app.include_router(books.router)
app.include_router(loans.router)
