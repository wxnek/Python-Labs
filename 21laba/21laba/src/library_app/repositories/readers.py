from sqlalchemy import select
from sqlalchemy.orm import Session

from library_app.models import Reader


class ReaderRepository:
    @staticmethod
    def get_by_email(db: Session, email: str) -> Reader | None:
        return db.scalar(select(Reader).where(Reader.email == email))

    @staticmethod
    def get_by_id(db: Session, reader_id: int) -> Reader | None:
        return db.get(Reader, reader_id)

    @staticmethod
    def list(db: Session, limit: int = 100, offset: int = 0) -> list[Reader]:
        return list(db.scalars(select(Reader).order_by(Reader.id).offset(offset).limit(limit)).all())
