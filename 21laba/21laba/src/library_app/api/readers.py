from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from library_app.database import get_db
from library_app.dependencies import get_current_reader, require_roles
from library_app.models import Reader
from library_app.repositories.readers import ReaderRepository
from library_app.schemas import ReaderOut

router = APIRouter(prefix="/readers", tags=["Readers"])


@router.get("/me", response_model=ReaderOut)
def get_me(reader: Reader = Depends(get_current_reader)):
    return reader


@router.get("", response_model=list[ReaderOut])
def list_readers(
    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0),
    _librarian: Reader = Depends(require_roles("librarian")), db: Session = Depends(get_db),
):
    return ReaderRepository.list(db, limit=limit, offset=offset)
