import os

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from library_app.database import get_session_factory
from library_app.models import Reader
from library_app.security import hash_password


def main() -> None:
    email = os.getenv("LIBRARIAN_EMAIL", "").strip().lower()
    password = os.getenv("LIBRARIAN_PASSWORD", "")
    full_name = os.getenv("LIBRARIAN_NAME", "Главный библиотекарь").strip()
    if not email or len(password) < 12:
        raise SystemExit("Задайте LIBRARIAN_EMAIL и LIBRARIAN_PASSWORD (не менее 12 символов) в .env")

    db = get_session_factory()()
    try:
        existing = db.scalar(select(Reader).where(Reader.email == email))
        if existing:
            existing.role = "librarian"
            existing.is_active = True
            existing.password_hash = hash_password(password)
            existing.full_name = full_name
        else:
            db.add(Reader(full_name=full_name, email=email, password_hash=hash_password(password), role="librarian"))
        db.commit()
        print(f"Учётная запись библиотекаря подготовлена: {email}")
    except IntegrityError:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
