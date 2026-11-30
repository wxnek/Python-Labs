"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy.engine import URL


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings. Secrets are supplied through environment variables."""

    database_url: str | None
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from the process environment."""
        return cls(
            database_url=os.getenv("DATABASE_URL") or None,
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=int(os.getenv("DB_PORT", "5432")),
            db_name=os.getenv("DB_NAME", "library"),
            db_user=os.getenv("DB_USER", "library"),
            db_password=os.getenv("DB_PASSWORD", "library_dev_password"),
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )

    def sqlalchemy_url(self) -> str | URL:
        """Return an explicit URL or safely construct a PostgreSQL URL."""
        if self.database_url:
            return self.database_url
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )
