from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from library_app.database import get_db
from library_app.errors import ForbiddenError
from library_app.models import Reader
from library_app.security import decode_access_token


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_reader(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Reader:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": "INVALID_CREDENTIALS", "message": "Invalid or expired access token"},
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        reader_id = int(payload.get("sub", ""))
    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise credentials_error from None

    reader = db.get(Reader, reader_id)
    if reader is None or not reader.is_active:
        raise credentials_error
    return reader


def require_roles(*roles: str) -> Callable:
    def role_dependency(reader: Reader = Depends(get_current_reader)) -> Reader:
        if reader.role not in roles:
            raise ForbiddenError("У пользователя недостаточно прав для выполнения операции")
        return reader

    return role_dependency
