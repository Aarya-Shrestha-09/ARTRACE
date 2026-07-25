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
from fastapi import Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import create_tables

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
)

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------
# TODO: For production, restrict origins to the actual frontend domain.
# Example: origins=["https://arttrace.example.com"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Security Headers Middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response

# ---------------------------------------------------------------------------
# Static file serving for uploaded images
# ---------------------------------------------------------------------------
upload_dir = os.path.abspath(settings.upload_dir)
os.makedirs(upload_dir, exist_ok=True)
app.mount("/static/uploads", StaticFiles(directory=upload_dir), name="uploads")

# ---------------------------------------------------------------------------
# Register API routers
# ---------------------------------------------------------------------------
from app.routes.analysis import router as analysis_router  # noqa: E402
from app.routes.reports import router as reports_router  # noqa: E402

app.include_router(analysis_router)
app.include_router(reports_router)


@app.get("/", tags=["health"])
def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "ArtTrace API",
        "version": "0.1.0",
    }
