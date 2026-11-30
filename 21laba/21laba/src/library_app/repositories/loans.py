from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from library_app.models import Loan


class LoanRepository:
    @staticmethod
    def get_by_id(db: Session, loan_id: int, *, lock: bool = False) -> Loan | None:
        stmt = select(Loan).where(Loan.id == loan_id)
        if lock:
            stmt = stmt.with_for_update()
        else:
            stmt = stmt.options(joinedload(Loan.book))
        return db.scalar(stmt)

    @staticmethod
    def has_active_loan(db: Session, reader_id: int, book_id: int) -> bool:
        stmt = select(Loan.id).where(
            Loan.reader_id == reader_id, Loan.book_id == book_id, Loan.status == "active"
        ).limit(1)
        return db.scalar(stmt) is not None

    @staticmethod
    def list_for_reader(db: Session, reader_id: int, status_filter: str | None = None, limit: int = 100, offset: int = 0) -> list[Loan]:
        stmt = select(Loan).options(joinedload(Loan.book)).where(Loan.reader_id == reader_id)
        if status_filter:
            stmt = stmt.where(Loan.status == status_filter)
        stmt = stmt.order_by(Loan.loaned_at.desc(), Loan.id.desc()).offset(offset).limit(limit)
        return list(db.scalars(stmt).all())
