"""
BRCRN Knowledge Center — Admin & Utility Endpoints
Local database integration using asyncpg, replacing Supabase.
"""

from __future__ import annotations

import json
from typing import Annotated
from uuid import UUID
from datetime import datetime, UTC

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    get_current_user,
    require_operator,
    require_superadmin,
)
from app.db.database import check_db_health, execute, fetch, fetchrow, fetchval
from app.core.config import settings
from app.schemas.schemas import (
    AuditLogListResponse,
    AuditLogResponse,
    ContentAnalytics,
    HealthCheckResponse,
    NotificationResponse,
    PaginatedMeta,
    UserProfile,
    UserRole,
)
from app.services.audit_service import log_audit_event

log = structlog.get_logger(__name__)

admin_router = APIRouter(prefix="/admin", tags=["Admin"])
notif_router = APIRouter(prefix="/notifications", tags=["Notifications"])
health_router = APIRouter(tags=["Health"])


# ── Health Check (Public) ─────────────────────────────────────────────────────

@health_router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="API health check",
)
async def health_check():
    db_ok = await check_db_health()
    return HealthCheckResponse(
        status="healthy" if db_ok else "degraded",
        version=settings.APP_VERSION,
        database=db_ok,
        timestamp=datetime.now(UTC),
    )


# ── Analytics ─────────────────────────────────────────────────────────────────

@admin_router.get(
    "/analytics",
    response_model=ContentAnalytics,
    summary="Content analytics summary — Operator+",
    dependencies=[Depends(require_operator)],
)
async def get_analytics():
    # 1. Fetch overall summary
    summary = await fetchrow(
        """
        SELECT 
            COUNT(CASE WHEN status = 'published' THEN 1 END) as total_published,
            COUNT(CASE WHEN status IN ('submitted', 'under_review') THEN 1 END) as total_under_review,
            COUNT(CASE WHEN status = 'draft' THEN 1 END) as total_drafts,
            COUNT(CASE WHEN status = 'rejected' THEN 1 END) as total_rejected,
            COALESCE(SUM(download_count), 0) as total_downloads,
            COALESCE(SUM(view_count), 0) as total_views
        FROM content_items 
        WHERE deleted_at IS NULL
        """
    )

    # 2. Fetch counts by type
    type_counts = await fetch(
        """
        SELECT content_type, COUNT(*) as count 
        FROM content_items 
        WHERE deleted_at IS NULL 
        GROUP BY content_type
        """
    )

    by_type = {r["content_type"]: r["count"] for r in type_counts}

    return ContentAnalytics(
        total_published=summary["total_published"] or 0,
        total_under_review=summary["total_under_review"] or 0,
        total_drafts=summary["total_drafts"] or 0,
        total_rejected=summary["total_rejected"] or 0,
        total_downloads=summary["total_downloads"] or 0,
        total_views=summary["total_views"] or 0,
        by_type=by_type,
    )


# ── Audit Logs ────────────────────────────────────────────────────────────────

@admin_router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
    summary="View immutable audit trail — Operator+",
    dependencies=[Depends(require_operator)],
)
async def get_audit_logs(
    action: str | None = Query(default=None, description="Filter by action string"),
    actor_id: UUID | None = Query(default=None),
    target_table: str | None = Query(default=None),
    target_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    params = []

    if action:
        params.append(action.upper())
        conditions.append(f"action = ${len(params)}")
    if actor_id:
        params.append(actor_id)
        conditions.append(f"actor_id = ${len(params)}")
    if target_table:
        params.append(target_table)
        conditions.append(f"target_table = ${len(params)}")
    if target_id:
        params.append(target_id)
        conditions.append(f"target_id = ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"SELECT COUNT(*) FROM audit_logs {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM audit_logs
        {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)

    items = []
    for r in rows:
        old_val = r.get("old_value")
        new_val = r.get("new_value")
        
        # Parse JSON string values if returned as string
        if old_val and isinstance(old_val, str):
            try:
                old_val = json.loads(old_val)
            except Exception:
                pass
        if new_val and isinstance(new_val, str):
            try:
                new_val = json.loads(new_val)
            except Exception:
                pass

        items.append(
            AuditLogResponse(
                id=r["id"],
                actor_id=r.get("actor_id"),
                action=r["action"],
                target_table=r.get("target_table"),
                target_id=r.get("target_id"),
                old_value=old_val,
                new_value=new_val,
                ip_address=r.get("ip_address"),
                created_at=r["created_at"],
            )
        )

    return AuditLogListResponse(
        items=items,
        meta=PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    )


# ── User Management ───────────────────────────────────────────────────────────

@admin_router.get(
    "/users",
    summary="List all users — Operator+",
    dependencies=[Depends(require_operator)],
)
async def list_users(
    role: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conditions = ["deleted_at IS NULL"]
    params = []

    if role:
        params.append(role)
        conditions.append(f"role = ${len(params)}")
    if is_active is not None:
        params.append(is_active)
        conditions.append(f"is_active = ${len(params)}")

    where_clause = " AND ".join(conditions)
    count_query = f"SELECT COUNT(*) FROM users WHERE {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT id, email, full_name, role, organization, is_active,
               email_verified, mfa_enabled, created_at, last_login_at
        FROM users
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)

    # Convert rows to serializable dictionary format
    items = [dict(r) for r in rows]

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }


@admin_router.post(
    "/users/{user_id}/deactivate",
    summary="Deactivate a user account — SuperAdmin only",
    dependencies=[Depends(require_superadmin)],
)
async def deactivate_user(
    user_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    reason: str = Query(min_length=10, max_length=500),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    # Verify user exists
    user = await fetchrow("SELECT id FROM users WHERE id = $1 AND deleted_at IS NULL", user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await execute(
        "UPDATE users SET is_active = FALSE WHERE id = $1",
        user_id
    )

    await log_audit_event(
        actor_id=str(current_user.id),
        action="USER_DEACTIVATED",
        target_table="users",
        target_id=str(user_id),
        new_value={"reason": reason, "deactivated_by": str(current_user.id)},
    )

    log.warning("user_deactivated", target=str(user_id), by=str(current_user.id), reason=reason)
    return {"success": True, "message": "User account deactivated"}


@admin_router.post(
    "/users/{user_id}/reactivate",
    summary="Reactivate a deactivated user — SuperAdmin only",
    dependencies=[Depends(require_superadmin)],
)
async def reactivate_user(
    user_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    # Verify user exists
    user = await fetchrow("SELECT id FROM users WHERE id = $1 AND deleted_at IS NULL", user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await execute(
        "UPDATE users SET is_active = TRUE WHERE id = $1",
        user_id
    )

    await log_audit_event(
        actor_id=str(current_user.id),
        action="USER_REACTIVATED",
        target_table="users",
        target_id=str(user_id),
    )

    return {"success": True, "message": "User account reactivated"}


# ── Notifications ─────────────────────────────────────────────────────────────

@notif_router.get(
    "",
    summary="Get current user notifications",
)
async def get_notifications(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    unread_only: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    conditions = ["user_id = $1"]
    params = [current_user.id]

    if unread_only:
        conditions.append("is_read = FALSE")

    where_clause = " AND ".join(conditions)

    count_query = f"SELECT COUNT(*) FROM notifications WHERE {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM notifications
        WHERE {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)

    items = [
        NotificationResponse(
            id=r["id"],
            type=r["type"],
            title=r["title"],
            message=r["message"],
            related_table=r.get("related_table"),
            related_id=r.get("related_id"),
            is_read=r["is_read"],
            created_at=r["created_at"],
        )
        for r in rows
    ]

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }


@notif_router.patch(
    "/{notification_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Mark notification as read",
)
async def mark_notification_read(
    notification_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    await execute(
        "UPDATE notifications SET is_read = TRUE WHERE id = $1 AND user_id = $2",
        notification_id,
        current_user.id
    )


@notif_router.patch(
    "/read-all",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Mark all notifications as read",
)
async def mark_all_read(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    await execute(
        "UPDATE notifications SET is_read = TRUE WHERE user_id = $1 AND is_read = FALSE",
        current_user.id
    )
