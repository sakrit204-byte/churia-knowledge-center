"""
BRCRN Knowledge Center — Review Endpoints
Local database integration using asyncpg, replacing Supabase.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.api.deps import (
    get_client_ip,
    get_current_user,
    require_operator,
    require_reviewer,
)
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import (
    ContentItemAdmin,
    ContentStatus,
    PaginatedMeta,
    ReviewDecision,
    ReviewDecisionResponse,
    ReviewPanelStatus,
    SubmitReviewDecisionRequest,
    UserProfile,
    UserRole,
)
from app.services.audit_service import log_audit_event
from app.services.email_service import notify_publisher_review_decision

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/review", tags=["Review"])


# ── Bypass Status ─────────────────────────────────────────────────────────────

@router.get(
    "/bypass-status",
    summary="Get status of Operator review bypass daily 1-hour window",
    dependencies=[Depends(require_operator)],
)
async def get_bypass_status():
    """Returns the Operator daily 1-hour bypass window status."""
    from app.api.v1.endpoints.content import get_bypass_window_status
    return get_bypass_window_status()


# ── Review Queue ───────────────────────────────────────────────────────────────

@router.get(
    "/queue",
    summary="Get pending review items for the current reviewer",
    dependencies=[Depends(require_reviewer)],
)
async def get_review_queue(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """
    Returns content items that:
    - Are in 'submitted' or 'under_review' status
    - Have a pending decision slot for THIS reviewer
    """
    # 1. Count total pending content items
    total = await fetchval(
        """
        SELECT COUNT(DISTINCT ci.id) FROM content_items ci
        JOIN review_decisions rd ON ci.id = rd.content_id
        WHERE rd.reviewer_id = $1 AND rd.decision = 'pending'
          AND ci.status IN ('submitted', 'under_review') AND ci.deleted_at IS NULL
        """,
        current_user.id
    ) or 0

    # 2. Fetch pages
    rows = await fetch(
        """
        SELECT ci.* FROM content_items ci
        JOIN review_decisions rd ON ci.id = rd.content_id
        WHERE rd.reviewer_id = $1 AND rd.decision = 'pending'
          AND ci.status IN ('submitted', 'under_review') AND ci.deleted_at IS NULL
        ORDER BY ci.submitted_at ASC
        LIMIT $2 OFFSET $3
        """,
        current_user.id,
        limit,
        offset
    )

    from app.api.v1.endpoints.content import _row_to_admin
    items = []
    for r in rows:
        items.append(await _row_to_admin(dict(r)))

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }


# ── Panel Status ───────────────────────────────────────────────────────────────

@router.get(
    "/{content_id}/panel",
    response_model=ReviewPanelStatus,
    summary="Get the full review panel status for a content item — Operator+",
    dependencies=[Depends(require_operator)],
)
async def get_panel_status(content_id: UUID):
    decisions = await fetch(
        "SELECT * FROM review_decisions WHERE content_id = $1",
        content_id
    )

    approved = sum(1 for d in decisions if d["decision"] == "approved")
    pending = sum(1 for d in decisions if d["decision"] == "pending")
    rejected = sum(1 for d in decisions if d["decision"] == "rejected")
    revision = sum(1 for d in decisions if d["decision"] == "revision_requested")

    decision_models = [
        ReviewDecisionResponse(
            id=d["id"],
            content_id=d["content_id"],
            reviewer_id=d["reviewer_id"],
            decision=ReviewDecision(d["decision"]),
            comments=d.get("comments"),
            reviewed_at=d.get("reviewed_at"),
            created_at=d["created_at"],
        )
        for d in decisions
    ]

    return ReviewPanelStatus(
        content_id=content_id,
        total_reviewers=len(decisions),
        decisions=decision_models,
        approved_count=approved,
        pending_count=pending,
        rejected_count=rejected,
        revision_count=revision,
        is_consensus_reached=(approved == 3) or (rejected > 0),
    )


# ── Submit Decision ────────────────────────────────────────────────────────────

@router.post(
    "/{content_id}/decide",
    response_model=ReviewDecisionResponse,
    summary="Submit or update review decision — Reviewer only",
    dependencies=[Depends(require_reviewer)],
)
async def submit_decision(
    content_id: UUID,
    body: SubmitReviewDecisionRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
):
    """
    Submit a review decision for a content item.
    - Reviewer must have a pending slot for this content item
    - Any single rejection immediately rejects the content
    - All 3 approvals auto-publish the content
    - Comments are mandatory for rejected or revision_requested decisions
    """
    # 1. Verify slot exists
    slot = await fetchrow(
        "SELECT id, decision FROM review_decisions WHERE content_id = $1 AND reviewer_id = $2",
        content_id,
        current_user.id
    )

    if not slot:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned as a reviewer for this content item.",
        )

    # 2. Verify content is in reviewable state
    content = await fetchrow(
        "SELECT status, title, submitted_by FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )

    if not content:
        raise HTTPException(status_code=404, detail="Content not found")

    content_status = content["status"]
    if content_status not in ("submitted", "under_review"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Content is no longer reviewable (status: {content_status})",
        )

    # 3. Update the decision slot
    updated_slot = await fetchrow(
        """
        UPDATE review_decisions
        SET decision = $1, comments = $2, reviewed_at = NOW()
        WHERE content_id = $3 AND reviewer_id = $4
        RETURNING *
        """,
        body.decision.value,
        body.comments,
        content_id,
        current_user.id
    )

    # 4. Fetch all decisions to evaluate consensus
    all_decisions = await fetch(
        "SELECT decision FROM review_decisions WHERE content_id = $1",
        content_id
    )

    approved_count = sum(1 for d in all_decisions if d["decision"] == "approved")
    rejected_count = sum(1 for d in all_decisions if d["decision"] == "rejected")
    revision_count = sum(1 for d in all_decisions if d["decision"] == "revision_requested")
    pending_count = sum(1 for d in all_decisions if d["decision"] == "pending")

    # Fetch publisher email for notification
    publisher = await fetchrow(
        "SELECT email FROM users WHERE id = $1",
        content["submitted_by"]
    )
    publisher_email = publisher["email"] if publisher else None

    new_status = content_status
    if rejected_count > 0:
        new_status = "rejected"
    elif revision_count > 0 and pending_count == 0:
        # Revision requested when all decisions submitted and no rejections, but revision requested
        new_status = "revision_requested"
    elif approved_count == 3:
        new_status = "published"
    else:
        new_status = "under_review"

    # Update content status if it changed
    if new_status != content_status:
        published_at_clause = ", published_at = NOW()" if new_status == "published" else ""
        await execute(
            f"UPDATE content_items SET status = $1, updated_at = NOW() {published_at_clause} WHERE id = $2",
            new_status,
            content_id
        )
        
        # Notify publisher
        if publisher_email:
            # For revision requested or rejected, use the current reviewer comments
            notif_comments = body.comments if new_status in ("rejected", "revision_requested") else None
            await notify_publisher_review_decision(
                publisher_email=publisher_email,
                content_title=content["title"],
                decision=new_status,
                comments=notif_comments
            )

        # Log consensus audit event
        await log_audit_event(
            actor_id=current_user.id,
            action=f"CONTENT_REVIEW_CONSENSUS_{new_status.upper()}",
            target_table="content_items",
            target_id=content_id,
            new_value={"new_status": new_status},
            ip_address=get_client_ip(request),
        )

    # Audit submission
    await log_audit_event(
        actor_id=current_user.id,
        action="REVIEW_DECISION_SUBMITTED",
        target_table="review_decisions",
        target_id=updated_slot["id"],
        new_value={
            "content_id": str(content_id),
            "decision": body.decision.value,
            "content_title": content["title"],
        },
        ip_address=get_client_ip(request),
    )

    log.info(
        "review_decision_submitted",
        reviewer=str(current_user.id),
        content_id=str(content_id),
        decision=body.decision.value,
    )

    return ReviewDecisionResponse(
        id=updated_slot["id"],
        content_id=updated_slot["content_id"],
        reviewer_id=updated_slot["reviewer_id"],
        decision=ReviewDecision(updated_slot["decision"]),
        comments=updated_slot.get("comments"),
        reviewed_at=updated_slot.get("reviewed_at"),
        created_at=updated_slot["created_at"],
    )


# ── Get Review Comments ───────────────────────────────────────────────────────

@router.get(
    "/{content_id}/comments",
    summary="Get reviewer comments for a content item",
)
async def get_reviewer_comments(
    content_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    """
    Publishers can see comments on their own content.
    Operators and reviewers can see all comments.
    """
    # 1. If publisher, verify ownership
    if current_user.role == UserRole.PUBLISHER:
        content = await fetchrow(
            "SELECT submitted_by FROM content_items WHERE id = $1 AND deleted_at IS NULL",
            content_id
        )
        if not content:
            raise HTTPException(status_code=404, detail="Content not found")
        if content["submitted_by"] != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view comments on your own submissions.",
            )

    decisions = await fetch(
        "SELECT id, decision, comments, reviewed_at, reviewer_id FROM review_decisions WHERE content_id = $1 AND decision != 'pending'",
        content_id
    )

    comments = []
    for d in decisions:
        comment_entry = {
            "decision": d["decision"],
            "comments": d.get("comments"),
            "reviewed_at": d.get("reviewed_at"),
        }
        # Hide reviewer identity from publishers
        if current_user.role in (UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN):
            comment_entry["reviewer_id"] = d.get("reviewer_id")

        comments.append(comment_entry)

    return {"content_id": str(content_id), "comments": comments}
