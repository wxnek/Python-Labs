from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from library_app.database import get_db
from library_app.dependencies import require_roles
from library_app.models import Reader
from library_app.repositories.authors import AuthorRepository
from library_app.repositories.books import BookRepository
from library_app.schemas import AuthorCreate, AuthorOut, BookOut
from library_app.services.catalog import CatalogService

router = APIRouter(prefix="/authors", tags=["Authors"])


@router.post("", response_model=AuthorOut, status_code=status.HTTP_201_CREATED)
def create_author(payload: AuthorCreate, _librarian: Reader = Depends(require_roles("librarian")), db: Session = Depends(get_db)):
    return CatalogService.create_author(db, name=payload.name, biography=payload.biography)


@router.get("", response_model=list[AuthorOut])
def list_authors(q: str | None = Query(default=None, max_length=160), db: Session = Depends(get_db)):
    return AuthorRepository.list(db, q)


@router.get("/{author_id}", response_model=AuthorOut)
def get_author(author_id: int, db: Session = Depends(get_db)):
    return CatalogService.get_author(db, author_id)


@router.get("/{author_id}/books", response_model=list[BookOut])
def list_author_books(author_id: int, db: Session = Depends(get_db)):
    CatalogService.get_author(db, author_id)
    return BookRepository.list(db, author_id=author_id)
