"""Versioned library REST endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from library_app.api.dependencies import get_db
from library_app.schemas import (
    AuthorCreate,
    AuthorRead,
    BookCreate,
    BookRead,
    BookUpdate,
    LoanCreate,
    LoanRead,
    ReaderCreate,
    ReaderRead,
)
from library_app.services.library_service import LibraryService

router = APIRouter(prefix="/api/v1")
DbSession = Annotated[Session, Depends(get_db)]


def service_for(db: Session) -> LibraryService:
    return LibraryService(db)


@router.post("/authors", response_model=AuthorRead, status_code=status.HTTP_201_CREATED)
def create_author(data: AuthorCreate, db: DbSession) -> AuthorRead:
    return service_for(db).create_author(data)


@router.get("/authors", response_model=list[AuthorRead])
def list_authors(db: DbSession) -> list[AuthorRead]:
    return service_for(db).list_authors()


@router.post("/readers", response_model=ReaderRead, status_code=status.HTTP_201_CREATED)
def create_reader(data: ReaderCreate, db: DbSession) -> ReaderRead:
    return service_for(db).create_reader(data)


@router.get("/readers", response_model=list[ReaderRead])
def list_readers(db: DbSession) -> list[ReaderRead]:
    return service_for(db).list_readers()


@router.get("/readers/{reader_id}", response_model=ReaderRead)
def get_reader(reader_id: int, db: DbSession) -> ReaderRead:
    return service_for(db).get_reader(reader_id)


@router.get("/readers/{reader_id}/loans", response_model=list[LoanRead])
def list_reader_loans(reader_id: int, db: DbSession) -> list[LoanRead]:
    return service_for(db).list_reader_loans(reader_id)


@router.post("/books", response_model=BookRead, status_code=status.HTTP_201_CREATED)
def create_book(data: BookCreate, db: DbSession) -> BookRead:
    return service_for(db).create_book(data)


@router.get("/books", response_model=list[BookRead])
def list_books(
    db: DbSession,
    q: str | None = Query(default=None, max_length=120),
    available_only: bool = False,
    author_id: int | None = Query(default=None, gt=0),
    sort_by: Literal["title", "year"] = "title",
    sort_order: Literal["asc", "desc"] = "asc",
) -> list[BookRead]:
    return service_for(db).list_books(
        query=q,
        available_only=available_only,
        author_id=author_id,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/books/{book_id}", response_model=BookRead)
def get_book(book_id: int, db: DbSession) -> BookRead:
    return service_for(db).get_book(book_id)


@router.patch("/books/{book_id}", response_model=BookRead)
def update_book(book_id: int, data: BookUpdate, db: DbSession) -> BookRead:
    return service_for(db).update_book(book_id, data)


@router.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: int, db: DbSession) -> Response:
    service_for(db).delete_book(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/loans", response_model=LoanRead, status_code=status.HTTP_201_CREATED)
def create_loan(data: LoanCreate, db: DbSession) -> LoanRead:
    return service_for(db).create_loan(data)


@router.post("/loans/{loan_id}/return", response_model=LoanRead)
def return_loan(loan_id: int, db: DbSession) -> LoanRead:
    return service_for(db).return_loan(loan_id)
