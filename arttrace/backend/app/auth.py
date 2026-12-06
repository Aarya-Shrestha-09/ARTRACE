"""
ArtTrace accounts: password hashing and sign-in sessions.

- Passwords: scrypt (Python standard library), random salt per user.
- Sessions: random bearer token; only its SHA-256 hash is stored, with an expiry.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AuthSession, User
from app.security import hash_token

# One of OWASP's equivalent scrypt settings: 32 MB per check instead of 128 MB for N=2**17, p=1
_N, _R, _P = 2**15, 8, 3


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        check = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p),
            maxmem=64 * 1024 * 1024,
        )
    except ValueError:
        return False
    return hmac.compare_digest(check.hex(), digest)


# Checked against when the email is unknown, so a wrong email takes as long as a wrong password
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def new_session(db: Session, user: User) -> str:
    """Create a session for the user and return its token (shown once, never stored)."""
    token = secrets.token_urlsafe(32)
    # Expired sessions are useless; drop them here so the table doesn't grow forever
    db.query(AuthSession).filter(AuthSession.expires_at <= datetime.now(UTC)).delete()
    db.add(
        AuthSession(
            token_hash=hash_token(token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(days=settings.session_days),
        )
    )
    db.commit()
    return token


_bearer = HTTPBearer(auto_error=False)
_UNAUTHORIZED = HTTPException(
    status.HTTP_401_UNAUTHORIZED,
    "Not signed in, or the session has expired.",
    headers={"WWW-Authenticate": "Bearer"},
)


def optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    """The signed-in user, or None when no token is sent. A bad or expired token is a 401."""
    if creds is None:
        return None
    session = (
        db.query(AuthSession)
        .filter(
            AuthSession.token_hash == hash_token(creds.credentials),
            AuthSession.expires_at > datetime.now(UTC),
        )
        .first()
    )
    if session is None:
        raise _UNAUTHORIZED
    return db.get(User, session.user_id)


def require_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise _UNAUTHORIZED
    return user
