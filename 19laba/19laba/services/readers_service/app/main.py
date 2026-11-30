from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .events import consume_loan_events
from .models import LoanNotification, Reader
from .schemas import NotificationOut, ReaderCreate, ReaderOut, ReaderUpdate

logger = logging.getLogger("readers-service")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("AUTO_CREATE_TABLES", "0").lower() in {"1", "true", "yes"}:
        Base.metadata.create_all(bind=engine)
    consumer_task = None
    if os.getenv("ENABLE_EVENTS", "false").lower() in {"1", "true", "yes"}:
        consumer_task = asyncio.create_task(consume_loan_events())
    yield
    if consumer_task is not None:
        consumer_task.cancel()
        with suppress(asyncio.CancelledError):
            await consumer_task


app = FastAPI(title="Readers Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "service": "readers-service"}


@app.post("/readers", response_model=ReaderOut, status_code=status.HTTP_201_CREATED)
def create_reader(data: ReaderCreate, db: Session = Depends(get_db)):
    reader = Reader(**data.model_dump())
    db.add(reader)
    try:
        db.commit()
        db.refresh(reader)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Читатель с таким e-mail уже существует")
    return reader


@app.get("/readers", response_model=list[ReaderOut])
def list_readers(
    search: str | None = Query(default=None, min_length=1),
    db: Session = Depends(get_db),
):
    stmt = select(Reader)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(or_(Reader.full_name.ilike(pattern), Reader.email.ilike(pattern)))
    return list(db.scalars(stmt.order_by(Reader.full_name)).all())


@app.get("/readers/notifications", response_model=list[NotificationOut])
@app.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    reader_id: int | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(LoanNotification).order_by(LoanNotification.received_at.desc())
    if reader_id is not None:
        stmt = stmt.where(LoanNotification.reader_id == reader_id)
    return list(db.scalars(stmt).all())


@app.get("/readers/{reader_id}", response_model=ReaderOut)
def get_reader(reader_id: int, db: Session = Depends(get_db)):
    reader = db.get(Reader, reader_id)
    if reader is None:
        raise HTTPException(status_code=404, detail="Читатель не найден")
    return reader


@app.put("/readers/{reader_id}", response_model=ReaderOut)
def update_reader(reader_id: int, data: ReaderUpdate, db: Session = Depends(get_db)):
    reader = db.get(Reader, reader_id)
    if reader is None:
        raise HTTPException(status_code=404, detail="Читатель не найден")
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(reader, field, value)
    try:
        db.commit()
        db.refresh(reader)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Такой e-mail уже зарегистрирован")
    return reader


@app.delete("/readers/{reader_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reader(reader_id: int, db: Session = Depends(get_db)):
    reader = db.get(Reader, reader_id)
    if reader is None:
        raise HTTPException(status_code=404, detail="Читатель не найден")
    db.delete(reader)
    db.commit()
    return None
