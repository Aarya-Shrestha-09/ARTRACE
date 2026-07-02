"""
ArtTrace analysis route.

POST /api/analyze — Upload an artwork image for structural provenance analysis.
"""

import logging
import os

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.schemas import (
    DeclaredOrigin,
    Medium,
    ReportResponse,
)
from app.services.analysis_service import run_analysis_and_save
from app.utils.converters import report_to_response
from app.utils.file_utils import save_upload, validate_image_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["analysis"])


@router.post("/analyze", response_model=ReportResponse)
async def analyze_artwork(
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
    Returns a complete analysis report with metrics, scores, and explanation.
    """
    # Validate the uploaded file
    validate_image_file(image, max_bytes=settings.max_upload_bytes)

    # Save the image to the uploads directory
    upload_dir = os.path.abspath(settings.upload_dir)
    file_path, filename = save_upload(image, upload_dir)

    # Build the public image URL
    # Use the request's base URL so the URL works from any frontend
    base_url = str(request.base_url).rstrip("/")
    image_url = f"{base_url}/static/uploads/{filename}"

    # Run the analysis and save to database
    report = run_analysis_and_save(
        db=db,
        image_path=file_path,
        image_url=image_url,
        declared_origin=declaredOrigin.value,
        medium=medium.value,
        style=style,
        subject=subject,
    )

    # Build response from ORM object
    return report_to_response(report)
