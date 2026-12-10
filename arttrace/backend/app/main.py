"""
ArtTrace — FastAPI application entry point.

Configures CORS, static file serving, database initialization, and API routing.

Run with:
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import SessionLocal, create_tables

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler — runs on startup and shutdown."""
    # Startup: create database tables and uploads directory
    logger.info("Starting ArtTrace API...")
    create_tables()
    logger.info("Database tables ready.")

    upload_dir = os.path.abspath(settings.upload_dir)
    os.makedirs(upload_dir, exist_ok=True)
    logger.info("Upload directory: %s", upload_dir)

    from app.routes.reports import purge_expired

    with SessionLocal() as db:
        purged = purge_expired(db)
    if purged:
        logger.info("Purged %d reports past the delete retention window.", purged)

    yield

    # Shutdown
    logger.info("Shutting down ArtTrace API.")


# Create the FastAPI application
app = FastAPI(
    title="ArtTrace API",
    description=(
        "Explainable visual art provenance platform. "
        "Analyzes uploaded 2D artwork images and generates structural complexity "
        "reports estimating whether the image is more structurally consistent with "
        "human-created art, AI-generated art, or uncertain origin."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------
# TODO: For production, restrict origins to the actual frontend domain.
# Example: origins=["https://arttrace.example.com"]
# Sign-in uses a bearer token, not cookies, so browsers never need to send credentials.
if settings.cors_origin_list == ["*"]:
    logger.warning("CORS_ORIGINS is '*': any website can call this API from a browser.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Room for the form fields around the image in a multipart upload
_MAX_BODY = settings.max_upload_bytes + 1024 * 1024


def _too_large_response() -> JSONResponse:
    return JSONResponse(
        {"detail": f"Request too large. Maximum upload is {settings.max_upload_mb}MB."},
        status_code=413,
    )


class BodySizeLimit:
    """Refuse bodies over _MAX_BODY while they arrive, before anything is written to disk.

    Without this, a multi-gigabyte upload is saved to a temp file in full and only then
    checked against max_upload_mb, so one request could fill the server's disk.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > _MAX_BODY):
            return await _too_large_response()(scope, receive, send)

        received = 0
        too_large = False
        started = False

        async def limited_receive():
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > _MAX_BODY:  # chunked upload with no Content-Length
                    too_large = True
                    raise _BodyTooLarge
            return message

        async def guarded_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                # The framework turns a failed body read into its own 400; answer 413 instead
                if too_large:
                    raise _BodyTooLarge
                started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except _BodyTooLarge:
            if not started:
                await _too_large_response()(scope, receive, send)


class _BodyTooLarge(Exception):
    pass


app.add_middleware(BodySizeLimit)


@app.middleware("http")
async def security_headers(request, call_next):
    """Stop browsers from guessing content types (e.g. running a file as HTML)."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# Uploaded images are NOT served as static files: anyone holding a link could open
# them. They come only from GET /api/reports/{id}/image (owner token or admin key)
# and GET /api/vault/{id}/image (signed-in owner).

# ---------------------------------------------------------------------------
# Register API routers
# ---------------------------------------------------------------------------
from app.routes.analysis import router as analysis_router  # noqa: E402
from app.routes.auth import router as auth_router  # noqa: E402
from app.routes.reports import router as reports_router  # noqa: E402
from app.routes.vault import router as vault_router  # noqa: E402

app.include_router(analysis_router)
app.include_router(reports_router)
app.include_router(auth_router)
app.include_router(vault_router)


@app.get("/", tags=["health"])
def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "ArtTrace API",
        "version": "0.1.0",
    }
