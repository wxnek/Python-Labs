from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from library_app.database import get_db
from library_app.dependencies import get_current_reader
from library_app.errors import NotFoundError
from library_app.models import Reader
from library_app.repositories.loans import LoanRepository
from library_app.schemas import LoanCreate, LoanOut
from library_app.services.loans import LoanService

router = APIRouter(prefix="/loans", tags=["Loans"])


@router.post("", response_model=LoanOut, status_code=status.HTTP_201_CREATED)
def issue_book(payload: LoanCreate, reader: Reader = Depends(get_current_reader), db: Session = Depends(get_db)):
    return LoanService.issue_book(db, reader, book_id=payload.book_id, loan_days=payload.loan_days)


@router.get("", response_model=list[LoanOut])
def list_loans(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(active|returned)$"),
    reader_id: int | None = Query(default=None, gt=0),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: Reader = Depends(get_current_reader), db: Session = Depends(get_db),
):
    if actor.role == "librarian":
        target_reader_id = reader_id
        if target_reader_id is None:
            from library_app.models import Loan
            stmt = select(Loan).options(joinedload(Loan.book)).order_by(Loan.loaned_at.desc(), Loan.id.desc())
            if status_filter:
                stmt = stmt.where(Loan.status == status_filter)
            return list(db.scalars(stmt.offset(offset).limit(limit)).all())
    else:
        if reader_id is not None and reader_id != actor.id:
            from library_app.errors import ForbiddenError
            raise ForbiddenError("Читатель может просматривать только собственные выдачи")
        target_reader_id = actor.id
    if target_reader_id is None:
        return []
    return LoanRepository.list_for_reader(db, target_reader_id, status_filter, limit, offset)


@router.get("/{loan_id}", response_model=LoanOut)
def get_loan(loan_id: int, actor: Reader = Depends(get_current_reader), db: Session = Depends(get_db)):
    loan = LoanRepository.get_by_id(db, loan_id)
    if loan is None:
        raise NotFoundError(f"Выдача с id={loan_id} не найдена")
    if actor.role != "librarian" and loan.reader_id != actor.id:
        from library_app.errors import ForbiddenError
        raise ForbiddenError("Нельзя просматривать выдачу другого читателя")
    return loan


@router.post("/{loan_id}/return", response_model=LoanOut)
def return_book(loan_id: int, actor: Reader = Depends(get_current_reader), db: Session = Depends(get_db)):
    return LoanService.return_book(db, loan_id, actor)
