from contextlib import asynccontextmanager
import os

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import and_, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Book
from .schemas import AvailabilityOut, BookCreate, BookOut, BookUpdate, ReservationOut


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("AUTO_CREATE_TABLES", "0").lower() in {"1", "true", "yes"}:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Books Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "service": "books-service"}


@app.post("/books", response_model=BookOut, status_code=status.HTTP_201_CREATED)
def create_book(data: BookCreate, db: Session = Depends(get_db)):
    values = data.model_dump()
    values["available_copies"] = values["total_copies"]
    book = Book(**values)
    db.add(book)
    try:
        db.commit()
        db.refresh(book)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Книга с таким ISBN уже существует")
    return book


@app.get("/books", response_model=list[BookOut])
def list_books(
    search: str | None = Query(default=None, min_length=1),
    genre: str | None = None,
    available_only: bool = False,
    sort_by: str = Query(default="title", pattern="^(title|published_year|rating)$"),
    descending: bool = False,
    db: Session = Depends(get_db),
):
    stmt = select(Book)
    conditions = []
    if search:
        pattern = f"%{search}%"
        conditions.append(or_(Book.title.ilike(pattern), Book.author.ilike(pattern), Book.isbn.ilike(pattern)))
    if genre:
        conditions.append(Book.genre.ilike(genre))
    if available_only:
        conditions.append(Book.available_copies > 0)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    sort_column = {"title": Book.title, "published_year": Book.published_year, "rating": Book.rating}[sort_by]
    stmt = stmt.order_by(sort_column.desc() if descending else sort_column.asc())
    return list(db.scalars(stmt).all())


@app.get("/books/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    return book


@app.put("/books/{book_id}", response_model=BookOut)
def update_book(book_id: int, data: BookUpdate, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    values = data.model_dump(exclude_unset=True)
    if "total_copies" in values and values["total_copies"] is not None:
        currently_issued = book.total_copies - book.available_copies
        if values["total_copies"] < currently_issued:
            raise HTTPException(status_code=409, detail="Нельзя установить общее количество меньше числа выданных экземпляров")
        book.available_copies = values["total_copies"] - currently_issued
    for field, value in values.items():
        if field != "total_copies" and value is not None:
            setattr(book, field, value)
    if "total_copies" in values and values["total_copies"] is not None:
        book.total_copies = values["total_copies"]
    try:
        db.commit()
        db.refresh(book)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="ISBN уже используется другой книгой")
    return book


@app.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    if book.available_copies != book.total_copies:
        raise HTTPException(status_code=409, detail="Нельзя удалить книгу, пока её экземпляры выданы читателям")
    db.delete(book)
    db.commit()
    return None


@app.get("/books/{book_id}/availability", response_model=AvailabilityOut)
def book_availability(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    return AvailabilityOut(
        book_id=book.id,
        total_copies=book.total_copies,
        available_copies=book.available_copies,
        is_available=book.available_copies > 0,
    )


@app.post("/books/{book_id}/reserve", response_model=ReservationOut)
def reserve_book(book_id: int, db: Session = Depends(get_db)):
    result = db.execute(
        update(Book)
        .where(Book.id == book_id, Book.available_copies > 0)
        .values(available_copies=Book.available_copies - 1)
    )
    if result.rowcount == 0:
        if db.get(Book, book_id) is None:
            raise HTTPException(status_code=404, detail="Книга не найдена")
        raise HTTPException(status_code=409, detail="Нет свободных экземпляров книги")
    db.commit()
    book = db.get(Book, book_id)
    return ReservationOut(book_id=book.id, title=book.title, available_copies=book.available_copies)


@app.post("/books/{book_id}/release", response_model=ReservationOut)
def release_book(book_id: int, db: Session = Depends(get_db)):
    result = db.execute(
        update(Book)
        .where(Book.id == book_id, Book.available_copies < Book.total_copies)
        .values(available_copies=Book.available_copies + 1)
    )
    if result.rowcount == 0:
        if db.get(Book, book_id) is None:
            raise HTTPException(status_code=404, detail="Книга не найдена")
        raise HTTPException(status_code=409, detail="Все экземпляры книги уже находятся в библиотеке")
    db.commit()
    book = db.get(Book, book_id)
    return ReservationOut(book_id=book.id, title=book.title, available_copies=book.available_copies)
