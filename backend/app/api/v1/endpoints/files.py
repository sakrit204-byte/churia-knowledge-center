"""
BRCRN Knowledge Center — File Upload Endpoints
Exposes endpoint to upload research papers and documents securely.
"""

from __future__ import annotations

from typing import Annotated
import structlog
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status

from app.api.deps import get_current_user, require_publisher
from app.schemas.schemas import FileUploadResponse, UserProfile
from app.services.file_service import validate_and_save_upload

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/files", tags=["Files"])


@router.post(
    "/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a publication document (PDF/DOCX/Images)",
)
async def upload_file(
    file: UploadFile = File(...),
    current_user: Annotated[UserProfile, Depends(require_publisher)] = None,
):
    """
    Handles PDF/DOCX/Image uploads.
    Performs file size validation, mime validation, and magic bytes verification.
    If PDF, automatically renders page 0 to a local thumbnail.
    """
    log.info(
        "file_upload_received",
        filename=file.filename,
        user_id=str(current_user.id),
        role=current_user.role.value,
    )

    try:
        file_path, thumbnail_path = await validate_and_save_upload(
            file,
            actor_id=current_user.id
        )
        
        # Read file size
        # We can seek back or read from path
        size_bytes = 0
        try:
            import os
            size_bytes = os.path.getsize(file_path)
        except Exception:
            pass

        return FileUploadResponse(
            file_path=file_path,
            thumbnail_path=thumbnail_path,
            original_filename=file.filename or "uploaded_file",
            file_size_bytes=size_bytes,
        )

    except HTTPException as he:
        raise he
    except Exception as exc:
        log.error("file_upload_failed", filename=file.filename, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while processing the upload.",
        ) from exc
