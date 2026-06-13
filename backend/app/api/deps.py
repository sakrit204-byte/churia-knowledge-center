"""
BRCRN Knowledge Center — FastAPI Dependencies
Local database connections and role checks, removing Supabase.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

import structlog
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from jose import JWTError

from app.core.config import settings
from app.core.security import decode_token, extract_role, extract_user_id
from app.db.database import fetchrow, fetchval
from app.schemas.schemas import UserProfile, UserRole

log = structlog.get_logger(__name__)

# ── Token Extraction ──────────────────────────────────────────────────────────

def _extract_bearer_token(authorization: str | None) -> str | None:
    """Parse 'Bearer <token>' from Authorization header."""
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


# ── Current User Dependencies ─────────────────────────────────────────────────

async def get_current_user_payload(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> dict:
    """
    Extract and validate the JWT from the Authorization header.
    Returns the decoded payload dict.
    Raises 401 if token is missing or invalid.
    """
    token = _extract_bearer_token(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(token, expected_type="access")
    except JWTError as exc:
        log.warning("invalid_jwt", error=str(exc), ip=request.client.host if request.client else None)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Bind user context to log records for this request
    structlog.contextvars.bind_contextvars(
        user_id=payload.get("sub"),
        user_role=payload.get("user_role"),
    )
    return payload


async def get_current_user(
    payload: Annotated[dict, Depends(get_current_user_payload)],
) -> UserProfile:
    """
    Fetch full user profile from database using JWT payload.
    Verifies the account is still active (handles deactivated users).
    """
    user_id = extract_user_id(payload)

    user_data = await fetchrow(
        "SELECT * FROM users WHERE id = $1 AND is_active = TRUE AND deleted_at IS NULL",
        user_id
    )

    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated",
        )

    return UserProfile(
        id=user_data["id"],
        email=user_data["email"],
        full_name=user_data["full_name"],
        role=UserRole(user_data["role"]),
        organization=user_data.get("organization"),
        is_active=user_data["is_active"],
        email_verified=user_data["email_verified"],
        mfa_enabled=user_data["mfa_enabled"],
        created_at=user_data["created_at"],
        last_login_at=user_data.get("last_login_at"),
    )


# ── Role Guard Factories ──────────────────────────────────────────────────────

_ROLE_HIERARCHY: dict[str, int] = {
    "public": 0,
    "publisher": 1,
    "operator": 2,
    "reviewer": 3,
    "superadmin": 4,
}


def require_role(*allowed_roles: UserRole):
    """
    Factory that requires the user to have one of the specified roles.
    Reviewers are treated as having operator-level access.
    """
    min_level = min(_ROLE_HIERARCHY.get(r.value, 99) for r in allowed_roles)

    async def _check(
        current_user: Annotated[UserProfile, Depends(get_current_user)],
    ) -> UserProfile:
        user_level = _ROLE_HIERARCHY.get(current_user.role.value, 0)
        if user_level < min_level:
            log.warning(
                "access_denied",
                required_roles=[r.value for r in allowed_roles],
                user_role=current_user.role.value,
                user_id=str(current_user.id),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {[r.value for r in allowed_roles]}",
            )
        return current_user

    return _check


# Pre-built role guards for convenience
require_publisher = require_role(UserRole.PUBLISHER, UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN)
require_operator  = require_role(UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN)
require_reviewer  = require_role(UserRole.REVIEWER, UserRole.SUPERADMIN)
require_superadmin = require_role(UserRole.SUPERADMIN)


# ── IP Address Extraction ─────────────────────────────────────────────────────

def get_client_ip(request: Request) -> str:
    """Extract real client IP, respecting Cloudflare/proxy headers."""
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# ── Email Verification Guard ──────────────────────────────────────────────────

async def require_verified_email(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
) -> UserProfile:
    """Ensure the user has verified their email before performing this action."""
    if not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email verification required. Please check your inbox.",
        )
    return current_user


# ── Content Ownership Guard ───────────────────────────────────────────────────

async def verify_content_ownership_or_admin(
    content_id: UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
) -> None:
    """
    Verify the current user owns the content item, or is operator/above.
    Used for endpoints where publishers can only modify their own content.
    """
    if current_user.role in (UserRole.OPERATOR, UserRole.REVIEWER, UserRole.SUPERADMIN):
        return  # Admins pass through

    row = await fetchrow(
        "SELECT submitted_by, author_ids FROM content_items WHERE id = $1 AND deleted_at IS NULL",
        content_id
    )

    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Content not found")

    author_ids = row.get("author_ids") or []
    if row["submitted_by"] != current_user.id and current_user.id not in author_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this content item",
        )
