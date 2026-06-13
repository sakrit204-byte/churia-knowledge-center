"""
BRCRN Knowledge Center — Review & Consensus Endpoints
Implements the 3-reviewer consensus rules, Operator bypass daily 12:00-13:00 window checks,
and active bypass countdown statistics.
"""

from __future__ import annotations

import json
from uuid import UUID
from datetime import datetime, time, timedelta, UTC
from typing import Annotated, Literal
import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, require_reviewer, require_operator
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import UserProfile, UserRole
from app.services.audit_service import log_audit_action

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/review", tags=["Review Consensus"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class DecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    comments: str | None = Field(None, max_length=1000)


class BypassRequest(BaseModel):
    bypass_reason: str = Field(..., min_length=10)


# ── Helpers ──────────────────────────────────────────────────────────────────

def get_bypass_window_status_dict() -> dict:
    """Calculate the status and timer offsets for the daily 12:00-13:00 bypass window."""
    now = datetime.now()  # System local time
    current_time_of_day = now.time()
    
    start_time = time(12, 0, 0)
    end_time = time(13, 0, 0)
    
    is_unlocked = start_time <= current_time_of_day <= end_time
    
    if is_unlocked:
        window_end = datetime.combine(now.date(), end_time)
        time_remaining_seconds = int((window_end - now).total_seconds())
        time_until_unlock_seconds = 0
    else:
        time_remaining_seconds = 0
        target_today = datetime.combine(now.date(), start_time)
        if now > target_today:
            # The window for today has already passed; next unlock is tomorrow at 12:00
            target_tomorrow = target_today + timedelta(days=1)
            time_until_unlock_seconds = int((target_tomorrow - now).total_seconds())
        else:
            time_until_unlock_seconds = int((target_today - now).total_seconds())
            
    return {
        "is_unlocked": is_unlocked,
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "time_until_unlock_seconds": max(0, time_until_unlock_seconds),
        "time_remaining_seconds": max(0, time_remaining_seconds),
    }


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get(
    "/bypass-status",
    summary="Get active countdown and lock status for Operator bypass",
)
async def get_bypass_status(
    current_user: Annotated[UserProfile, Depends(get_current_user)]
):
    """Returns whether the 12:00-13:00 daily bypass window is open and ticking countdowns."""
    status_info = get_bypass_window_status_dict()
    
    # Calculate bypass count today in database
    today_start = datetime.combine(datetime.now().date(), time(0, 0, 0))
    bypassed_today = await fetchval(
        "SELECT COUNT(*) FROM content_items WHERE bypass_review = TRUE AND published_at >= $1",
        today_start
    )
    
    status_info.update({
        "bypass_count_today": bypassed_today or 0,
        "max_bypass_per_day": settings.BYPASS_MAX_PER_DAY,
    })
    return status_info


@router.get(
    "/queue",
    summary="List all content items pending consensus review",
)
async def get_review_queue(
    current_user: Annotated[UserProfile, Depends(require_reviewer)]
):
    """
    Lists all documents currently 'under_review'.
    Returns voter slots showing decision progress.
    """
    try:
        # Fetch publications currently under review
        items = await fetch(
            """
            SELECT c.id, c.title, c.abstract, c.content_type, c.publication_year, c.submitted_at,
                   u.full_name as submitter_name
            FROM content_items c
            LEFT JOIN users u ON c.submitted_by = u.id
            WHERE c.status = 'under_review' AND c.deleted_at IS NULL
            ORDER BY c.submitted_at ASC
            """
        )
        
        results = []
        for item in items:
            # Fetch decision slots for this content item
            decisions = await fetch(
                """
                SELECT rd.reviewer_id, rd.decision, rd.comments, rd.reviewed_at,
                       u.full_name as reviewer_name
                FROM review_decisions rd
                JOIN users u ON rd.reviewer_id = u.id
                WHERE rd.content_id = $1
                """,
                item["id"]
            )
            
            results.append({
                "id": item["id"],
                "title": item["title"],
                "abstract": item["abstract"],
                "content_type": item["content_type"],
                "publication_year": item["publication_year"],
                "submitted_at": item["submitted_at"],
                "submitter_name": item["submitter_name"],
                "decisions": [dict(d) for d in decisions],
                "votes_cast": sum(1 for d in decisions if d["decision"] != "pending"),
                "total_slots": len(decisions),
            })
            
        return results
    except Exception as exc:
        log.error("review_queue_fetch_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve review queue.",
        )


@router.post(
    "/{content_id}/decision",
    summary="Submit review vote/comments for a publication",
)
async def submit_decision(
    content_id: UUID,
    body: DecisionRequest,
    current_user: Annotated[UserProfile, Depends(require_reviewer)]
):
    """
    Registers a reviewer's decision.
    Checks consensus if all slots have been voted on (majority rule of 3).
    """
    # 1. Verify that the reviewer is assigned to this content item
    slot = await fetchrow(
        "SELECT id, decision FROM review_decisions WHERE content_id = $1 AND reviewer_id = $2",
        content_id, current_user.id
    )
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned as a reviewer for this document.",
        )
    
    if slot["decision"] != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already submitted your decision for this document.",
        )

    try:
        # 2. Record vote
        await execute(
            """
            UPDATE review_decisions
            SET decision = $1, comments = $2, reviewed_at = NOW()
            WHERE content_id = $3 AND reviewer_id = $4
            """,
            body.decision,
            body.comments,
            content_id,
            current_user.id
        )
        
        log.info(
            "review_decision_registered",
            content_id=str(content_id),
            reviewer_id=str(current_user.id),
            decision=body.decision
        )

        # 3. Check consensus
        all_slots = await fetch(
            "SELECT decision FROM review_decisions WHERE content_id = $1",
            content_id
        )

        total_slots = len(all_slots)
        votes = [s["decision"] for s in all_slots]
        pending_count = votes.count("pending")
        approved_count = votes.count("approved")
        rejected_count = votes.count("rejected")

        new_status = "under_review"
        
        # Consensus rules: Majority rule out of the slots
        # For a 3-reviewer layout:
        # 2 approvals -> Published
        # 2 rejections -> Rejected
        if pending_count == 0:
            if approved_count >= 2:
                new_status = "published"
            elif rejected_count >= 2:
                new_status = "rejected"

            # Apply final status change
            if new_status in ["published", "rejected"]:
                published_at_val = datetime.now(UTC) if new_status == "published" else None
                await execute(
                    "UPDATE content_items SET status = $1, published_at = $2, updated_at = NOW() WHERE id = $3",
                    new_status,
                    published_at_val,
                    content_id
                )
                
                # Log audit
                await log_audit_action(
                    actor_id=None,  # System automated consensus
                    action=f"consensus_{new_status}",
                    target_table="content_items",
                    target_id=content_id,
                    new_value={"status": new_status, "votes": votes}
                )
                log.info("reviewer_consensus_reached", content_id=str(content_id), final_status=new_status)

        return {
            "success": True,
            "message": "Review decision submitted successfully.",
            "consensus_status": new_status,
            "votes_cast": f"{approved_count} Approved, {rejected_count} Rejected, {pending_count} Pending",
        }
    except Exception as exc:
        log.error("decision_submission_failed", content_id=str(content_id), error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record review decision.",
        )


@router.post(
    "/{content_id}/bypass",
    summary="Bypass consensus review and publish instantly (Operator lock enforced)",
)
async def bypass_consensus(
    content_id: UUID,
    body: BypassRequest,
    current_user: Annotated[UserProfile, Depends(require_operator)]
):
    """
    Allows Operators or Admins to force publish a document.
    Enforces time lock window (MUST be local time 12:00-13:00).
    Enforces daily rate-limit lock (settings.BYPASS_MAX_PER_DAY).
    """
    # 1. Enforce 12:00-13:00 window limit
    window = get_bypass_window_status_dict()
    if not window["is_unlocked"]:
        log.warning(
            "bypass_rejected_outside_window",
            user_id=str(current_user.id),
            time=window["current_time"]
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Review bypass is locked. Administrative bypass is only permitted between 12:00 and 13:00 daily.",
        )

    # 2. Check document status (must be under review)
    doc = await fetchrow(
        "SELECT status FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Publication not found.",
        )
    
    if doc["status"] != "under_review":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot bypass review for document in '{doc['status']}' state.",
        )

    # 3. Check daily limit limit
    today_start = datetime.combine(datetime.now().date(), time(0, 0, 0))
    bypassed_today = await fetchval(
        "SELECT COUNT(*) FROM content_items WHERE bypass_review = TRUE AND published_at >= $1",
        today_start
    )
    if bypassed_today and bypassed_today >= settings.BYPASS_MAX_PER_DAY:
        log.warning("bypass_rejected_daily_limit_exceeded", user_id=str(current_user.id))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Bypass limit reached. Only {settings.BYPASS_MAX_PER_DAY} consensus bypasses are permitted per day.",
        )

    # 4. Perform bypass
    try:
        await execute(
            """
            UPDATE content_items
            SET status = 'published',
                bypass_review = TRUE,
                bypassed_by = $1,
                bypass_reason = $2,
                published_at = NOW(),
                updated_at = NOW()
            WHERE id = $3
            """,
            current_user.id,
            body.bypass_reason,
            content_id
        )

        # Audit log bypass action
        await log_audit_action(
            actor_id=current_user.id,
            action="operator_bypass_publish",
            target_table="content_items",
            target_id=content_id,
            new_value={"bypass_reason": body.bypass_reason}
        )

        log.info("content_bypassed_and_published", content_id=str(content_id), operator_id=str(current_user.id))
        return {
            "success": True,
            "message": "Consensus review bypassed successfully. Document published.",
        }
    except Exception as exc:
        log.error("bypass_failed", content_id=str(content_id), error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to apply consensus bypass.",
        )
