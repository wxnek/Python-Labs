"""REST endpoints каталога книг."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from app.cache import NoOpCache
from app.dependencies import get_book_service, get_session_factory
from app.repositories.book_repository import BookRepository
from app.services.book_service import BookService
from app.schemas.book import (
    BookCreate,
    BookPage,
    BookResponse,
    BookSortField,
    BookStatistics,
    BookUpdate,
    SortOrder,
)

router = APIRouter(prefix="/books", tags=["Книги"])
ServiceDep = Annotated[BookService, Depends(get_book_service)]
BookId = Annotated[int, Path(ge=1, description="Идентификатор книги")]


def make_page(items: list, total: int, limit: int, offset: int) -> BookPage:
    return BookPage(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "",
    response_model=BookResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить книгу",
    description="Создаёт книгу в каталоге. ISBN должен быть уникальным.",
    responses={409: {"description": "Книга с таким ISBN уже существует"}},
)
def create_book(payload: BookCreate, service: ServiceDep) -> BookResponse:
    return service.create_book(payload.model_dump())


@router.get(
    "/search",
    response_model=BookPage,
    summary="Поиск книг",
    description="Ищет совпадения в названии, авторе, жанре, издательстве и ISBN.",
)
def search_books(
    service: ServiceDep,
    q: Annotated[str, Query(min_length=2, max_length=100, description="Поисковая строка")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BookPage:
    items, total = service.search_books(q, limit=limit, offset=offset)
    return make_page(items, total, limit, offset)


def _search_in_worker(
    session_factory: sessionmaker[Session], query: str, limit: int, offset: int
):
    """Открывает и закрывает Session внутри одного рабочего потока."""
    with session_factory() as session:
        service = BookService(BookRepository(session), NoOpCache())
        return service.search_books(query, limit=limit, offset=offset)


@router.get(
    "/async-search",
    response_model=BookPage,
    summary="Асинхронный поиск книг",
    description=(
        "Асинхронный endpoint. Синхронное обращение к SQLAlchemy выполняется "
        "в рабочем потоке через run_in_threadpool, не блокируя event loop."
    ),
)
async def async_search_books(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    q: Annotated[str, Query(min_length=2, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BookPage:
    items, total = await run_in_threadpool(_search_in_worker, session_factory, q, limit, offset)
    return make_page(items, total, limit, offset)


@router.get(
    "/statistics",
    response_model=BookStatistics,
    summary="Статистика каталога",
    description="Возвращает количество книг, средний рейтинг и распределение по жанрам.",
)
def get_statistics(service: ServiceDep) -> BookStatistics:
    return service.get_statistics()


@router.get(
    "",
    response_model=BookPage,
    summary="Получить список книг",
    description="Поддерживает фильтрацию, сортировку и пагинацию.",
)
def list_books(
    service: ServiceDep,
    genre: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
    author: Annotated[str | None, Query(min_length=2, max_length=150)] = None,
    year: Annotated[int | None, Query(ge=1450, le=2100, description="Точный год издания")] = None,
    min_year: Annotated[int | None, Query(ge=1450, le=2100)] = None,
    max_year: Annotated[int | None, Query(ge=1450, le=2100)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    sort_by: BookSortField = "title",
    order: SortOrder = "asc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BookPage:
    if min_year is not None and max_year is not None and min_year > max_year:
        raise HTTPException(status_code=400, detail="min_year не может быть больше max_year")
    items, total = service.list_books(
        genre=genre,
        author=author,
        publication_year=year,
        min_year=min_year,
        max_year=max_year,
        min_rating=min_rating,
        sort_by=sort_by,
        order=order,
        limit=limit,
        offset=offset,
    )
    return make_page(items, total, limit, offset)


@router.get(
    "/{book_id}",
    response_model=BookResponse,
    summary="Получить книгу по ID",
    description="Возвращает книгу по идентификатору. При включённом Redis используется Cache-Aside.",
)
def get_book(book_id: BookId, service: ServiceDep) -> BookResponse:
    return service.get_book(book_id)


@router.put(
    "/{book_id}",
    response_model=BookResponse,
    summary="Полностью изменить книгу",
    description="Заменяет все поля книги переданными значениями.",
)
def replace_book(book_id: BookId, payload: BookCreate, service: ServiceDep) -> BookResponse:
    return service.update_book(book_id, payload.model_dump())


@router.patch(
    "/{book_id}",
    response_model=BookResponse,
    summary="Частично изменить книгу",
    description="Изменяет только переданные поля; остальные значения сохраняются.",
)
def patch_book(book_id: BookId, payload: BookUpdate, service: ServiceDep) -> BookResponse:
    return service.update_book(book_id, payload.model_dump(exclude_unset=True))


@router.delete(
    "/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить книгу",
    responses={404: {"description": "Книга не найдена"}},
)
def delete_book(book_id: BookId, service: ServiceDep) -> Response:
    service.delete_book(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
