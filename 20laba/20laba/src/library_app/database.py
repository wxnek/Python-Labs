"""SQLAlchemy engine and declarative base helpers."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    """Base class for all ORM entities."""


def build_engine(database_url: str | URL):
    """Create an engine with connection health checks and SQLite test support."""
    kwargs: dict[str, object] = {"pool_pre_ping": True}
    url = make_url(database_url) if isinstance(database_url, str) else database_url

    if getattr(url, "drivername", "").startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if getattr(url, "database", None) in (None, "", ":memory:"):
            kwargs["poolclass"] = StaticPool

    return create_engine(database_url, **kwargs)
