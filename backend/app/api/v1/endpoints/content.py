"""
BRCRN Knowledge Center — Content Library Endpoints
Provides endpoints for submitting publications, listing documents, and performing content searches.
"""

from __future__ import annotations

import json
from uuid import UUID
from typing import Annotated
import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_publisher
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import ContentStatus, ContentType, UserProfile, UserRole

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/content", tags=["Content"])


@router.get(
    "/stats",
    summary="Get quick counts for hero section stats",
)
async def get_stats():
    try:
        total_pub = await fetchval("SELECT COUNT(*) FROM content_items WHERE status = 'published' AND deleted_at IS NULL")
        total_review = await fetchval("SELECT COUNT(*) FROM content_items WHERE status = 'under_review' AND deleted_at IS NULL")
        total_sync = await fetchval("SELECT COUNT(*) FROM nfis_sync_logs WHERE status = 'success'")
        return {
            "total_publications": total_pub or 0,
            "active_reviews": total_review or 0,
            "nfis_syncs": total_sync or 0
        }
    except Exception as exc:
        log.error("stats_query_failed", error=str(exc))
        return {
            "total_publications": 0,
            "active_reviews": 0,
            "nfis_syncs": 0
        }



@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new content item for review",
)
async def submit_content(
    title: str,
    abstract: str,
    content_type: ContentType,
    file_path: str,
    thumbnail_path: str | None = None,
    publication_year: int | None = None,
    tags: list[str] = [],
    file_size_bytes: int | None = None,
    original_filename: str | None = None,
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
):
    """
    Submits a publication document.
    Generates 3 pending reviewer decisions in the review_decisions table for reviewer consensus.
    """
    if current_user.role not in [UserRole.PUBLISHER, UserRole.OPERATOR, UserRole.SUPERADMIN]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only registered publishers or admin staff can submit content.",
        )

    # Validate that file path exists
    import os
    if not os.path.exists(file_path):
        log.warning("submitted_file_not_found_on_disk", path=file_path)
        # We allow it in case of containerized paths, but log a warning.

    try:
        # 1. Insert content item with status 'under_review'
        content_row = await fetchrow(
            """
            INSERT INTO content_items (
                title, abstract, content_type, submitted_by, tags,
                publication_year, status, file_path, thumbnail_path,
                file_size_bytes, original_filename, submitted_at, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5,
                $6, 'under_review', $7, $8,
                $9, $10, NOW(), NOW(), NOW()
            ) RETURNING id
            """,
            title,
            abstract,
            content_type.value,
            current_user.id,
            tags,
            publication_year or datetime.now().year,
            file_path,
            thumbnail_path,
            file_size_bytes or 0,
            original_filename,
        )
        content_id = content_row["id"]
        log.info("content_submitted", content_id=str(content_id), user_id=str(current_user.id))

        # 2. Fetch up to 3 active reviewer accounts to assign slots
        reviewers = await fetch(
            "SELECT id FROM users WHERE role = $1 AND is_active = TRUE ORDER BY RANDOM() LIMIT 3",
            UserRole.REVIEWER.value
        )

        # 3. Create review decision entries for each reviewer found
        for rev in reviewers:
            await execute(
                """
                INSERT INTO review_decisions (content_id, reviewer_id, decision, comments)
                VALUES ($1, $2, 'pending', NULL)
                """,
                content_id,
                rev["id"]
            )
            log.info("reviewer_slot_assigned", content_id=str(content_id), reviewer_id=str(rev["id"]))

        # If fewer than 3 reviewers exist, we also look for SuperAdmins who can act as reviewers
        if len(reviewers) < 3:
            needed = 3 - len(reviewers)
            admins = await fetch(
                "SELECT id FROM users WHERE role = $1 AND is_active = TRUE ORDER BY RANDOM() LIMIT $2",
                UserRole.SUPERADMIN.value,
                needed
            )
            for adm in admins:
                # Avoid assigning duplicate if superadmin was already selected
                exists = any(r["id"] == adm["id"] for r in reviewers)
                if not exists:
                    await execute(
                        """
                        INSERT INTO review_decisions (content_id, reviewer_id, decision, comments)
                        VALUES ($1, $2, 'pending', NULL)
                        ON CONFLICT (content_id, reviewer_id) DO NOTHING
                        """,
                        content_id,
                        adm["id"]
                    )
                    log.info("superadmin_reviewer_slot_assigned", content_id=str(content_id), reviewer_id=str(adm["id"]))

        return {
            "success": True,
            "message": "Content submitted successfully and queued for reviewer consensus.",
            "content_id": content_id,
        }

    except Exception as exc:
        log.error("content_submission_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit publication metadata.",
        ) from exc


@router.get(
    "/",
    summary="Query library of publications",
)
async def list_publications(
    query: str | None = None,
    content_type: ContentType | None = None,
    year: int | None = None,
    tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
    current_user: Annotated[UserProfile | None, Depends(get_current_user)] = None,
):
    """
    Lists publication documents.
    Public users see only 'published' items.
    Publishers and staff see their own/all items in review.
    """
    params = []
    param_counter = 1

    # Base query
    sql = "SELECT c.*, u.full_name as submitter_name FROM content_items c LEFT JOIN users u ON c.submitted_by = u.id WHERE c.deleted_at IS NULL"

    # Status check
    if current_user and current_user.role in [UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN]:
        # Staff can see all statuses (draft, submitted, under_review, published, rejected)
        pass
    elif current_user and current_user.role == UserRole.PUBLISHER:
        # Publishers can see published items OR items they submitted
        sql += f" AND (c.status = 'published' OR c.submitted_by = ${param_counter})"
        params.append(current_user.id)
        param_counter += 1
    else:
        # Anonymous / public users see ONLY published items
        sql += " AND c.status = 'published'"

    # Filters
    if query:
        sql += f" AND (c.title ILIKE ${param_counter} OR c.abstract ILIKE ${param_counter})"
        params.append(f"%{query}%")
        param_counter += 1

    if content_type:
        sql += f" AND c.content_type = ${param_counter}"
        params.append(content_type.value)
        param_counter += 1

    if year:
        sql += f" AND c.publication_year = ${param_counter}"
        params.append(year)
        param_counter += 1

    if tag:
        sql += f" AND ${param_counter} = ANY(c.tags)"
        params.append(tag)
        param_counter += 1

    # Sort
    sql += " ORDER BY c.published_at DESC NULLS LAST, c.created_at DESC"

    # Limit / Offset
    sql += f" LIMIT ${param_counter} OFFSET ${param_counter + 1}"
    params.extend([limit, offset])

    try:
        rows = await fetch(sql, *params)
        
        # Serialize database records to JSON dicts
        results = []
        for r in rows:
            results.append({
                "id": r["id"],
                "title": r["title"],
                "abstract": r["abstract"],
                "content_type": r["content_type"],
                "submitted_by": r["submitted_by"],
                "submitter_name": r["submitter_name"],
                "tags": r["tags"],
                "publication_year": r["publication_year"],
                "status": r["status"],
                "file_path": r["file_path"],
                "thumbnail_path": r["thumbnail_path"],
                "file_size_bytes": r["file_size_bytes"],
                "original_filename": r["original_filename"],
                "view_count": r["view_count"],
                "download_count": r["download_count"],
                "is_featured": r["is_featured"],
                "ai_summary": r["ai_summary"],
                "metadata": json.loads(r["metadata"]) if isinstance(r["metadata"], str) else r["metadata"],
                "created_at": r["created_at"],
                "published_at": r["published_at"],
            })
        return results
    except Exception as exc:
        log.error("content_listing_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query publication database.",
        ) from exc


@router.get(
    "/featured",
    summary="Get featured publications for homepage banner",
)
async def get_featured():
    """Retrieve up to 5 featured publications."""
    try:
        rows = await fetch(
            "SELECT c.*, u.full_name as submitter_name FROM content_items c LEFT JOIN users u ON c.submitted_by = u.id WHERE c.is_featured = TRUE AND c.status = 'published' AND c.deleted_at IS NULL ORDER BY c.created_at DESC LIMIT 5"
        )
        return [dict(r) for r in rows]
    except Exception as exc:
        log.error("featured_query_failed", error=str(exc))
        return []


@router.get(
    "/{content_id}",
    summary="Get a single publication (increments view count)",
)
async def get_publication_by_id(
    content_id: UUID,
    current_user: Annotated[UserProfile | None, Depends(get_current_user)] = None,
):
    """Retrieves document detail and increments its view counter."""
    try:
        # Fetch item
        item = await fetchrow(
            "SELECT c.*, u.full_name as submitter_name FROM content_items c LEFT JOIN users u ON c.submitted_by = u.id WHERE c.id = $1 AND c.deleted_at IS NULL",
            content_id
        )

        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Publication not found.",
            )

        # Enforce role view rules
        is_published = item["status"] == "published"
        has_access = False

        if is_published:
            has_access = True
        elif current_user:
            if current_user.role in [UserRole.SUPERADMIN, UserRole.OPERATOR, UserRole.REVIEWER]:
                has_access = True
            elif current_user.role == UserRole.PUBLISHER and item["submitted_by"] == current_user.id:
                has_access = True

        if not has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this content item.",
            )

        # Increment view count in background
        await execute(
            "UPDATE content_items SET view_count = view_count + 1 WHERE id = $1",
            content_id
        )

        # Return item
        result = dict(item)
        if isinstance(result["metadata"], str):
            result["metadata"] = json.loads(result["metadata"])
        return result

    except HTTPException as he:
        raise he
    except Exception as exc:
        log.error("content_details_failed", id=str(content_id), error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve publication.",
        ) from exc


@router.post(
    "/{content_id}/download",
    summary="Register file download (increments download count)",
)
async def register_download(
    content_id: UUID,
):
    """Register download of document, increment count, return file paths."""
    try:
        item = await fetchrow(
            "SELECT file_path, original_filename FROM content_items WHERE id = $1 AND status = 'published' AND deleted_at IS NULL",
            content_id
        )
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Published publication not found.",
            )

        await execute(
            "UPDATE content_items SET download_count = download_count + 1 WHERE id = $1",
            content_id
        )

        return {
            "success": True,
            "file_path": item["file_path"],
            "filename": item["original_filename"],
        }
    except HTTPException as he:
        raise he
    except Exception as exc:
        log.error("content_download_failed", id=str(content_id), error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register download.",
        ) from exc
