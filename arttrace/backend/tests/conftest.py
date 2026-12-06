"""
ArtTrace test fixtures.

Provides a test client, in-memory SQLite database, temporary upload directory,
and test image generation for the API test suite.
"""

import io
import shutil
import tempfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app

# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def test_engine():
    """Create an in-memory SQLite engine for each test.

    Uses a shared cache so that the same in-memory DB is accessible
    across multiple connections within the same test (required because
    FastAPI's dependency injection may create separate connections).
    """
    engine = create_engine(
        "sqlite:///file:test_db?mode=memory&cache=shared&uri=true",
        connect_args={"check_same_thread": False},
    )

    # Enable WAL mode for concurrent reads within tests
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def test_db(test_engine):
    """Override the get_db dependency with one using the test engine."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield test_engine
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Upload directory fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def test_upload_dir(monkeypatch):
    """Create a temporary upload directory for each test."""
    tmpdir = tempfile.mkdtemp(prefix="arttrace_test_uploads_")
    trashdir = tempfile.mkdtemp(prefix="arttrace_test_trash_")
    vaultdir = tempfile.mkdtemp(prefix="arttrace_test_vault_")
    monkeypatch.setattr("app.config.settings.vault_dir", vaultdir)
    monkeypatch.setattr("app.config.settings.upload_dir", tmpdir)
    monkeypatch.setattr("app.config.settings.trash_dir", trashdir)
    monkeypatch.setattr("app.config.settings.rate_limit_per_minute", 1000)
    monkeypatch.setattr("app.config.settings.admin_api_key", "test-admin-key")
    yield tmpdir
    shutil.rmtree(tmpdir, ignore_errors=True)
    shutil.rmtree(trashdir, ignore_errors=True)
    shutil.rmtree(vaultdir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Test client fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def client(test_db, test_upload_dir):
    """FastAPI test client with test database and upload directory."""
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# Test images
# ---------------------------------------------------------------------------


def art_image(size=(100, 100), mode="RGB") -> Image.Image:
    """A small image with real structure (soft shapes plus fine texture).

    Flat single-colour images are refused by the engine as blank, so tests that
    expect a report need something like this.
    """
    import numpy as np

    w, h = size
    y, x = np.mgrid[0:h, 0:w] / max(w, h)
    base = 0.5 + 0.3 * np.sin(6 * x) * np.cos(4 * y) + 0.15 * np.sin(40 * x * y)
    rgb = np.stack([base, np.roll(base, w // 3, axis=1), 1 - base], -1)
    img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("uint8"), "RGB")
    return img.convert(mode) if mode != "RGB" else img


def art_bytes(fmt="PNG", size=(100, 100), mode="RGB", **save_kwargs) -> io.BytesIO:
    buf = io.BytesIO()
    art_image(size, mode).save(buf, format=fmt, **save_kwargs)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# Test image fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def test_image_bytes():
    """Generate a simple 100x100 RGB test image as bytes."""
    img = Image.new("RGB", (100, 100), color=(128, 64, 200))
    # Draw some variation so metrics aren't all zero
    pixels = img.load()
    assert pixels is not None
    for x in range(100):
        for y in range(100):
            r = (x * 3 + y * 7) % 256
            g = (x * 5 + y * 3) % 256
            b = (x * 7 + y * 11) % 256
            pixels[x, y] = (r, g, b)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


@pytest.fixture
def test_image_file(test_image_bytes):
    """Return test image bytes wrapped for use with TestClient upload."""
    return ("test_artwork.png", io.BytesIO(test_image_bytes), "image/png")
