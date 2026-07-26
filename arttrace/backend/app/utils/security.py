"""
Security utilities for password hashing, encryption, and JWT token management.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography.fernet import Fernet
from jose import jwt
from passlib.context import CryptContext

from app.config import settings

# Password hashing context setup
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Fernet symmetric encryption setup
fernet = Fernet(settings.encryption_key.encode("utf-8"))


# --- Password Hashing ---

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Generate a bcrypt hash from a password."""
    return pwd_context.hash(password)


# --- Data Encryption (At Rest) ---

def encrypt_data(data: str | None) -> str | None:
    """Encrypt a string using Fernet symmetric encryption."""
    if data is None:
        return None
    return fernet.encrypt(data.encode("utf-8")).decode("utf-8")


def decrypt_data(encrypted_data: str | None) -> str | None:
    """Decrypt a string using Fernet symmetric encryption."""
    if encrypted_data is None:
        return None
    return fernet.decrypt(encrypted_data.encode("utf-8")).decode("utf-8")


# --- JWT Tokens ---

def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Create a new JWT access token."""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt
