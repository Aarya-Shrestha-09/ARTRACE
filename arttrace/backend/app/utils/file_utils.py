"""
ArtTrace file handling utilities.

Provides validation, safe saving, and cleanup for uploaded image files.
"""

import logging
import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

logger = logging.getLogger(__name__)

# Allowed image extensions (lowercase, without dot)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def _get_extension(filename: str) -> str:
    """Extract the lowercase file extension without the leading dot."""
    return Path(filename).suffix.lstrip(".").lower()


def validate_image_file(file: UploadFile, max_bytes: int) -> None:
    """
    Validate an uploaded image file.

    Checks:
    - File has a filename.
    - Extension is in the allowed set.
    - MIME type (content_type) matches allowed types if provided.
    - File size does not exceed the maximum.

    Raises:
        HTTPException: On any validation failure.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename.",
        )

    ext = _get_extension(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type '.{ext}'. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    # Check MIME type if the client provided one
    if (
        file.content_type
        and file.content_type not in ALLOWED_MIME_TYPES
        and file.content_type != "application/octet-stream"
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid MIME type '{file.content_type}'. Allowed: {', '.join(sorted(ALLOWED_MIME_TYPES))}.",
            )

    # Check file size by reading content
    # Note: For very large files this reads into memory. For a 25MB limit this
    # is acceptable. A production system might use streaming with a size guard.
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning

    if file_size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File too large ({file_size / (1024 * 1024):.1f}MB). Maximum allowed: {max_mb:.0f}MB.",
        )

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )


def save_upload(file: UploadFile, upload_dir: str) -> tuple[str, str]:
    """
    Save an uploaded file to disk with a unique, safe filename.

    Args:
        file: The uploaded file.
        upload_dir: Directory to save the file into.

    Returns:
        A tuple of (absolute_file_path, filename) where filename is the
        unique name on disk.
    """
    os.makedirs(upload_dir, exist_ok=True)

    ext = _get_extension(file.filename or "image.png")
    safe_filename = f"{uuid.uuid4().hex}.{ext}"
    file_path = os.path.join(upload_dir, safe_filename)

    try:
        with open(file_path, "wb") as f:
            content = file.file.read()
            f.write(content)
    except OSError as e:
        logger.error("Failed to save uploaded file: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file.",
        ) from e

    logger.info("Saved upload: %s (%d bytes)", safe_filename, len(content))
    return file_path, safe_filename


def delete_upload(file_path: str) -> bool:
    """
    Delete an uploaded file from disk.

    Returns True if the file was deleted, False if it didn't exist.
    """
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info("Deleted upload: %s", file_path)
            return True
        else:
            logger.warning("Upload file not found for deletion: %s", file_path)
            return False
    except OSError as e:
        logger.error("Failed to delete upload %s: %s", file_path, e)
        return False
