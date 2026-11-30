from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from library_app.database import get_db
from library_app.dependencies import get_current_reader
from library_app.models import Reader
from library_app.schemas import ReaderCreate, ReaderOut, TokenOut
from library_app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=ReaderOut, status_code=status.HTTP_201_CREATED)
def register(payload: ReaderCreate, db: Session = Depends(get_db)):
    return AuthService.register(db, full_name=payload.full_name, email=str(payload.email), password=payload.password)


@router.post("/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    token = AuthService.authenticate(db, email=form.username, password=form.password)
    return TokenOut(access_token=token)


@router.get("/me", response_model=ReaderOut)
def me(reader: Reader = Depends(get_current_reader)):
    return reader
