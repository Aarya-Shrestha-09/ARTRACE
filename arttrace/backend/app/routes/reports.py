"""
ArtTrace reports routes.

GET    /api/reports                — List all reports (admin key required).
GET    /api/reports/{id}           — Get a report (owner token or admin key).
GET    /api/reports/{id}/image     — Its image (owner token or admin key; never public).
DELETE /api/reports/{id}           — Move a report to the trash (owner or admin).
POST   /api/reports/{id}/restore   — Restore a trashed report (owner or admin).

Deleted reports stay restorable for `delete_retention_days`, then are purged.

Send the owner token as `X-Owner-Token` and the admin key as `X-Admin-Key`.
Pieces saved to a vault need the owner's `Authorization: Bearer <session token>`
instead, and the admin key does not open them.
"""

import logging
import os
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.auth import optional_user
from app.models import Report, User
from app.schemas import (
    ReportListItem,
    ReportResponse,
)
from app.security import require_admin, require_owner
from app.utils.converters import report_to_list_item, report_to_response
from app.utils.file_utils import delete_upload

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["reports"])


def _trash_path(report: Report) -> str:
    return os.path.join(os.path.abspath(settings.trash_dir), os.path.basename(report.image_path))


def _get_owned(
    db: Session,
    report_id: str,
    owner_token: str | None,
    admin_key: str | None,
    deleted: bool,
    user: User | None = None,
) -> Report:
    query = db.query(Report).filter(Report.id == report_id)
    query = query.filter(Report.deleted_at.is_not(None) if deleted else Report.deleted_at.is_(None))
    report = query.first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found.",
        )
    require_owner(report, owner_token, admin_key, user.id if user else None)
    return report


def purge_expired(db: Session) -> int:
    """Permanently remove reports deleted longer ago than the retention window."""
    cutoff = datetime.now(UTC) - timedelta(days=settings.delete_retention_days)
    expired = db.query(Report).filter(Report.deleted_at.is_not(None), Report.deleted_at < cutoff).all()
    for report in expired:
        db.delete(report)
    db.commit()
    # Files go only after the database change is committed
    for report in expired:
        delete_upload(_trash_path(report))
    return len(expired)


@router.get("/reports", response_model=list[ReportListItem])
def list_reports(
    db: Session = Depends(get_db),
    x_admin_key: str | None = Header(None),
):
    """Return all saved reports in reverse chronological order. Admin only."""
    require_admin(x_admin_key)
    reports = (
        db.query(Report)
        .filter(Report.deleted_at.is_(None), Report.user_id.is_(None))  # vaults stay private
        .order_by(Report.created_at.desc())
        .all()
    )
    return [report_to_list_item(r) for r in reports]


@router.get("/reports/{report_id}", response_model=ReportResponse)
def get_report(
    report_id: str,
    db: Session = Depends(get_db),
    x_owner_token: str | None = Header(None),
    x_admin_key: str | None = Header(None),
    user: User | None = Depends(optional_user),
):
    """Return a full report by ID."""
    report = _get_owned(db, report_id, x_owner_token, x_admin_key, deleted=False, user=user)
    return report_to_response(report)


@router.get("/reports/{report_id}/image")
def get_report_image(
    report_id: str,
    db: Session = Depends(get_db),
    x_owner_token: str | None = Header(None),
    x_admin_key: str | None = Header(None),
    user: User | None = Depends(optional_user),
):
    """The report's image, only for whoever may open the report itself."""
    report = _get_owned(db, report_id, x_owner_token, x_admin_key, deleted=False, user=user)
    if not os.path.exists(report.image_path):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Report '{report_id}' not found.")
    return FileResponse(report.image_path, headers={"Cache-Control": "private, no-store"})


@router.delete("/reports/{report_id}", status_code=status.HTTP_200_OK)
def delete_report(
    report_id: str,
    db: Session = Depends(get_db),
    x_owner_token: str | None = Header(None),
    x_admin_key: str | None = Header(None),
    user: User | None = Depends(optional_user),
):
    """Move a report and its image to the trash. Restorable until the retention window ends."""
    report = _get_owned(db, report_id, x_owner_token, x_admin_key, deleted=False, user=user)

    report.deleted_at = datetime.now(UTC)
    db.commit()

    # Take the image off the public folder; it is kept in the trash, not erased
    try:
        os.makedirs(os.path.abspath(settings.trash_dir), exist_ok=True)
        os.replace(report.image_path, _trash_path(report))
    except OSError as e:
        logger.error("Could not move image of report %s to trash: %s", report_id, e)

    purge_expired(db)
    logger.info("Moved report %s to trash", report_id)
    return {
        "detail": (
            f"Report '{report_id}' deleted. It can be restored for "
            f"{settings.delete_retention_days} days."
        )
    }


@router.post("/reports/{report_id}/restore", response_model=ReportResponse)
def restore_report(
    report_id: str,
    db: Session = Depends(get_db),
    x_owner_token: str | None = Header(None),
    x_admin_key: str | None = Header(None),
    user: User | None = Depends(optional_user),
):
    """Restore a report from the trash."""
    report = _get_owned(db, report_id, x_owner_token, x_admin_key, deleted=True, user=user)

    trash_path = _trash_path(report)
    if os.path.exists(trash_path):
        os.replace(trash_path, report.image_path)
    report.deleted_at = None
    db.commit()
    db.refresh(report)

    logger.info("Restored report %s", report_id)
    return report_to_response(report)
