"""
ArtTrace account routes.

POST /api/auth/register  — Create an account and sign in.
POST /api/auth/login     — Sign in; returns a session token.
POST /api/auth/logout    — End the current session.
GET  /api/auth/me        — The signed-in account.

Send the session token as `Authorization: Bearer <token>`.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import (
    DUMMY_HASH,
    _bearer,
    hash_password,
    new_session,
    require_user,
    verify_password,
)
from app.database import get_db
from app.models import AuthSession, User
from app.security import check_rate_limit, hash_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Credentials(BaseModel):
    email: str = Field(..., max_length=254)
    # Upper bound stops very long passwords being used to tie up the hasher
    password: str = Field(..., min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        v = v.strip().lower()
        local, _, domain = v.partition("@")
        if not local or "." not in domain or " " in v:
            raise ValueError("Enter a valid email address.")
        return v


class SessionOut(BaseModel):
    token: str
    email: str


class MeOut(BaseModel):
    email: str


def _limit(request: Request, action: str) -> None:
    check_rate_limit(f"{action}:{request.client.host if request.client else 'unknown'}")


@router.post("/register", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def register(body: Credentials, request: Request, db: Session = Depends(get_db)):
    _limit(request, "auth")
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # shortcut: this tells a caller the email has an account. Hiding it needs
        # email verification (send a link instead of answering here); add with email sending.
        raise HTTPException(status.HTTP_409_CONFLICT, "Could not create the account.") from None
    return SessionOut(token=new_session(db, user), email=user.email)


@router.post("/login", response_model=SessionOut)
def login(body: Credentials, request: Request, db: Session = Depends(get_db)):
    _limit(request, "auth")
    user = db.query(User).filter(User.email == body.email).first()
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password.")
    return SessionOut(token=new_session(db, user), email=user.email)


@router.post("/logout")
def logout(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    assert creds is not None  # require_user already rejected a missing token
    db.query(AuthSession).filter(AuthSession.token_hash == hash_token(creds.credentials)).delete()
    db.commit()
    return {"detail": "Signed out."}


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(require_user)):
    return MeOut(email=user.email)
