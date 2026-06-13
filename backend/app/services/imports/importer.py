import uuid
import requests
from pathlib import Path
import json
from uuid import UUID
import structlog
from app.db.database import execute
from app.services.file_service import generate_pdf_thumbnail_bytes

log = structlog.get_logger(__name__)

SYSTEM_USER_ID = '63ca44ae-2034-477d-a5a9-739f759816d9'
DOCUMENTS_DIR = Path("storage/documents")
THUMBNAILS_DIR = Path("storage/thumbnails")


async def import_content(item: dict) -> bool:
    """
    Import a scraped publication into local database and storage.
    Downloads the PDF, generates a thumbnail, and writes records to PostgreSQL.
    """
    # Ensure directories exist
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)

    pdf_url = item.get('file_path')
    db_file_path = None
    db_thumb_path = None
    file_size = None
    original_filename = None
    file_bytes = None

    # 1. Download PDF if URL is present
    if pdf_url:
        log.info("downloading_scraped_pdf", url=pdf_url)
        try:
            r = requests.get(pdf_url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=40)
            r.raise_for_status()
            file_bytes = r.content
            file_size = len(file_bytes)
            original_filename = Path(pdf_url).name[:255]
            
            # Save file locally
            file_uuid = uuid.uuid4()
            unique_filename = f"{file_uuid}.pdf"
            local_file_path = DOCUMENTS_DIR / unique_filename
            db_file_path = f"/storage/documents/{unique_filename}"
            
            with open(local_file_path, "wb") as f:
                f.write(file_bytes)
                
            log.info("scraped_pdf_saved_locally", path=db_file_path)
        except Exception as exc:
            log.error("scraped_pdf_download_failed", url=pdf_url, error=str(exc))
            # Continue importing metadata even if PDF download fails

    # 2. Render first page PDF thumbnail
    if file_bytes:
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
        metadata_str = json.dumps(item.get('scrape_metadata', {}))
        
        # Ensure content type is one of: research_paper, journal, brochure
        ctype_raw = item.get('content_type', 'brochure')
        content_type = 'brochure'
        if 'research' in ctype_raw.lower() or 'study' in ctype_raw.lower():
            content_type = 'research_paper'
        elif 'journal' in ctype_raw.lower():
            content_type = 'journal'

        await execute(
            """
            INSERT INTO content_items (
                title, abstract, content_type, submitted_by, tags, language,
                status, file_path, thumbnail_path, file_size_bytes, original_filename,
                metadata, published_at, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, NOW(), NOW(), NOW())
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
        return True
    except Exception as exc:
        log.error("scraped_import_db_failed", title=item.get('title'), error=str(exc))
        return False