"""
ArtTrace database setup.

SQLAlchemy engine and session configuration for SQLite.
"""

from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# SQLite needs check_same_thread=False for FastAPI's threaded request handling
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,  # Set to True for SQL debugging
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass


def create_tables() -> None:
    """Create all database tables. Safe to call multiple times — only creates
    tables that don't already exist."""
    Base.metadata.create_all(bind=engine)
    # create_all never alters existing tables: add columns introduced later
    # so existing databases keep working (and keep their data).
    existing = {c["name"] for c in inspect(engine).get_columns("reports")}
    with engine.begin() as conn:
        for name, ddl in (
            ("owner_token_hash", "VARCHAR"),
            ("deleted_at", "DATETIME"),
            ("score_breakdown", "TEXT"),
            ("user_id", "VARCHAR"),
        ):
            if name not in existing:
                conn.execute(text(f"ALTER TABLE reports ADD COLUMN {name} {ddl}"))


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and ensures cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
