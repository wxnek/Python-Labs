from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from library_app.models import Author, Book


class BookRepository:
    @staticmethod
    def get_by_id(db: Session, book_id: int) -> Book | None:
        stmt = select(Book).options(selectinload(Book.authors)).where(Book.id == book_id)
        return db.scalar(stmt)

    @staticmethod
    def list(
        db: Session, *, query: str | None = None, author_id: int | None = None,
        available_only: bool = False, year_from: int | None = None, year_to: int | None = None,
        sort_by: str = "title", direction: str = "asc", limit: int = 50, offset: int = 0,
    ) -> list[Book]:
        stmt = select(Book).options(selectinload(Book.authors))
        if query:
            pattern = f"%{query}%"
            stmt = stmt.where(or_(Book.title.ilike(pattern), Book.isbn.ilike(pattern)))
        if author_id is not None:
            stmt = stmt.where(Book.authors.any(Author.id == author_id))
        if available_only:
            stmt = stmt.where(Book.available_copies > 0)
        if year_from is not None:
            stmt = stmt.where(Book.publication_year >= year_from)
        if year_to is not None:
            stmt = stmt.where(Book.publication_year <= year_to)

        sort_columns = {"title": Book.title, "year": Book.publication_year, "created_at": Book.created_at}
        column = sort_columns[sort_by]
        stmt = stmt.order_by(column.desc() if direction == "desc" else column.asc(), Book.id.asc())
        return list(db.scalars(stmt.offset(offset).limit(limit)).all())
