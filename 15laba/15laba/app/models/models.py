"""SQLAlchemy ORM models for the library domain."""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import relationship

from app.extensions import db


book_authors = db.Table(
    "book_authors",
    db.Column("book_id", db.Integer, ForeignKey("books.id", ondelete="CASCADE"), primary_key=True),
    db.Column("author_id", db.Integer, ForeignKey("authors.id", ondelete="CASCADE"), primary_key=True),
)


class Author(db.Model):
    __tablename__ = "authors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    country = db.Column(db.String(100))
    birth_year = db.Column(db.Integer)
    biography = db.Column(db.Text)

    books = relationship("Book", secondary=book_authors, back_populates="authors", lazy="selectin")

    __table_args__ = (
        CheckConstraint("birth_year IS NULL OR birth_year BETWEEN 1 AND 2100", name="ck_author_birth_year"),
    )

    def __repr__(self):
        return f"<Author {self.name!r}>"


class Book(db.Model):
    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(240), nullable=False, index=True)
    isbn = db.Column(db.String(17), nullable=False, unique=True, index=True)
    publisher = db.Column(db.String(160))
    genre = db.Column(db.String(100), nullable=False, index=True)
    publication_year = db.Column(db.Integer)
    total_copies = db.Column(db.Integer, nullable=False, default=1)
    available_copies = db.Column(db.Integer, nullable=False, default=1)

    authors = relationship("Author", secondary=book_authors, back_populates="books", lazy="selectin")
    loans = relationship("Loan", back_populates="book", lazy="selectin")

    __table_args__ = (
        CheckConstraint("total_copies >= 0", name="ck_book_total_copies_nonnegative"),
        CheckConstraint("available_copies >= 0", name="ck_book_available_nonnegative"),
        CheckConstraint("available_copies <= total_copies", name="ck_book_available_lte_total"),
        CheckConstraint("publication_year IS NULL OR publication_year BETWEEN 1000 AND 2100", name="ck_book_publication_year"),
    )

    @property
    def active_loans_count(self):
        return sum(1 for loan in self.loans if loan.returned_at is None)

    def __repr__(self):
        return f"<Book {self.title!r} ({self.isbn})>"


class Reader(db.Model):
    __tablename__ = "readers"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(180), nullable=False, index=True)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(40))
    registered_at = db.Column(db.Date, nullable=False, default=date.today)

    loans = relationship("Loan", back_populates="reader", lazy="selectin")

    def __repr__(self):
        return f"<Reader {self.full_name!r}>"


class Loan(db.Model):
    __tablename__ = "loans"

    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, ForeignKey("books.id", ondelete="RESTRICT"), nullable=False, index=True)
    reader_id = db.Column(db.Integer, ForeignKey("readers.id", ondelete="RESTRICT"), nullable=False, index=True)
    issued_at = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=False)
    returned_at = db.Column(db.Date)

    book = relationship("Book", back_populates="loans", lazy="select")
    reader = relationship("Reader", back_populates="loans", lazy="select")

    __table_args__ = (
        CheckConstraint("due_date >= issued_at", name="ck_loan_due_after_issue"),
        CheckConstraint("returned_at IS NULL OR returned_at >= issued_at", name="ck_loan_return_after_issue"),
        Index("ix_loans_active_by_book", "book_id", "returned_at"),
    )

    @property
    def is_active(self):
        return self.returned_at is None

    @property
    def is_overdue(self):
        return self.is_active and self.due_date < date.today()

    def __repr__(self):
        return f"<Loan book={self.book_id} reader={self.reader_id} active={self.is_active}>"
