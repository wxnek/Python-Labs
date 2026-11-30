from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from library_app.database import get_db
from library_app.dependencies import require_roles
from library_app.models import Reader
from library_app.repositories.books import BookRepository
from library_app.schemas import BookCreate, BookOut, BookUpdate
from library_app.services.catalog import CatalogService

router = APIRouter(prefix="/books", tags=["Books"])


@router.post("", response_model=BookOut, status_code=status.HTTP_201_CREATED)
def create_book(payload: BookCreate, _librarian: Reader = Depends(require_roles("librarian")), db: Session = Depends(get_db)):
    return CatalogService.create_book(db, **payload.model_dump())


@router.get("", response_model=list[BookOut])
def list_books(
    q: str | None = Query(default=None, max_length=240),
    author_id: int | None = Query(default=None, gt=0),
    available_only: bool = False,
    year_from: int | None = Query(default=None, ge=1450, le=2100),
    year_to: int | None = Query(default=None, ge=1450, le=2100),
    sort_by: str = Query(default="title", pattern="^(title|year|created_at)$"),
    direction: str = Query(default="asc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if year_from is not None and year_to is not None and year_from > year_to:
        from library_app.errors import BusinessRuleError
        raise BusinessRuleError("year_from не может быть больше year_to")
    return BookRepository.list(
        db, query=q, author_id=author_id, available_only=available_only,
        year_from=year_from, year_to=year_to, sort_by=sort_by, direction=direction,
        limit=limit, offset=offset,
    )


@router.get("/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = BookRepository.get_by_id(db, book_id)
    if book is None:
        from library_app.errors import NotFoundError
        raise NotFoundError(f"Книга с id={book_id} не найдена")
    return book


@router.patch("/{book_id}", response_model=BookOut)
def update_book(book_id: int, payload: BookUpdate, _librarian: Reader = Depends(require_roles("librarian")), db: Session = Depends(get_db)):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        from library_app.errors import BusinessRuleError
        raise BusinessRuleError("Не переданы поля для изменения")
    return CatalogService.update_book(db, book_id, changes)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: int, _librarian: Reader = Depends(require_roles("librarian")), db: Session = Depends(get_db)):
    CatalogService.delete_book(db, book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
