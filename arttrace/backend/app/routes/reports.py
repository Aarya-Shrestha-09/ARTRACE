"""
ArtTrace reports routes.

GET  /api/reports           — List all reports (reverse chronological).
GET  /api/reports/{id}      — Get a full report by ID.
DELETE /api/reports/{id}    — Delete a report and its uploaded image.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report
from app.schemas import (
    ReportListItem,
    ReportResponse,
)
from app.utils.converters import report_to_list_item, report_to_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/reports", response_model=list[ReportListItem])
def list_reports(db: Session = Depends(get_db)):
    """Return all saved reports in reverse chronological order."""
    reports = db.query(Report).order_by(Report.created_at.desc()).all()
    return [report_to_list_item(r) for r in reports]


@router.get("/reports/{report_id}", response_model=ReportResponse)
def get_report(report_id: str, db: Session = Depends(get_db)):
    """Return a full report by ID."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found.",
        )
    return report_to_response(report)


@router.delete("/reports/{report_id}", status_code=status.HTTP_200_OK)
def delete_report(report_id: str, db: Session = Depends(get_db)):
    """Delete a report, its metrics, and the associated uploaded image."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found.",
        )

    # Try to delete the uploaded image file
    if report.image_path:
        from app.utils.file_utils import delete_upload
        delete_upload(report.image_path)

    # Delete from database (cascade deletes the metric record)
    db.delete(report)
    db.commit()

    logger.info("Deleted report %s", report_id)
    return {"detail": f"Report '{report_id}' deleted successfully."}
