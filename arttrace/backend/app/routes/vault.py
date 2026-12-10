"""
ArtTrace private vault.

POST /api/vault/{id}        — Save an analysed piece to your vault (needs its X-Owner-Token).
GET  /api/vault             — List your saved pieces.
GET  /api/vault/{id}        — One saved piece.
GET  /api/vault/{id}/image  — Its image (served only to you; never from the public folder).

All routes need `Authorization: Bearer <session token>`. Someone else's piece, or a
missing one, gets the same 404, so IDs can't be probed. Delete and restore a saved
piece with DELETE /api/reports/{id} and POST /api/reports/{id}/restore and your token.
"""

import logging
import os

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import require_user
from app.config import settings
from app.database import get_db
from app.models import Report, User
from app.schemas import ReportListItem, ReportResponse
from app.security import require_owner
from app.utils.converters import report_to_list_item, report_to_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/vault", tags=["vault"])

_PRIVATE = {"Cache-Control": "private, no-store"}


def _not_found(report_id: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Report '{report_id}' not found.")


def _get_saved(db: Session, report_id: str, user: User) -> Report:
    report = (
        db.query(Report)
        .filter(Report.id == report_id, Report.user_id == user.id, Report.deleted_at.is_(None))
        .first()
    )
    if report is None:
        raise _not_found(report_id)
    return report


@router.post("/{report_id}", response_model=ReportResponse)
def save_to_vault(
    report_id: str,
    user: User = Depends(require_user),
    x_owner_token: str | None = Header(None),
    db: Session = Depends(get_db),
):
    """Move an analysed piece into your vault. Its one-time owner token stops working after this."""
    report = db.query(Report).filter(Report.id == report_id, Report.deleted_at.is_(None)).first()
    if report is None:
        raise _not_found(report_id)
    if report.user_id == user.id:
        return report_to_response(report)  # already saved: saving twice is harmless
    # Only the uploader (holder of the owner token) can claim it; no admin key here
    if report.user_id is not None or not x_owner_token:
        raise _not_found(report_id)
    require_owner(report, x_owner_token, None)

    vault_dir = os.path.abspath(settings.vault_dir)
    os.makedirs(vault_dir, exist_ok=True)
    old_path = report.image_path
    new_path = os.path.join(vault_dir, os.path.basename(old_path))
    # Move the image out of the public folder first; undo the move if the claim fails
    try:
        os.replace(old_path, new_path)
    except FileNotFoundError:
        raise _not_found(report_id) from None  # a parallel save or delete got there first
    except OSError as e:
        logger.error("Could not move image of report %s into the vault: %s", report_id, e)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not save the piece. Please try again."
        ) from None
    try:
        # Compare-and-set: only one of two parallel saves of the same piece can win
        claimed = (
            db.query(Report)
            .filter(
                Report.id == report.id,
                Report.user_id.is_(None),
                Report.owner_token_hash == report.owner_token_hash,
                Report.deleted_at.is_(None),
            )
            .update(
                {
                    Report.image_path: new_path,
                    Report.image_url: f"/api/vault/{report.id}/image",
                    Report.user_id: user.id,
                    Report.owner_token_hash: None,
                },
                synchronize_session=False,
            )
        )
        if claimed != 1:
            raise _not_found(report_id)
        db.commit()
    except Exception:
        db.rollback()
        os.replace(new_path, old_path)
        raise
    db.refresh(report)
    logger.info("Saved report %s to a vault", report_id)
    return report_to_response(report)


@router.get("", response_model=list[ReportListItem])
def list_vault(user: User = Depends(require_user), db: Session = Depends(get_db)):
    """Your saved pieces, newest first."""
    reports = (
        db.query(Report)
        .filter(Report.user_id == user.id, Report.deleted_at.is_(None))
        .order_by(Report.created_at.desc())
        .all()
    )
    return [report_to_list_item(r) for r in reports]


@router.get("/{report_id}", response_model=ReportResponse)
def get_saved(report_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    return report_to_response(_get_saved(db, report_id, user))


@router.get("/{report_id}/image")
def get_saved_image(
    report_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)
):
    report = _get_saved(db, report_id, user)
    if not os.path.exists(report.image_path):
        raise _not_found(report_id)
    return FileResponse(report.image_path, headers=_PRIVATE)
