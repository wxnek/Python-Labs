from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from library_app.errors import AuthenticationError, ConflictError
from library_app.models import Reader
from library_app.repositories.readers import ReaderRepository
from library_app.security import create_access_token, hash_password, verify_password


class AuthService:
    @staticmethod
    def register(db: Session, *, full_name: str, email: str, password: str) -> Reader:
        normalized_email = email.strip().lower()
        if ReaderRepository.get_by_email(db, normalized_email):
            db.rollback()
            raise ConflictError("Пользователь с таким email уже зарегистрирован")
        reader = Reader(full_name=full_name.strip(), email=normalized_email, password_hash=hash_password(password), role="reader")
        db.add(reader)
        try:
            db.commit()
            db.refresh(reader)
        except IntegrityError:
            db.rollback()
            raise ConflictError("Пользователь с таким email уже зарегистрирован") from None
        return reader

    @staticmethod
    def authenticate(db: Session, *, email: str, password: str) -> str:
        reader = ReaderRepository.get_by_email(db, email.strip().lower())
        if reader is None or not reader.is_active or not verify_password(password, reader.password_hash):
            db.rollback()
            raise AuthenticationError("Неверный email или пароль")
        return create_access_token(reader.id, reader.role)
