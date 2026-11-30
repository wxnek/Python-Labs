from sqlalchemy import select
from sqlalchemy.orm import Session

from library_app.models import Author


class AuthorRepository:
    @staticmethod
    def get_by_id(db: Session, author_id: int) -> Author | None:
        return db.get(Author, author_id)

    @staticmethod
    def list(db: Session, query: str | None = None) -> list[Author]:
        stmt = select(Author).order_by(Author.name)
        if query:
            stmt = stmt.where(Author.name.ilike(f"%{query}%"))
        return list(db.scalars(stmt).all())
