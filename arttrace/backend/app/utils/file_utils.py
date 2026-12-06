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
from pillow_heif import register_heif_opener

from analysis_engine.analyzer import normalize_image_mode

register_heif_opener()  # iPhone photos (HEIC/HEIF)

logger = logging.getLogger(__name__)

# Allowed image extensions (lowercase, without dot)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "heic", "heif"}

# Pillow formats accepted after reading the actual file contents.
# MPO is how Pillow reads many phone JPEGs (they carry a second, depth image).
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "HEIF"}

# Sources that are already lossy: the stored copy is a high-quality JPEG, which is
# about 15x faster to write than PNG and a third of the size for a 24 MP photo.
_LOSSY_FORMATS = {"JPEG", "MPO", "HEIF"}

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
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
                    detail="File is not a JPEG, PNG, WebP or HEIC image.",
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


def save_upload(file: UploadFile, upload_dir: str) -> tuple[str, str, Image.Image]:
    """
    Decode an uploaded image and save a clean copy to disk with a unique, safe name.

    The copy is re-encoded (PNG, or JPEG quality 95 for sources that were already
    JPEG/HEIC), which drops all metadata (EXIF, GPS, camera, author). EXIF rotation
    is applied first so the picture stays upright.

    Returns:
        (absolute_file_path, filename, image): the decoded image is handed to the
        analysis directly, so it measures the uploaded pixels, not the stored copy.

    Raises:
        HTTPException 400 if the image can't be decoded (e.g. a cut-off download),
        500 if it can't be written.
    """
    os.makedirs(upload_dir, exist_ok=True)

    try:
        with Image.open(file.file) as src:
            source_format = src.format
            src.load()
            try:
                img = ImageOps.exif_transpose(src)
            except Exception as e:  # broken EXIF must not lose an otherwise fine picture
                logger.info("Ignoring unreadable EXIF orientation: %s", e)
                img = src.copy()
            img = normalize_image_mode(img)
            # Pillow re-writes some of img.info on save (JPEG comments, PNG text):
            # keep only the colour profile so no author or device notes survive.
            icc = img.info.get("icc_profile")
            img.info = {"icc_profile": icc} if icc else {}
    except Exception as e:
        # verify() doesn't decode JPEG data, so a truncated JPEG only fails here
        logger.info("Upload could not be decoded: %s", e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The image is damaged or incomplete and could not be read. "
            "Try exporting or downloading it again.",
        ) from e

    as_jpeg = source_format in _LOSSY_FORMATS and img.mode in ("RGB", "L")
    safe_filename = f"{uuid.uuid4().hex}.{'jpg' if as_jpeg else 'png'}"
    file_path = os.path.join(upload_dir, safe_filename)
    try:
        if as_jpeg:
            img.save(file_path, format="JPEG", quality=95, subsampling=0)
        else:
            img.save(file_path, format="PNG", compress_level=3)
    except OSError as e:
        logger.error("Failed to save uploaded file: %s", e)
        delete_upload(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file.",
        ) from e

    logger.info("Saved upload: %s", safe_filename)
    return file_path, safe_filename, img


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
