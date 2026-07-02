import uuid
from pathlib import Path
import json
from uuid import UUID
import structlog
from app.core.config import settings
from app.db.database import fetchval
from app.services.file_service import generate_pdf_thumbnail_bytes
from app.services.imports.safe_fetch import safe_get

log = structlog.get_logger(__name__)

SYSTEM_USER_ID = '63ca44ae-2034-477d-a5a9-739f759816d9'
THUMBNAILS_DIR = Path("storage/thumbnails")


async def import_content(item: dict, prefetched_bytes: bytes | None = None) -> bool:
    """
    Import a scraped publication into the local database.

    PDFs are NOT stored on our server — we keep only a reference to the external
    PDF URL (opened/downloaded directly by the client). The PDF is optionally
    fetched transiently, in memory, solely to render a first-page thumbnail;
    those bytes are then discarded and only the small JPEG thumbnail is saved.

    ``prefetched_bytes`` lets a caller (e.g. the API-source ingester, which may
    have already fetched the PDF in memory for relevance detection) pass the
    bytes in to avoid a second download.
    """
    # Only the thumbnail directory is needed — documents are never stored.
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)

    pdf_url = item.get('file_path')
    db_file_path = pdf_url          # reference the external PDF as-is
    db_thumb_path = None
    file_size = None
    original_filename = None
    file_bytes = None

    # 1. Reference the external PDF and (optionally) obtain its bytes transiently
    #    in memory to render a thumbnail. We never persist the PDF to disk.
    if pdf_url:
        original_filename = Path(pdf_url).name[:255] or None
        is_pdf_file = pdf_url.lower().split("?")[0].endswith(".pdf")

        # Only PDFs get a server-rendered first-page thumbnail. Image documents
        # are referenced by their URL and displayed directly by the frontend, so
        # we don't fetch or thumbnail them here.
        if is_pdf_file:
            if prefetched_bytes is not None:
                file_bytes = prefetched_bytes
                file_size = len(prefetched_bytes)
            elif settings.IMPORT_GENERATE_THUMBNAILS:
                try:
                    r = safe_get(pdf_url, timeout=settings.IMPORT_THUMBNAIL_FETCH_TIMEOUT)
                    file_bytes = r.content
                    file_size = len(file_bytes)
                except Exception as exc:
                    log.warning("scraped_pdf_fetch_failed", url=pdf_url, error=str(exc))
                    file_bytes = None

    # 2. Extract page count + render first-page thumbnail (bytes discarded after)
    page_count = None
    if file_bytes:
        try:
            import fitz  # noqa: PLC0415
            _doc = fitz.open(stream=file_bytes, filetype="pdf")
            page_count = _doc.page_count
            _doc.close()
        except Exception:
            page_count = None
        try:
            thumb_bytes = await generate_pdf_thumbnail_bytes(file_bytes)
            if thumb_bytes:
                thumb_uuid = uuid.uuid4()
                thumb_filename = f"{thumb_uuid}.jpg"
                local_thumb_path = THUMBNAILS_DIR / thumb_filename
                db_thumb_path = f"/storage/thumbnails/{thumb_filename}"
                
                with open(local_thumb_path, "wb") as f:
                    f.write(thumb_bytes)
                    
                log.info("scraped_pdf_thumbnail_created", path=db_thumb_path)
        except Exception as exc:
            log.error("scraped_pdf_thumbnail_failed", error=str(exc))

    # 3. Save into local PostgreSQL
    try:
        meta = dict(item.get('scrape_metadata', {}) or {})
        if page_count:
            meta['page_count'] = page_count
        metadata_str = json.dumps(meta)
        
        # Ensure content type is one of: research_paper, journal, brochure.
        # Prefer an already-classified valid enum (from the heuristic
        # classifier); otherwise fall back to legacy keyword mapping.
        ctype_raw = item.get('content_type', 'brochure')
        if ctype_raw in ('research_paper', 'journal', 'brochure', 'notice'):
            content_type = ctype_raw
        else:
            content_type = 'brochure'
            if 'research' in ctype_raw.lower() or 'study' in ctype_raw.lower():
                content_type = 'research_paper'
            elif 'journal' in ctype_raw.lower():
                content_type = 'journal'

        new_id = await fetchval(
            """
            INSERT INTO content_items (
                title, abstract, content_type, submitted_by, tags, language,
                status, file_path, thumbnail_path, file_size_bytes, original_filename,
                metadata, published_at, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, NOW(), NOW(), NOW())
            RETURNING id
            """,
            item.get('title', 'Untitled'),
            item.get('abstract', ''),
            content_type,
            UUID(SYSTEM_USER_ID),
            item.get('tags', []),
            'en',
            'published',
            db_file_path,
            db_thumb_path,
            file_size,
            original_filename,
            metadata_str
        )
        # Returns the new content id (truthy) so callers can link it, or None
        # on failure (falsy) — preserving the previous bool-style semantics.
        return new_id
    except Exception as exc:
        log.error("scraped_import_db_failed", title=item.get('title'), error=str(exc))
        return None