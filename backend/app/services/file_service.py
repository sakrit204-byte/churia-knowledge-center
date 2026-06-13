"""
BRCRN Knowledge Center — File Service
Provides secure file upload validation (magic bytes signature checks) and auto-thumbnail extraction.
"""

from __future__ import annotations

import io
import os
import uuid
from pathlib import Path
import structlog
from fastapi import UploadFile, HTTPException, status
from PIL import Image

# Import PyMuPDF (fitz)
try:
    import fitz
except ImportError:
    fitz = None

from app.core.config import settings

log = structlog.get_logger(__name__)

# Base storage directories relative to the backend root or absolute
STORAGE_DIR = Path("storage")
DOCUMENTS_DIR = STORAGE_DIR / "documents"
THUMBNAILS_DIR = STORAGE_DIR / "thumbnails"

# Ensure folders exist
DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


# Magic bytes signatures
# PDF: %PDF-
# DOCX: PK\x03\x04 (standard zip archive header)
# PNG: \x89PNG\r\n\x1a\n
# JPEG: \xff\xd8\xff
# WEBP: RIFF....WEBP (RIFF header + WEBP signature)
SIGNATURES = {
    "application/pdf": [b"%PDF"],
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [b"PK\x03\x04"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/jpeg": [b"\xff\xd8\xff"],
}


def verify_magic_bytes(content: bytes, claimed_mime: str) -> bool:
    """Check if the start of the file matches known magic bytes for the mime type."""
    if claimed_mime == "image/webp":
        return content.startswith(b"RIFF") and b"WEBP" in content[8:16]

    expected_prefixes = SIGNATURES.get(claimed_mime)
    if not expected_prefixes:
        # If no signature checks are registered, we allow it if it is in settings.allowed_mime_types
        return claimed_mime in settings.allowed_mime_types_list

    for prefix in expected_prefixes:
        if content.startswith(prefix):
            return True
    return False


async def validate_and_save_upload(
    upload_file: UploadFile,
    actor_id: uuid.UUID | None = None
) -> tuple[str, str | None]:
    """
    Validates file size, mime type, and magic bytes signature.
    Saves the file to local storage.
    If the file is a PDF, automatically extracts page 0 and saves it as a thumbnail.
    Returns: (file_path, thumbnail_path)
    """
    # 1. Validate file size
    # We must check size. We can read chunk by chunk or read up to max size.
    file_bytes = await upload_file.read()
    # Reset read pointer
    await upload_file.seek(0)

    if len(file_bytes) > settings.max_file_size_bytes:
        log.warning(
            "upload_rejected_file_too_large",
            filename=upload_file.filename,
            size=len(file_bytes)
        )
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum upload limit of {settings.MAX_FILE_SIZE_MB}MB.",
        )

    # 2. Validate mime type
    mime_type = upload_file.content_type
    if not mime_type or mime_type not in settings.allowed_mime_types_list:
        log.warning("upload_rejected_invalid_mime", filename=upload_file.filename, mime=mime_type)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{mime_type}' is not supported.",
        )

    # 3. Verify magic bytes signature
    if not verify_magic_bytes(file_bytes, mime_type):
        log.warning(
            "upload_rejected_magic_bytes_mismatch",
            filename=upload_file.filename,
            mime=mime_type
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content signature mismatch. The file may be corrupted or disguised.",
        )

    # Optional ClamAV scan placeholder
    if settings.CLAMAV_ENABLED:
        # Log ClamAV scan (skipped in this dev environment unless running)
        log.info("clamav_scan_skipped", filename=upload_file.filename)

    # 4. Generate unique filename and save to storage
    file_extension = Path(upload_file.filename or "file").suffix
    if not file_extension:
        # Fallback extension
        if mime_type == "application/pdf":
            file_extension = ".pdf"
        elif mime_type == "image/png":
            file_extension = ".png"
        elif mime_type == "image/jpeg":
            file_extension = ".jpg"
        elif mime_type == "image/webp":
            file_extension = ".webp"
        else:
            file_extension = ".bin"

    unique_filename = f"{uuid.uuid4()}{file_extension}"
    target_path = DOCUMENTS_DIR / unique_filename

    try:
        with open(target_path, "wb") as f:
            f.write(file_bytes)
    except Exception as exc:
        log.error("file_write_failed", path=str(target_path), error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to write file to local disk.",
        ) from exc

    # 5. Extract thumbnail if PDF
    thumbnail_path = None
    if mime_type == "application/pdf":
        try:
            thumbnail_path = generate_pdf_thumbnail(target_path)
        except Exception as exc:
            log.warning("thumbnail_generation_failed", file=str(target_path), error=str(exc))

    log.info(
        "file_uploaded_successfully",
        filename=upload_file.filename,
        stored_name=unique_filename,
        has_thumbnail=thumbnail_path is not None,
    )

    # Return paths relative to backend directory for DB storage
    return str(target_path.as_posix()), str(thumbnail_path.as_posix()) if thumbnail_path else None


def generate_pdf_thumbnail(pdf_path: Path) -> Path | None:
    """Extract page 0 of a PDF file, resize to 300px width (maintaining aspect ratio), and save as JPEG."""
    if fitz is None:
        log.warning("pymupdf_not_installed_skipping_thumbnail")
        return None

    try:
        # Open document
        doc = fitz.open(pdf_path)
        if len(doc) == 0:
            log.warning("pdf_has_no_pages", path=str(pdf_path))
            return None

        # Load first page
        page = doc.load_page(0)
        
        # Render page to a pixmap (using a zoom matrix for higher quality, then resize with Pillow)
        zoom = 2.0  # scale factor
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        
        # Load pixmap data into Pillow
        img_data = pix.tobytes("png")
        img = Image.open(io.BytesIO(img_data))
        
        # Calculate aspect ratio resize (e.g. target width 300px)
        target_width = 300
        w_percent = target_width / float(img.size[0])
        target_height = int(float(img.size[1]) * float(w_percent))
        
        # Resize image using LANCZOS
        img_resized = img.resize((target_width, target_height), Image.Resampling.LANCZOS)
        
        # Save thumbnail to disk
        thumbnail_filename = f"{pdf_path.stem}_thumb.jpg"
        target_thumb_path = THUMBNAILS_DIR / thumbnail_filename
        
        # Save as JPEG
        img_resized.convert("RGB").save(target_thumb_path, "JPEG", quality=85)
        
        doc.close()
        log.info("pdf_thumbnail_generated", pdf=str(pdf_path), thumb=str(target_thumb_path))
        return target_thumb_path
    except Exception as exc:
        log.error("failed_to_generate_pdf_thumbnail", path=str(pdf_path), error=str(exc))
        return None
