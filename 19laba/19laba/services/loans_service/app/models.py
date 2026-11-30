from datetime import date

from sqlalchemy import Date, Integer, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Loan(Base):
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    reader_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reader_name: Mapped[str] = mapped_column(String(160), nullable=False)
    book_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    book_title: Mapped[str] = mapped_column(String(220), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    return_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE", index=True)
    event_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
