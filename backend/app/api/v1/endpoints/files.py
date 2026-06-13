"""
BRCRN Knowledge Center — File Upload Endpoints
Local storage replacement for Supabase. Saves files and thumbnails locally.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
import uuid
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status, Request

from app.api.deps import (
    get_client_ip,
    get_current_user,
    require_operator,
    require_publisher,
)
from app.core.config import settings
from app.db.database import execute, fetchrow
from app.schemas.schemas import FileUploadResponse, UserProfile, UserRole
from app.services.audit_service import log_audit_event
from app.services.file_service import (
    validate_file_magic_bytes,
    scan_with_clamav,
    generate_storage_path,
    generate_thumbnail,
    generate_pdf_thumbnail_bytes,
)

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/files", tags=["File Upload"])

DOCUMENTS_DIR = Path("storage/documents")
THUMBNAILS_DIR = Path("storage/thumbnails")


# ── Document Upload ───────────────────────────────────────────────────────────

@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a document file and link it to a content item",
)
async def upload_document(
    content_id: Annotated[uuid.UUID | None, Form(description="UUID of the content draft to attach this file to")] = None,
    request: Request,
    file: UploadFile = File(..., description="PDF or DOCX file (max 50MB)"),
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    publisher_guard: UserProfile = Depends(require_publisher),
):
    # Ensure local storage directories exist
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)

    # ── Step 1: Size check (before reading full body) ────────────────────────
    content_length = file.size  # set by FastAPI from Content-Length
    if content_length and content_length > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is {settings.MAX_FILE_SIZE_MB}MB.",
        )

    # ── Step 2: Read file into memory ────────────────────────────────────────
    file_bytes = await file.read()
    actual_size = len(file_bytes)

    if actual_size > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is {settings.MAX_FILE_SIZE_MB}MB.",
        )

    if actual_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # ── Step 3: Magic bytes MIME validation ──────────────────────────────────
    detected_mime = await validate_file_magic_bytes(file_bytes)

    if detected_mime not in settings.allowed_mime_types_list:
        log.warning(
            "file_upload_rejected_mime",
            detected_mime=detected_mime,
            filename=file.filename,
            user=str(current_user.id),
        )
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File type '{detected_mime}' is not allowed. Accepted: PDF, DOCX, JPEG, PNG, WebP.",
        )

    # ── Step 4: ClamAV antivirus scan ────────────────────────────────────────
    if settings.CLAMAV_ENABLED:
        is_clean, threat_name = await scan_with_clamav(file_bytes)
        if not is_clean:
            log.error(
                "file_upload_virus_detected",
                threat=threat_name,
                filename=file.filename,
                user=str(current_user.id),
            )
            await log_audit_event(
                actor_id=current_user.id,
                action="FILE_UPLOAD_VIRUS_DETECTED",
                new_value={
                    "filename": file.filename,
                    "threat": threat_name,
                    "content_id": str(content_id),
                },
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File rejected: malicious content detected.",
            )

    # ── Step 5: Verify the user owns the content item ────────────────────────
    content = None
    if content_id:
        content = await fetchrow(
            "SELECT id, submitted_by, status, file_path, thumbnail_path FROM content_items WHERE id = $1 AND deleted_at IS NULL",
            content_id
        )

        if not content:
            raise HTTPException(status_code=404, detail="Content item not found")

        # Operators can upload to any content; publishers only to their own
        if current_user.role == UserRole.PUBLISHER:
            if content["submitted_by"] != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only upload files to your own content",
                )
            if content["status"] not in ("draft", "revision_requested"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="You can only replace files on draft or revision-requested content",
                )

    # ── Step 6: Generate UUID-based filename ─────────────────────────────────
    # Never use original filename to save on disk — security risk
    mime_to_ext = {
        "application/pdf": ".pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }
    ext = mime_to_ext.get(detected_mime, ".bin")
    unique_filename = f"{uuid.uuid4()}{ext}"
    local_file_path = DOCUMENTS_DIR / unique_filename
    db_file_path = f"/storage/documents/{unique_filename}"

    # ── Step 7: Delete old file if exists ────────────────────────────────────
    if content and content.get("file_path"):
        # Strip leading slash to get relative path
        old_path = Path(content["file_path"].lstrip("/"))
        if old_path.exists():
            try:
                old_path.unlink()
            except Exception as exc:
                log.warning("old_file_delete_failed", path=str(old_path), error=str(exc))

    # ── Step 8: Save to local storage ────────────────────────────────────────
    try:
        with open(local_file_path, "wb") as f:
            f.write(file_bytes)
    except Exception as exc:
        log.error("file_upload_local_storage_failed", error=str(exc), path=str(local_file_path))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="File storage failed. Please try again.",
        ) from exc

    # ── Step 9: Update content_items record ──────────────────────────────────
    if content_id:
        await execute(
            """
            UPDATE content_items
            SET file_path = $1, file_size_bytes = $2, original_filename = $3
            WHERE id = $4
            """,
            db_file_path,
            actual_size,
            file.filename[:255] if file.filename else "unnamed",
            content_id,
        )

    # ── Step 9.5: Auto-Generate PDF Thumbnail if PDF ────────────────────────
    thumbnail_url = None
    if detected_mime == "application/pdf":
        try:
            thumb_bytes = await generate_pdf_thumbnail_bytes(file_bytes)
            if thumb_bytes:
                # Delete old thumbnail if exists
                if content and content.get("thumbnail_path"):
                    old_thumb = Path(content["thumbnail_path"].lstrip("/"))
                    if old_thumb.exists():
                        try:
                            old_thumb.unlink()
                        except Exception:
                            pass

                thumb_filename = f"{uuid.uuid4()}.jpg"
                local_thumb_path = THUMBNAILS_DIR / thumb_filename
                db_thumb_path = f"/storage/thumbnails/{thumb_filename}"

                with open(local_thumb_path, "wb") as f:
                    f.write(thumb_bytes)

                if content_id:
                    await execute(
                        "UPDATE content_items SET thumbnail_path = $1 WHERE id = $2",
                        db_thumb_path,
                        content_id,
                    )
                thumbnail_url = db_thumb_path
                log.info("pdf_thumbnail_auto_generated", content_id=str(content_id) if content_id else None, path=db_thumb_path)
        except Exception as exc:
            log.error("pdf_thumbnail_generation_failed", content_id=str(content_id) if content_id else None, error=str(exc))

    # ── Step 10: Audit log ────────────────────────────────────────────────────
    await log_audit_event(
        actor_id=current_user.id,
        action="FILE_UPLOADED",
        target_table="content_items",
        target_id=content_id,
        new_value={
            "storage_path": db_file_path,
            "size_bytes": actual_size,
            "mime_type": detected_mime,
            "original_filename": file.filename,
        },
        ip_address=get_client_ip(request),
    )

    log.info(
        "file_uploaded",
        content_id=str(content_id),
        path=db_file_path,
        size=actual_size,
        mime=detected_mime,
        user=str(current_user.id),
    )

    return FileUploadResponse(
        file_path=db_file_path,
        file_size_bytes=actual_size,
        original_filename=file.filename or "unnamed",
        mime_type=detected_mime,
        content_id=content_id,
    )


# ── Thumbnail Upload ──────────────────────────────────────────────────────────

@router.post(
    "/upload/thumbnail",
    summary="Upload a thumbnail image for a content item — Operator+",
    dependencies=[Depends(require_operator)],
)
async def upload_thumbnail(
    content_id: Annotated[uuid.UUID, Form()],
    file: UploadFile = File(...),
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
):
    ALLOWED_THUMBNAIL_MIMES = {"image/jpeg", "image/png", "image/webp"}
    MAX_THUMBNAIL_BYTES = 5 * 1024 * 1024  # 5 MB

    THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)

    file_bytes = await file.read()
    if len(file_bytes) > MAX_THUMBNAIL_BYTES:
        raise HTTPException(status_code=413, detail="Thumbnail too large. Max 5MB.")

    detected_mime = await validate_file_magic_bytes(file_bytes)
    if detected_mime not in ALLOWED_THUMBNAIL_MIMES:
        raise HTTPException(
            status_code=415,
            detail="Thumbnail must be JPEG, PNG, or WebP.",
        )

    # Fetch content details to clear old thumbnail
    content = await fetchrow(
        "SELECT id, thumbnail_path FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    if content.get("thumbnail_path"):
        old_thumb = Path(content["thumbnail_path"].lstrip("/"))
        if old_thumb.exists():
            try:
                old_thumb.unlink()
            except Exception:
                pass

    # Resize to standard dimensions (300×400)
    thumb_bytes = await generate_thumbnail(file_bytes, detected_mime, width=300, height=400)

    thumb_filename = f"{uuid.uuid4()}.jpg"
    local_thumb_path = THUMBNAILS_DIR / thumb_filename
    db_thumb_path = f"/storage/thumbnails/{thumb_filename}"

    try:
        with open(local_thumb_path, "wb") as f:
            f.write(thumb_bytes)
    except Exception as exc:
        log.error("thumbnail_upload_failed", error=str(exc))
        raise HTTPException(status_code=500, detail="Thumbnail storage failed.")

    await execute(
        "UPDATE content_items SET thumbnail_path = $1 WHERE id = $2",
        db_thumb_path,
        content_id,
    )

    return {"success": True, "thumbnail_url": db_thumb_path}


# ── Delete File ───────────────────────────────────────────────────────────────

@router.delete(
    "/{content_id}/file",
    summary="Remove file from content item — Operator+",
    dependencies=[Depends(require_operator)],
)
async def delete_file(
    content_id: uuid.UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    request: Request = None,
):
    content = await fetchrow(
        "SELECT file_path, status FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )

    if not content or not content.get("file_path"):
        raise HTTPException(status_code=404, detail="No file found for this content item")

    file_path = content["file_path"]

    # Delete on disk
    disk_path = Path(file_path.lstrip("/"))
    if disk_path.exists():
        try:
            disk_path.unlink()
        except Exception as exc:
            log.warning("file_delete_on_disk_failed", path=str(disk_path), error=str(exc))

    await execute(
        """
        UPDATE content_items
        SET file_path = NULL, file_size_bytes = NULL, original_filename = NULL
        WHERE id = $1
        """,
        content_id,
    )

    await log_audit_event(
        actor_id=current_user.id,
        action="FILE_DELETED",
        target_table="content_items",
        target_id=content_id,
        old_value={"file_path": file_path},
        ip_address=get_client_ip(request),
    )

    return {"success": True, "message": "File deleted"}
