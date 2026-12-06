"""
ArtTrace analysis route.

POST /api/analyze — Upload an artwork image for structural provenance analysis.
"""

import logging
import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from analysis_engine.analyzer import AnalysisError
from app.config import settings
from app.database import get_db
from app.schemas import (
    DeclaredOrigin,
    Medium,
    ReportResponse,
)
from app.security import analysis_slots, check_rate_limit, new_owner_token
from app.services.analysis_service import run_analysis_and_save
from app.utils.converters import report_to_response
from app.utils.file_utils import delete_upload, save_upload, validate_image_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["analysis"])


# Plain `def` on purpose: FastAPI runs it in a worker thread, so CPU-heavy
# analysis doesn't freeze every other request the way an `async def` would.
@router.post("/analyze", response_model=ReportResponse)
def analyze_artwork(
    request: Request,
    image: UploadFile = File(..., description="Artwork image file (jpg, jpeg, png, webp)"),
    declaredOrigin: DeclaredOrigin = Form(..., description="Declared origin of the artwork"),
    medium: Medium = Form(..., description="Artistic medium"),
    style: str | None = Form(None, description="Art style (optional)"),
    subject: str | None = Form(None, description="Subject matter (optional)"),
    db: Session = Depends(get_db),
):
    """
    Analyze an uploaded artwork image and generate a structural provenance report.

    Accepts a multipart/form-data request with the image file and metadata.
    Returns a complete analysis report with metrics, scores, and explanation,
    plus a one-time `ownerToken` needed to view, delete or restore the report.
    """
    check_rate_limit(request.client.host if request.client else "unknown")

    # Validate the uploaded file (name, type, size, real contents, pixel count)
    validate_image_file(
        image, max_bytes=settings.max_upload_bytes, max_pixels=settings.max_image_pixels
    )

    if not analysis_slots.acquire(timeout=30):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server is busy. Please try again shortly.",
            headers={"Retry-After": "30"},
        )
    try:
        # Save the image (re-encoded, metadata stripped) to the uploads directory
        upload_dir = os.path.abspath(settings.upload_dir)
        file_path, filename = save_upload(image, upload_dir)

        # Build the public image URL
        # Use the request's base URL so the URL works from any frontend
        base_url = str(request.base_url).rstrip("/")
        image_url = f"{base_url}/static/uploads/{filename}"

        owner_token, owner_token_hash = new_owner_token()
        try:
            report = run_analysis_and_save(
                db=db,
                image_path=file_path,
                image_url=image_url,
                declared_origin=declaredOrigin.value,
                medium=medium.value,
                style=style,
                subject=subject,
                owner_token_hash=owner_token_hash,
            )
        except AnalysisError:
            delete_upload(file_path)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The image could not be analysed. No report was saved.",
            ) from None
        except Exception:
            delete_upload(file_path)
            raise
    finally:
        analysis_slots.release()

    response = report_to_response(report)
    response.owner_token = owner_token
    return response
