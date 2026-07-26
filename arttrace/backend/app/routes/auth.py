"""
Authentication endpoints.
"""

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import Token, TokenData, UserCreate, UserResponse
from app.utils.security import (
    create_access_token,
    decrypt_data,
    encrypt_data,
    get_password_hash,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Dependency to retrieve the current authenticated user from a JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError as err:
        raise credentials_exception from err

    result = db.execute(select(User).where(User.username == token_data.username))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    return user


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_data: UserCreate, db: Annotated[Session, Depends(get_db)]
):
    """Register a new user."""
    # Check if user already exists
    result = db.execute(select(User).where(User.username == user_data.username))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered",
        )

    # Hash the password and encrypt PII
    hashed_password = get_password_hash(user_data.password)
    encrypted_email = encrypt_data(user_data.email)
    encrypted_phone = encrypt_data(user_data.phone) if user_data.phone else None

    # Create user record
    new_user = User(
        username=user_data.username,
        hashed_password=hashed_password,
        encrypted_email=encrypted_email,
        encrypted_phone=encrypted_phone,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Decrypt for the response
    return UserResponse(
        id=new_user.id,
        username=new_user.username,
        email=decrypt_data(new_user.encrypted_email),
        phone=decrypt_data(new_user.encrypted_phone),
        createdAt=new_user.created_at.isoformat(),
    )


@router.post("/login", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
):
    """Authenticate a user and return a JWT access token."""
    result = db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=settings.access_token_expire_minutes)
    access_token = create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: Annotated[User, Depends(get_current_user)]):
    """Get the current authenticated user's profile with decrypted PII."""
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        email=decrypt_data(current_user.encrypted_email),
        phone=decrypt_data(current_user.encrypted_phone),
        createdAt=current_user.created_at.isoformat(),
    )
