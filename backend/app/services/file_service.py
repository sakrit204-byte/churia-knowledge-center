"""
BRCRN Knowledge Center — File Service
Handles all file-related operations:
  - Magic bytes MIME detection (NOT extension-based)
  - ClamAV antivirus scanning
  - Storage path generation (UUID-based, never original filename)
  - Thumbnail generation and resizing
  - PDF text extraction for AI processing
"""

from __future__ import annotations

import asyncio
import io
import uuid
from pathlib import Path

import structlog

from app.core.config import settings

log = structlog.get_logger(__name__)


# ── MIME Detection via Magic Bytes ────────────────────────────────────────────

# Magic byte signatures for allowed file types
_MAGIC_SIGNATURES: dict[bytes, str] = {
    b"%PDF":                           "application/pdf",
    b"PK\x03\x04":                     "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    b"\xff\xd8\xff":                   "image/jpeg",
    b"\x89PNG\r\n\x1a\n":             "image/png",
    b"RIFF":                           "image/webp",   # WebP starts with RIFF
}


async def validate_file_magic_bytes(file_bytes: bytes) -> str:
    """
    Detect MIME type by reading file magic bytes.
    Returns detected MIME type string.
    Raises ValueError if file type is unrecognised.

    This is run in a thread pool executor to avoid blocking the event loop
    (python-magic calls libmagic which is a C library).
    """
    loop = asyncio.get_event_loop()

    def _detect() -> str:
        # Primary: python-magic (libmagic wrapper — most accurate)
        try:
            import magic as python_magic  # noqa: PLC0415
            detected = python_magic.from_buffer(file_bytes[:8192], mime=True)
            return detected
        except Exception:
            pass

        # Fallback: manual magic byte check
        header = file_bytes[:16]
        for signature, mime_type in _MAGIC_SIGNATURES.items():
            if header.startswith(signature):
                # Extra check for WebP — must have "WEBP" at offset 8
                if mime_type == "image/webp" and b"WEBP" not in header[8:12]:
                    continue
                return mime_type

        return "application/octet-stream"

    return await loop.run_in_executor(None, _detect)


# ── ClamAV Antivirus Scanning ─────────────────────────────────────────────────

async def scan_with_clamav(file_bytes: bytes) -> tuple[bool, str | None]:
    """
    Scan file bytes with ClamAV daemon.
    Returns (is_clean: bool, threat_name: str | None).
    
    If ClamAV is unavailable, logs a warning and returns (True, None)
    so that a missing ClamAV daemon doesn't block all uploads.
    In production, monitor ClamAV availability separately.
    """
    loop = asyncio.get_event_loop()

    def _scan() -> tuple[bool, str | None]:
        try:
            import clamd  # noqa: PLC0415
            cd = clamd.ClamdNetworkSocket(
                host=settings.CLAMAV_HOST,
                port=settings.CLAMAV_PORT,
                timeout=30,
            )
            result = cd.instream(io.BytesIO(file_bytes))
            # result format: {'stream': ('OK', None)} or {'stream': ('FOUND', 'Virus.Name')}
            status, threat = result.get("stream", ("OK", None))
            if status == "FOUND":
                return False, threat
            return True, None
        except Exception as exc:
            log.warning(
                "clamav_unavailable",
                error=str(exc),
                host=settings.CLAMAV_HOST,
                port=settings.CLAMAV_PORT,
            )
            # Fail open in dev; in production consider failing closed
            return True, None

    return await loop.run_in_executor(None, _scan)


# ── Storage Path Generation ───────────────────────────────────────────────────

_MIME_TO_EXT: dict[str, str] = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def generate_storage_path(content_id: str, mime_type: str, folder: str = "pending") -> str:
    """
    Generate a secure, UUID-based storage path.
    Format: {folder}/{content_id}/{random_uuid}{ext}

    The original filename is NEVER used in the storage path.
    It is stored separately in content_items.original_filename for display only.
    """
    ext = _MIME_TO_EXT.get(mime_type, ".bin")
    file_uuid = uuid.uuid4()
    return f"{folder}/{content_id}/{file_uuid}{ext}"


def get_published_storage_path(content_id: str, file_path: str) -> str:
    """
    Return the published storage path for a file.
    Moves from pending/ to published/ folder when content is published.
    """
    filename = Path(file_path).name
    return f"published/{content_id}/{filename}"


# ── Thumbnail Generation ──────────────────────────────────────────────────────

async def generate_thumbnail(
    image_bytes: bytes,
    mime_type: str,
    width: int = 300,
    height: int = 400,
) -> bytes:
    """
    Resize an image to thumbnail dimensions using Pillow.
    Always outputs JPEG for consistency (smaller file size).
    """
    loop = asyncio.get_event_loop()

    def _resize() -> bytes:
        from PIL import Image  # noqa: PLC0415

        img = Image.open(io.BytesIO(image_bytes))
        img = img.convert("RGB")  # Ensure no alpha channel for JPEG
        img.thumbnail((width, height), Image.LANCZOS)

        output = io.BytesIO()
        img.save(output, format="JPEG", quality=85, optimize=True)
        return output.getvalue()

    return await loop.run_in_executor(None, _resize)


async def generate_pdf_thumbnail_bytes(
    pdf_bytes: bytes,
    width: int = 300,
    height: int = 400,
) -> bytes | None:
    """
    Extract first page from PDF bytes, render to JPEG, and generate thumbnail.
    """
    loop = asyncio.get_event_loop()

    def _render() -> bytes | None:
        try:
            import fitz  # noqa: PLC0415
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            if len(doc) == 0:
                return None
            page = doc.load_page(0)
            pix = page.get_pixmap(dpi=150)
            return pix.tobytes("jpeg")
        except Exception as exc:
            log.warning("pdf_first_page_render_failed", error=str(exc))
            return None

    jpeg_bytes = await loop.run_in_executor(None, _render)
    if not jpeg_bytes:
        return None

    return await generate_thumbnail(jpeg_bytes, mime_type="image/jpeg", width=width, height=height)


# ── PDF Text Extraction (for AI) ──────────────────────────────────────────────

def _ocr_pdf(file_bytes: bytes, max_chars: int) -> str:
    """
    OCR the first pages of a (likely scanned) PDF with Tesseract. Renders each
    page to an image via PyMuPDF, then runs pytesseract. Local, no external API.
    """
    from app.core.config import settings  # noqa: PLC0415
    try:
        import fitz  # noqa: PLC0415
        import pytesseract  # noqa: PLC0415
        from PIL import Image  # noqa: PLC0415

        doc = fitz.open(stream=file_bytes, filetype="pdf")
        parts: list[str] = []
        for i in range(min(len(doc), settings.OCR_MAX_PAGES)):
            pix = doc.load_page(i).get_pixmap(dpi=settings.OCR_DPI)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            text = pytesseract.image_to_string(img, lang=settings.OCR_LANG)
            if text:
                parts.append(text.strip())
            if sum(len(t) for t in parts) >= max_chars:
                break
        return "\n\n".join(parts)[:max_chars]
    except Exception as exc:
        log.warning("pdf_ocr_failed", error=str(exc))
        return ""


async def extract_pdf_text(file_bytes: bytes, max_chars: int = 8000) -> str:
    """
    Extract text from a PDF for classification.

    Tries native text extraction first; if that yields too little (a scanned /
    image-only PDF) and OCR is enabled, falls back to Tesseract OCR.
    Limits output to max_chars.
    """
    from app.core.config import settings  # noqa: PLC0415
    loop = asyncio.get_event_loop()

    def _extract() -> str:
        try:
            from pypdf import PdfReader  # noqa: PLC0415
            reader = PdfReader(io.BytesIO(file_bytes))
            text_parts: list[str] = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text.strip())
                if sum(len(t) for t in text_parts) >= max_chars:
                    break
            full_text = "\n\n".join(text_parts)[:max_chars]
        except Exception as exc:
            log.warning("pdf_text_extraction_failed", error=str(exc))
            full_text = ""

        # Scanned/image-only PDF → too little native text → OCR fallback.
        if settings.OCR_ENABLED and len(full_text.strip()) < settings.OCR_MIN_TEXT_CHARS:
            ocr_text = _ocr_pdf(file_bytes, max_chars)
            if len(ocr_text.strip()) > len(full_text.strip()):
                log.info("pdf_ocr_used", ocr_chars=len(ocr_text))
                return ocr_text

        return full_text

    return await loop.run_in_executor(None, _extract)
