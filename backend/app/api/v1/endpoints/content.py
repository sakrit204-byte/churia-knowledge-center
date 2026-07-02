"""
BRCRN Knowledge Center — Content Endpoints
Local database integration using asyncpg, replacing Supabase.
"""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID, uuid4
from typing import Annotated
from datetime import datetime, time, timedelta

import structlog
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)

from app.api.deps import (
    get_client_ip,
    get_current_user,
    require_operator,
    require_publisher,
    require_superadmin,
    verify_content_ownership_or_admin,
)

from app.core.config import settings

from app.core.security import (
    validate_bypass_confirmation,
)

from app.db.database import (
    execute,
    fetch,
    fetchrow,
    fetchval,
    transaction,
)

from app.schemas.schemas import (
    BypassReviewRequest,
    ContentAdminListResponse,
    ContentItemAdmin,
    ContentItemPublic,
    ContentListResponse,
    ContentStatus,
    ContentType,
    Language,
    PaginatedMeta,
    SubmitContentRequest,
    UpdateContentRequest,
    UserProfile,
    UserRole,
    UserPublicProfile,
)

from app.services.audit_service import (
    log_audit_event,
)

from app.services.email_service import (
    notify_reviewers_new_submission,
    notify_bypass_used,
)

from app.services.converters import convert_docx_to_pdf
from app.services.file_service import generate_pdf_thumbnail_bytes

log = structlog.get_logger(__name__)

# ─────────────────────────────────────────────
# ROUTERS
# ─────────────────────────────────────────────

public_router = APIRouter(
    prefix="/content",
    tags=["Content — Public"],
)

admin_router = APIRouter(
    prefix="/admin/content",
    tags=["Content — Admin"],
)


# ─────────────────────────────────────────────
# UTILS & HELPERS
# ─────────────────────────────────────────────

def get_bypass_window_status() -> dict:
    """
    Returns active bypass window status.
    Bypass window is open daily from 12:00 to 13:00 server local time.
    """
    now = datetime.now()
    today = now.date()
    
    start_time = time(12, 0)
    end_time = time(13, 0)
    
    window_start = datetime.combine(today, start_time)
    window_end = datetime.combine(today, end_time)
    
    if window_start <= now <= window_end:
        is_active = True
        time_remaining_seconds = int((window_end - now).total_seconds())
    else:
        is_active = False
        if now < window_start:
            time_remaining_seconds = int((window_start - now).total_seconds())
        else:
            tomorrow_start = datetime.combine(today + timedelta(days=1), start_time)
            time_remaining_seconds = int((tomorrow_start - now).total_seconds())
            
    return {
        "is_active": is_active,
        "start_time": "12:00",
        "end_time": "13:00",
        "time_remaining_seconds": max(0, time_remaining_seconds),
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S")
    }


async def _fetch_authors(author_ids: list[UUID] | None) -> list[UserPublicProfile]:
    if not author_ids:
        return []
    rows = await fetch(
        "SELECT id, full_name, organization FROM users WHERE id = ANY($1::uuid[]) AND deleted_at IS NULL",
        author_ids
    )
    return [
        UserPublicProfile(
            id=row["id"],
            full_name=row["full_name"],
            organization=row.get("organization")
        )
        for row in rows
    ]


def _storage_url(path: str | None) -> str | None:
    """
    Build a client-loadable URL for a file served from the /storage mount.
    Stored paths look like "/storage/documents/<uuid>.pdf". When
    PUBLIC_BACKEND_URL is configured we return an absolute URL (needed when the
    frontend runs on a different origin); otherwise the relative path is kept.
    """
    if not path:
        return None
    # Scraped documents reference an external PDF URL — return it untouched.
    if path.startswith("http://") or path.startswith("https://"):
        return path
    base = settings.public_backend_base
    if not base:
        return path
    return f"{base}{path}" if path.startswith("/") else f"{base}/{path}"


async def _row_to_public(row: dict) -> ContentItemPublic:
    author_ids = row.get("author_ids") or []
    authors = await _fetch_authors(author_ids)
    
    meta_val = row.get("metadata")
    metadata_dict = {}
    if meta_val:
        if isinstance(meta_val, str):
            try:
                metadata_dict = json.loads(meta_val)
            except Exception:
                pass
        elif isinstance(meta_val, dict):
            metadata_dict = meta_val

    return ContentItemPublic(
        id=row["id"],
        title=row["title"],
        abstract=row.get("abstract"),
        content_type=ContentType(row["content_type"]),
        tags=row.get("tags") or [],
        language=Language(row.get("language", "en")),
        publication_year=row.get("publication_year"),
        view_count=row.get("view_count", 0),
        download_count=row.get("download_count", 0),
        is_featured=row.get("is_featured", False),
        ai_summary=row.get("ai_summary"),
        published_at=row.get("published_at"),
        metadata=metadata_dict,
        thumbnail_url=_storage_url(row.get("thumbnail_path")),
        file_url=_storage_url(row.get("file_path")),
        authors=authors,
    )


async def _row_to_admin(row: dict) -> ContentItemAdmin:
    pub = await _row_to_public(row)
    return ContentItemAdmin(
        **pub.model_dump(),
        status=ContentStatus(row["status"]),
        submitted_by=row["submitted_by"],
        bypass_review=row.get("bypass_review", False),
        bypassed_by=row.get("bypassed_by"),
        bypass_reason=row.get("bypass_reason"),
        file_path=row.get("file_path"),
        thumbnail_path=row.get("thumbnail_path"),
        file_size_bytes=row.get("file_size_bytes"),
        original_filename=row.get("original_filename"),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        submitted_at=row.get("submitted_at"),
        deleted_at=row.get("deleted_at"),
    )


async def _get_published_item_or_404(content_id: UUID) -> dict:
    row = await fetchrow(
        "SELECT * FROM content_items WHERE id = $1 AND status = 'published' AND deleted_at IS NULL",
        content_id
    )
    if not row:
        raise HTTPException(
            status_code=404,
            detail="Content not found",
        )
    return dict(row)


async def _get_any_item_or_404(content_id: UUID) -> dict:
    row = await fetchrow(
        "SELECT * FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )
    if not row:
        raise HTTPException(
            status_code=404,
            detail="Content not found",
        )
    return dict(row)


# ─────────────────────────────────────────────
# PUBLIC CONTENT ENDPOINTS
# ─────────────────────────────────────────────

@public_router.get(
    "",
    response_model=ContentListResponse,
    summary="List all published content items",
)
async def list_published_content(
    q: str | None = Query(default=None),
    content_type: ContentType | None = Query(default=None),
    language: Language | None = Query(default=None),
    year_from: int | None = Query(default=None),
    year_to: int | None = Query(default=None),
    tags: list[str] | None = Query(default=None),
    sort_by: str = Query(default="published_at"),
    sort_dir: str = Query(default="desc"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    conditions = ["status = 'published'", "deleted_at IS NULL"]
    params = []

    if q:
        params.append(f"%{q}%")
        conditions.append(f"(title ILIKE ${len(params)} OR abstract ILIKE ${len(params)})")

    if content_type:
        params.append(content_type.value)
        conditions.append(f"content_type = ${len(params)}")

    if language:
        params.append(language.value)
        conditions.append(f"language = ${len(params)}")

    if year_from:
        params.append(year_from)
        conditions.append(f"publication_year >= ${len(params)}")

    if year_to:
        params.append(year_to)
        conditions.append(f"publication_year <= ${len(params)}")

    if tags:
        params.append(tags)
        conditions.append(f"tags && ${len(params)}")

    where_clause = " AND ".join(conditions)
    count_query = f"SELECT COUNT(*) FROM content_items WHERE {where_clause}"
    total = await fetchval(count_query, *params) or 0

    allowed_sort_cols = {"published_at", "view_count", "download_count", "publication_year"}
    sort_col = sort_by if sort_by in allowed_sort_cols else "published_at"
    sort_direction = "DESC" if sort_dir.lower() == "desc" else "ASC"

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM content_items
        WHERE {where_clause}
        ORDER BY {sort_col} {sort_direction}
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)

    items = []
    for r in rows:
        items.append(await _row_to_public(dict(r)))

    return ContentListResponse(
        items=items,
        meta=PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


@public_router.get(
    "/{content_id}",
    response_model=ContentItemPublic,
    summary="Get details of a single published content item",
)
async def get_published_item(content_id: UUID):
    row = await _get_published_item_or_404(content_id)
    return await _row_to_public(row)


@public_router.post(
    "/{content_id}/view",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Increment view count for a content item",
)
async def increment_view(content_id: UUID):
    # Verify first
    await _get_published_item_or_404(content_id)
    await execute(
        "UPDATE content_items SET view_count = view_count + 1 WHERE id = $1",
        content_id
    )


@public_router.post(
    "/{content_id}/download",
    summary="Get download details and increment download count",
)
async def get_download_url(content_id: UUID):
    row = await _get_published_item_or_404(content_id)

    if not row.get("file_path"):
        raise HTTPException(
            status_code=404,
            detail="No file attached to this content item",
        )

    await execute(
        "UPDATE content_items SET download_count = download_count + 1 WHERE id = $1",
        content_id
    )

    return {
        "download_url": row["file_path"],
        "expires_in": 3600,
        "original_filename": row.get("original_filename"),
    }


# ─────────────────────────────────────────────
# ADMIN / MANAGEMENT ENDPOINTS
# ─────────────────────────────────────────────

@admin_router.get(
    "/bypass-status",
    summary="Check current bypass window status and countdown metrics",
)
async def get_bypass_status_endpoint(
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    operator_guard: UserProfile = Depends(require_operator),
):
    """Returns the Operator daily 1-hour bypass window status."""
    return get_bypass_window_status()


@admin_router.post(
    "",
    response_model=ContentItemAdmin,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new content item draft",
)
async def submit_new_content(
    body: SubmitContentRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
    _pub: Annotated[UserProfile, Depends(require_publisher)] = None,
):
    metadata_json = json.dumps(body.metadata)

    row = await fetchrow(
        """
        INSERT INTO content_items (
            title, abstract, content_type, submitted_by, author_ids, tags, language,
            publication_year, status, metadata, created_at, updated_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'draft', $9, NOW(), NOW())
        RETURNING *
        """,
        body.title,
        body.abstract,
        body.content_type.value,
        current_user.id,
        body.author_ids,
        body.tags,
        body.language.value,
        body.publication_year,
        metadata_json,
    )

    item = dict(row)
    await log_audit_event(
        actor_id=current_user.id,
        action="CONTENT_DRAFT_CREATED",
        target_table="content_items",
        target_id=item["id"],
        new_value={"title": body.title, "content_type": body.content_type.value},
        ip_address=get_client_ip(request),
    )

    return await _row_to_admin(item)


_MANUAL_TYPES = {"brochure", "journal", "research_paper", "notice"}
_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}


@admin_router.post(
    "/manual",
    response_model=ContentItemAdmin,
    status_code=status.HTTP_201_CREATED,
    summary="Manually upload a document (PDF / image / DOCX). DOCX is converted to PDF.",
)
async def manual_upload(
    request: Request,
    file: UploadFile = File(...),
    title: Annotated[str, Form()] = "",
    content_type: Annotated[str, Form()] = "brochure",
    abstract: Annotated[str, Form()] = "",
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    _op: UserProfile = Depends(require_operator),
):
    ctype = (content_type or "").strip().lower()
    if ctype not in _MANUAL_TYPES:
        raise HTTPException(status_code=400, detail=f"content_type must be one of {sorted(_MANUAL_TYPES)}")

    title = (title or "").strip() or Path(file.filename or "Document").stem
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file.")
    if len(data) > settings.max_file_size_bytes:
        raise HTTPException(status_code=413, detail=f"File too large. Maximum is {settings.MAX_FILE_SIZE_MB} MB.")

    ext = Path(file.filename or "").suffix.lower()
    ct = (file.content_type or "").lower()
    is_pdf = ext == ".pdf" or ct == "application/pdf"
    is_docx = ext == ".docx" or "wordprocessingml" in ct
    is_image = ext in _IMAGE_EXTS or ct.startswith("image/")

    docs_dir = Path("storage/documents")
    thumbs_dir = Path("storage/thumbnails")
    docs_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    original = (file.filename or "document")[:255]
    thumb_path = None
    page_count = None
    converted = False

    # DOCX → PDF (LibreOffice / Word / pure-python fallback)
    if is_docx:
        pdf = convert_docx_to_pdf(data)
        if not pdf:
            raise HTTPException(status_code=422, detail="Could not convert DOCX to PDF. Install LibreOffice on the server, or upload a PDF.")
        data = pdf
        is_pdf, is_docx, converted = True, False, True

    if is_pdf:
        store_ext = ".pdf"
        try:
            import fitz  # noqa: PLC0415
            _d = fitz.open(stream=data, filetype="pdf")
            page_count = _d.page_count
            _d.close()
        except Exception:  # noqa: BLE001
            page_count = None
        try:
            tb = await generate_pdf_thumbnail_bytes(data)
            if tb:
                tn = f"{uuid4()}.jpg"
                (thumbs_dir / tn).write_bytes(tb)
                thumb_path = f"/storage/thumbnails/{tn}"
        except Exception:  # noqa: BLE001
            thumb_path = None
    elif is_image:
        store_ext = ext or ".jpg"
    else:
        raise HTTPException(status_code=400, detail="Only PDF, image, or DOCX files are allowed.")

    fname = f"{uuid4()}{store_ext}"
    (docs_dir / fname).write_bytes(data)
    file_path = f"/storage/documents/{fname}"
    if is_image and not thumb_path:
        thumb_path = file_path  # the image is its own thumbnail

    meta = {"manual_upload": True}
    if page_count:
        meta["page_count"] = page_count
    if converted:
        meta["converted_from_docx"] = True

    new_id = await fetchval(
        """
        INSERT INTO content_items (
            title, abstract, content_type, submitted_by, tags, language, status,
            file_path, thumbnail_path, file_size_bytes, original_filename, metadata,
            published_at, created_at, updated_at
        ) VALUES ($1, $2, $3, $4, $5, 'en', 'published', $6, $7, $8, $9, $10, NOW(), NOW(), NOW())
        RETURNING id
        """,
        title, abstract, ctype, current_user.id, ["Government", ctype],
        file_path, thumb_path, len(data), original, json.dumps(meta),
    )
    await log_audit_event(
        actor_id=current_user.id, action="CONTENT_MANUAL_UPLOAD", target_table="content_items",
        target_id=new_id, new_value={"title": title, "content_type": ctype}, ip_address=get_client_ip(request),
    )
    row = await _get_any_item_or_404(new_id)
    return await _row_to_admin(row)


@admin_router.get(
    "",
    response_model=ContentAdminListResponse,
    summary="List content items (Operator+ sees all; Publisher sees their own)",
)
async def list_all_content(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    status_filter: ContentStatus | None = Query(default=None, alias="status"),
    content_type: ContentType | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    conditions = ["deleted_at IS NULL"]
    params = []

    if current_user.role == UserRole.PUBLISHER:
        params.append(current_user.id)
        conditions.append(f"submitted_by = ${len(params)}")

    if status_filter:
        params.append(status_filter.value)
        conditions.append(f"status = ${len(params)}")

    if content_type:
        params.append(content_type.value)
        conditions.append(f"content_type = ${len(params)}")

    where_clause = " AND ".join(conditions)
    count_query = f"SELECT COUNT(*) FROM content_items WHERE {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM content_items
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)

    items = []
    for r in rows:
        items.append(await _row_to_admin(dict(r)))

    return ContentAdminListResponse(
        items=items,
        meta=PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


@admin_router.get(
    "/{content_id}",
    response_model=ContentItemAdmin,
    summary="Get details of any content item (Ownership verified)",
)
async def get_any_content(
    content_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    await verify_content_ownership_or_admin(content_id, current_user)
    row = await _get_any_item_or_404(content_id)
    return await _row_to_admin(row)


@admin_router.patch(
    "/{content_id}",
    response_model=ContentItemAdmin,
    summary="Update content item fields",
)
async def update_content(
    content_id: UUID,
    body: UpdateContentRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
):
    await verify_content_ownership_or_admin(content_id, current_user)
    content = await _get_any_item_or_404(content_id)

    # Publishers can only edit drafts or revision-requested content
    if current_user.role == UserRole.PUBLISHER:
        if content["status"] not in (ContentStatus.DRAFT.value, ContentStatus.REVISION_REQUESTED.value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Publishers can only edit draft or revision requested content.",
            )

    update_fields = []
    params = []
    param_idx = 1

    if body.title is not None:
        update_fields.append(f"title = ${param_idx}")
        params.append(body.title)
        param_idx += 1

    if body.abstract is not None:
        update_fields.append(f"abstract = ${param_idx}")
        params.append(body.abstract)
        param_idx += 1

    if body.tags is not None:
        update_fields.append(f"tags = ${param_idx}")
        params.append(body.tags)
        param_idx += 1

    if body.language is not None:
        update_fields.append(f"language = ${param_idx}")
        params.append(body.language.value)
        param_idx += 1

    if body.publication_year is not None:
        update_fields.append(f"publication_year = ${param_idx}")
        params.append(body.publication_year)
        param_idx += 1

    if body.metadata is not None:
        update_fields.append(f"metadata = ${param_idx}")
        params.append(json.dumps(body.metadata))
        param_idx += 1

    if body.is_featured is not None:
        # Only operator/admin can update featured flag
        if current_user.role in (UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN):
            update_fields.append(f"is_featured = ${param_idx}")
            params.append(body.is_featured)
            param_idx += 1

    if not update_fields:
        return await _row_to_admin(content)

    update_fields.append(f"updated_at = NOW()")
    params.append(content_id)
    query = f"UPDATE content_items SET {', '.join(update_fields)} WHERE id = ${param_idx} RETURNING *"

    updated_row = await fetchrow(query, *params)
    item = dict(updated_row)

    await log_audit_event(
        actor_id=current_user.id,
        action="CONTENT_UPDATED",
        target_table="content_items",
        target_id=content_id,
        old_value={"title": content["title"]},
        new_value={"title": item["title"]},
        ip_address=get_client_ip(request),
    )

    return await _row_to_admin(item)


@admin_router.delete(
    "/{content_id}",
    summary="Soft-delete a content item",
)
async def delete_content(
    content_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
):
    await verify_content_ownership_or_admin(content_id, current_user)
    content = await _get_any_item_or_404(content_id)

    await execute(
        "UPDATE content_items SET deleted_at = NOW(), status = 'archived' WHERE id = $1",
        content_id
    )

    # Clean up associated files from disk if exists
    if content.get("file_path"):
        fpath = Path(content["file_path"].lstrip("/"))
        if fpath.exists():
            try:
                fpath.unlink()
            except Exception:
                pass
    if content.get("thumbnail_path"):
        tpath = Path(content["thumbnail_path"].lstrip("/"))
        if tpath.exists():
            try:
                tpath.unlink()
            except Exception:
                pass

    await log_audit_event(
        actor_id=current_user.id,
        action="CONTENT_DELETED",
        target_table="content_items",
        target_id=content_id,
        old_value={"title": content["title"]},
        ip_address=get_client_ip(request),
    )

    return {"success": True, "message": "Content item deleted successfully."}


@admin_router.post(
    "/{content_id}/submit",
    response_model=ContentItemAdmin,
    summary="Submit draft content for reviewer consensus",
)
async def submit_content_for_review(
    content_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
    _pub: Annotated[UserProfile, Depends(require_publisher)] = None,
):
    await verify_content_ownership_or_admin(content_id, current_user)
    content = await _get_any_item_or_404(content_id)

    if content["status"] not in (ContentStatus.DRAFT.value, ContentStatus.REVISION_REQUESTED.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Content must be draft or revision requested (current: {content['status']})",
        )

    # 1. Assign a full reviewer panel, EXCLUDING the submitter (no self-review),
    #    and require a real minimum panel so a single vote can't auto-publish.
    panel_size = settings.REVIEW_MIN_PANEL
    reviewers = await fetch(
        """
        SELECT id, email FROM users
        WHERE role = 'reviewer' AND is_active = TRUE AND deleted_at IS NULL
          AND id != $1
        ORDER BY random()
        LIMIT $2
        """,
        content["submitted_by"],
        panel_size,
    )

    if len(reviewers) < panel_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"A review panel of {panel_size} reviewers is required, but only "
                f"{len(reviewers)} eligible reviewer(s) are registered. Ask an "
                f"administrator to assign more reviewers."
            ),
        )

    # 2. Reset decisions + move to submitted, atomically (all-or-nothing).
    async with transaction() as conn:
        await conn.execute("DELETE FROM review_decisions WHERE content_id = $1", content_id)
        for r in reviewers:
            await conn.execute(
                "INSERT INTO review_decisions (content_id, reviewer_id, decision) VALUES ($1, $2, 'pending')",
                content_id,
                r["id"],
            )
        updated_row = await conn.fetchrow(
            "UPDATE content_items SET status = 'submitted', submitted_at = NOW(), updated_at = NOW() WHERE id = $1 RETURNING *",
            content_id,
        )

    # 4. Notify reviewers by email
    reviewer_emails = [r["email"] for r in reviewers]
    await notify_reviewers_new_submission(
        reviewer_emails=reviewer_emails,
        content_title=content["title"],
        content_id=str(content_id),
        submitter_name=current_user.full_name,
    )

    await log_audit_event(
        actor_id=current_user.id,
        action="CONTENT_SUBMITTED_FOR_REVIEW",
        target_table="content_items",
        target_id=content_id,
        new_value={"reviewers_assigned": len(reviewers)},
        ip_address=get_client_ip(request),
    )

    return await _row_to_admin(dict(updated_row))


@admin_router.post(
    "/{content_id}/bypass",
    response_model=ContentItemAdmin,
    summary="Bypass review consensus and publish immediately (Operator/SuperAdmin)",
)
async def bypass_content_review(
    content_id: UUID,
    body: BypassReviewRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
):
    # Only operator / superadmin
    if current_user.role not in (UserRole.OPERATOR, UserRole.SUPERADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only operators or superadmins can bypass the review panel.",
        )

    content = await _get_any_item_or_404(content_id)

    if content["status"] not in (ContentStatus.SUBMITTED.value, ContentStatus.UNDER_REVIEW.value, ContentStatus.REVISION_REQUESTED.value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Content must be submitted or under review to bypass the panel.",
        )

    # Confirmation phrase (cheap check, before locking).
    if not validate_bypass_confirmation(body.confirmation):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation text is incorrect. You must enter exactly 'CONFIRM'.",
        )

    is_superadmin = current_user.role == UserRole.SUPERADMIN
    daily_limit = (
        settings.SUPERADMIN_BYPASS_MAX_PER_DAY if is_superadmin
        else settings.BYPASS_MAX_PER_DAY
    )
    actor_label = "superadmin" if is_superadmin else "operator"

    # ── Atomic daily-limit + publish ───────────────────────────
    # Serialize per-actor with a transaction advisory lock so concurrent bypass
    # requests can't both pass the count check (TOCTOU race). Count on the
    # immutable published_at — later edits move updated_at and would mis-count.
    async with transaction() as conn:
        await conn.execute(
            "SELECT pg_advisory_xact_lock(hashtext($1))", f"bypass:{current_user.id}"
        )
        today_count = await conn.fetchval(
            """
            SELECT COUNT(*) FROM content_items
            WHERE bypassed_by = $1 AND bypass_review = TRUE
              AND published_at >= date_trunc('day', NOW())
            """,
            current_user.id,
        ) or 0
        if today_count >= daily_limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Daily bypass limit reached ({daily_limit} per day). Try again tomorrow.",
            )

        # Guard the state transition in the same statement so a double-submit /
        # concurrent bypass on the SAME item can't publish twice.
        updated_row = await conn.fetchrow(
            """
            UPDATE content_items
            SET status = 'published', bypass_review = TRUE, bypassed_by = $1, bypass_reason = $2,
                published_at = NOW(), updated_at = NOW()
            WHERE id = $3
              AND status IN ('submitted', 'under_review', 'revision_requested')
            RETURNING *
            """,
            current_user.id,
            body.reason,
            content_id,
        )
        if updated_row is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Content is no longer in a bypassable state.",
            )

        # Mark pending decisions as bypassed, recording who + why for reviewers.
        await conn.execute(
            "UPDATE review_decisions SET decision = 'approved', reviewed_at = NOW(), comments = $1 WHERE content_id = $2 AND decision = 'pending'",
            f"Bypassed by {actor_label} ({current_user.full_name}): {body.reason}",
            content_id,
        )

    # Get superadmin and reviewer emails for alerts
    alert_recipients = await fetch(
        "SELECT email FROM users WHERE role IN ('reviewer', 'superadmin') AND is_active = TRUE AND deleted_at IS NULL"
    )
    emails = [row["email"] for row in alert_recipients]

    await notify_bypass_used(
        recipient_emails=emails,
        content_title=content["title"],
        content_id=str(content_id),
        operator_name=current_user.full_name,
        reason=body.reason,
    )

    await log_audit_event(
        actor_id=current_user.id,
        action="REVIEW_BYPASS_ACTIVATED",
        target_table="content_items",
        target_id=content_id,
        new_value={"reason": body.reason},
        ip_address=get_client_ip(request),
    )

    return await _row_to_admin(dict(updated_row))