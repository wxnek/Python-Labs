"""Repository layer: all ORM queries are kept here."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import Author, Book, Loan, Reader


class BookRepository:
    def get(self, book_id):
        return db.session.get(Book, book_id)

    def get_for_update(self, book_id):
        return db.session.scalar(select(Book).where(Book.id == book_id).with_for_update())

    def find_by_isbn(self, isbn):
        return db.session.scalar(select(Book).where(Book.isbn == isbn))

    def list(self, *, search=None, genre=None, author_id=None, available_only=False, sort="title", page=1, page_size=12):
        conditions = []
        if search:
            pattern = f"%{search.strip()}%"
            conditions.append(
                or_(
                    Book.title.ilike(pattern),
                    Book.isbn.ilike(pattern),
                    Book.publisher.ilike(pattern),
                    Book.authors.any(Author.name.ilike(pattern)),
                )
            )
        if genre:
            conditions.append(Book.genre == genre)
        if author_id:
            conditions.append(Book.authors.any(Author.id == author_id))
        if available_only:
            conditions.append(Book.available_copies > 0)

        sort_columns = {
            "title": (Book.title.asc(), Book.id.asc()),
            "title_desc": (Book.title.desc(), Book.id.desc()),
            "year": (Book.publication_year.desc().nullslast(), Book.title.asc()),
            "year_asc": (Book.publication_year.asc().nullslast(), Book.title.asc()),
        }
        order_by = sort_columns.get(sort, sort_columns["title"])
        count_stmt = select(func.count(Book.id)).where(*conditions)
        total = db.session.scalar(count_stmt) or 0
        stmt = (
            select(Book)
            .options(selectinload(Book.authors))
            .where(*conditions)
            .order_by(*order_by)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = db.session.scalars(stmt).unique().all()
        return items, total

    def genres(self):
        return db.session.scalars(select(Book.genre).distinct().order_by(Book.genre)).all()

    def count(self):
        return db.session.scalar(select(func.count(Book.id))) or 0


class AuthorRepository:
    def get(self, author_id):
        return db.session.get(Author, author_id)

    def list(self):
        return db.session.scalars(select(Author).options(selectinload(Author.books)).order_by(Author.name)).all()

    def get_many(self, author_ids):
        if not author_ids:
            return []
        return db.session.scalars(select(Author).where(Author.id.in_(author_ids))).all()

    def count(self):
        return db.session.scalar(select(func.count(Author.id))) or 0


class ReaderRepository:
    def get(self, reader_id):
        return db.session.get(Reader, reader_id)

    def list(self):
        return db.session.scalars(select(Reader).options(selectinload(Reader.loans)).order_by(Reader.full_name)).all()

    def find_by_email(self, email):
        return db.session.scalar(select(Reader).where(Reader.email == email))

    def count(self):
        return db.session.scalar(select(func.count(Reader.id))) or 0


class LoanRepository:
    def get(self, loan_id):
        return db.session.scalar(
            select(Loan).options(joinedload(Loan.book), joinedload(Loan.reader)).where(Loan.id == loan_id)
        )

    def get_for_update(self, loan_id):
        return db.session.scalar(select(Loan).where(Loan.id == loan_id).with_for_update())

    def list(self, *, active_only=False, reader_id=None):
        stmt = select(Loan).options(joinedload(Loan.book), joinedload(Loan.reader)).order_by(Loan.issued_at.desc(), Loan.id.desc())
        if active_only:
            stmt = stmt.where(Loan.returned_at.is_(None))
        if reader_id:
            stmt = stmt.where(Loan.reader_id == reader_id)
        return db.session.scalars(stmt).unique().all()

    def recent(self, limit=6):
        stmt = (
            select(Loan)
            .options(joinedload(Loan.book), joinedload(Loan.reader))
            .order_by(Loan.issued_at.desc(), Loan.id.desc())
            .limit(limit)
        )
        return db.session.scalars(stmt).unique().all()

    def count_active(self):
        return db.session.scalar(select(func.count(Loan.id)).where(Loan.returned_at.is_(None))) or 0
