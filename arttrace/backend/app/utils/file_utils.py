"""
ArtTrace file handling utilities.

Provides validation, safe saving, and cleanup for uploaded image files.
"""

import logging
import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Allowed image extensions (lowercase, without dot)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

# Pillow formats accepted after reading the actual file contents
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


def _get_extension(filename: str) -> str:
    """Extract the lowercase file extension without the leading dot."""
    return Path(filename).suffix.lstrip(".").lower()


def validate_image_file(file: UploadFile, max_bytes: int, max_pixels: int) -> None:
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

    # Check the real contents, not just the name: must be a genuine image of a
    # sane pixel count (a few MB of JPEG can otherwise decode to GBs of RAM).
    try:
        with Image.open(file.file) as img:
            if img.format not in ALLOWED_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File is not a JPEG, PNG or WebP image.",
                )
            width, height = img.size
            if width * height > max_pixels:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Image too large ({width}x{height}). Maximum is {max_pixels:,} pixels.",
                )
            img.verify()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is not a valid image.",
        ) from e
    finally:
        file.file.seek(0)


def save_upload(file: UploadFile, upload_dir: str) -> tuple[str, str]:
    """
    Save an uploaded image to disk with a unique, safe filename.

    The image is decoded and re-encoded as lossless PNG, which drops all
    metadata (EXIF, GPS, camera, author) while keeping the exact pixels the
    analysis sees. EXIF rotation is applied first so the picture stays upright.

    Args:
        file: The uploaded file.
        upload_dir: Directory to save the file into.

    Returns:
        A tuple of (absolute_file_path, filename) where filename is the
        unique name on disk.
    """
    os.makedirs(upload_dir, exist_ok=True)

    safe_filename = f"{uuid.uuid4().hex}.png"
    file_path = os.path.join(upload_dir, safe_filename)

    try:
        with Image.open(file.file) as src:
            img = ImageOps.exif_transpose(src)
            if img.mode not in ("RGB", "RGBA", "L", "LA"):
                has_alpha = "A" in img.getbands() or "transparency" in img.info
                img = img.convert("RGBA" if has_alpha else "RGB")
            img.save(file_path, format="PNG")
    except OSError as e:
        logger.error("Failed to save uploaded file: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file.",
        ) from e

    logger.info("Saved upload: %s", safe_filename)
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
