from contextlib import asynccontextmanager
import logging
import os
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .clients import get_reader, release_book, reserve_book
from .database import Base, engine, get_db
from .events import publish_loan_event
from .models import Loan
from .schemas import LoanCreate, LoanOut

logger = logging.getLogger("loans-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("AUTO_CREATE_TABLES", "0").lower() in {"1", "true", "yes"}:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Loans Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "service": "loans-service"}


@app.post("/loans", response_model=LoanOut, status_code=status.HTTP_201_CREATED)
async def create_loan(data: LoanCreate, db: Session = Depends(get_db)):
    reader = await get_reader(data.reader_id)
    if reader is None:
        raise HTTPException(status_code=404, detail="Читатель не найден")

    reserved_book = await reserve_book(data.book_id)
    loan = Loan(
        reader_id=data.reader_id,
        reader_name=reader["full_name"],
        book_id=data.book_id,
        book_title=reserved_book["title"],
        issue_date=date.today(),
        due_date=data.due_date,
        status="ACTIVE",
    )
    db.add(loan)
    try:
        db.commit()
        db.refresh(loan)
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            await release_book(data.book_id)
        except HTTPException:
            logger.exception("Не удалось компенсировать резерв книги после ошибки сохранения выдачи")
        raise HTTPException(status_code=500, detail="Не удалось сохранить выдачу книги") from exc

    loan.event_published = await publish_loan_event(loan, "LoanIssued")
    db.commit()
    db.refresh(loan)
    return loan


@app.get("/loans", response_model=list[LoanOut])
def list_loans(
    reader_id: int | None = None,
    book_id: int | None = None,
    loan_status: str | None = Query(default=None, alias="status", pattern="^(ACTIVE|RETURNED)$"),
    overdue_only: bool = False,
    db: Session = Depends(get_db),
):
    stmt = select(Loan)
    if reader_id is not None:
        stmt = stmt.where(Loan.reader_id == reader_id)
    if book_id is not None:
        stmt = stmt.where(Loan.book_id == book_id)
    if loan_status:
        stmt = stmt.where(Loan.status == loan_status)
    if overdue_only:
        stmt = stmt.where(Loan.status == "ACTIVE", Loan.due_date < date.today())
    return list(db.scalars(stmt.order_by(Loan.issue_date.desc(), Loan.id.desc())).all())


@app.get("/loans/{loan_id}", response_model=LoanOut)
def get_loan(loan_id: int, db: Session = Depends(get_db)):
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="Выдача не найдена")
    return loan


@app.post("/loans/{loan_id}/return", response_model=LoanOut)
async def return_loan(loan_id: int, db: Session = Depends(get_db)):
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="Выдача не найдена")
    if loan.status != "ACTIVE":
        raise HTTPException(status_code=409, detail="Книга уже возвращена")

    await release_book(loan.book_id)
    loan.status = "RETURNED"
    loan.return_date = date.today()
    try:
        db.commit()
        db.refresh(loan)
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            await reserve_book(loan.book_id)
        except HTTPException:
            logger.exception("Не удалось отменить возврат после ошибки БД")
        raise HTTPException(status_code=500, detail="Не удалось сохранить возврат книги") from exc

    loan.event_published = await publish_loan_event(loan, "LoanReturned")
    db.commit()
    db.refresh(loan)
    return loan


@app.delete("/loans/{loan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_loan(loan_id: int, db: Session = Depends(get_db)):
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="Выдача не найдена")
    if loan.status == "ACTIVE":
        await release_book(loan.book_id)
    db.delete(loan)
    db.commit()
    return None
