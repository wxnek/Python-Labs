import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


# Строка подключения к PostgreSQL.
# При необходимости её можно переопределить через переменную DATABASE_URL.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:password@localhost:5432/library_db"
)

engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db():
    # Импорт нужен, чтобы SQLAlchemy увидел описанные таблицы.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
