from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_app.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from library_app.models import Book, Loan, Reader
from library_app.repositories.loans import LoanRepository


class LoanService:
    @staticmethod
    def issue_book(db: Session, reader: Reader, *, book_id: int, loan_days: int) -> Loan:
        if not reader.is_active:
            db.rollback()
            raise BusinessRuleError("Неактивный читатель не может получать книги")

        book = db.scalar(select(Book).where(Book.id == book_id).with_for_update())
        if book is None:
            db.rollback()
            raise NotFoundError(f"Книга с id={book_id} не найдена")
        if book.available_copies < 1:
            db.rollback()
            raise BusinessRuleError("Нет свободных экземпляров этой книги")
        if LoanRepository.has_active_loan(db, reader.id, book_id):
            db.rollback()
            raise ConflictError("У этого читателя уже есть активная выдача данной книги")

        now = datetime.now(UTC)
        loan = Loan(
            reader_id=reader.id, book_id=book_id, loaned_at=now,
            due_at=now + timedelta(days=loan_days), status="active",
        )
        book.available_copies -= 1
        db.add(loan)
        try:
            db.commit()
            db.refresh(loan)
        except IntegrityError:
            db.rollback()
            raise ConflictError("Выдача конфликтует с другой активной выдачей") from None
        return LoanRepository.get_by_id(db, loan.id) or loan

    @staticmethod
    def return_book(db: Session, loan_id: int, actor: Reader) -> Loan:
        loan = LoanRepository.get_by_id(db, loan_id, lock=True)
        if loan is None:
            db.rollback()
            raise NotFoundError(f"Выдача с id={loan_id} не найдена")
        if actor.role != "librarian" and loan.reader_id != actor.id:
            db.rollback()
            raise ForbiddenError("Нельзя вернуть выдачу другого читателя")
        if loan.status == "returned":
            db.rollback()
            raise ConflictError("Эта книга уже возвращена")

        book = db.scalar(select(Book).where(Book.id == loan.book_id).with_for_update())
        if book is None:
            db.rollback()
            raise NotFoundError("Книга, связанная с выдачей, не найдена")
        loan.status = "returned"
        loan.returned_at = datetime.now(UTC)
        book.available_copies += 1
        if book.available_copies > book.total_copies:
            db.rollback()
            raise ConflictError("Нарушена целостность количества экземпляров книги")
        db.commit()
        return LoanRepository.get_by_id(db, loan.id) or loan
