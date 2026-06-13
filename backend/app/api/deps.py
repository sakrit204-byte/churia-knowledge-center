"""
BRCRN Knowledge Center — Route Dependencies
Handles route parameter authorization and dependency injections.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.security import decode_token
from app.db.database import fetchrow
from app.schemas.schemas import UserProfile, UserRole

# Use standard HTTPBearer scheme to retrieve the Authorization header
security_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    """Extract client IP address accounting for proxies."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
) -> UserProfile:
    """Verify bearer token credentials and retrieve user context."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type. Access token required.",
            )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Subject claim missing from token.",
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    # Retrieve user from local database
    user_row = await fetchrow(
        "SELECT id, email, full_name, role, organization, is_active, email_verified, created_at FROM users WHERE id = $1 AND deleted_at IS NULL",
        UUID(user_id)
    )

    if not user_row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists.",
        )

    profile = UserProfile(
        id=user_row["id"],
        email=user_row["email"],
        full_name=user_row["full_name"],
        role=UserRole(user_row["role"]),
        organization=user_row["organization"],
        is_active=user_row["is_active"],
        email_verified=user_row["email_verified"],
        created_at=user_row["created_at"],
    )

    if not profile.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your user account has been deactivated.",
        )

    return profile


# ── Route Guards ─────────────────────────────────────────────────────────────

def require_role(allowed_roles: list[UserRole]):
    """Injectable route guard checking if user role is within allowlist."""
    async def _guard(
        current_user: UserProfile = Depends(get_current_user)
    ) -> UserProfile:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user
    return _guard


# Injectable pre-configured guards
require_publisher = require_role([UserRole.PUBLISHER, UserRole.OPERATOR, UserRole.SUPERADMIN])
require_reviewer = require_role([UserRole.REVIEWER, UserRole.SUPERADMIN])
require_operator = require_role([UserRole.OPERATOR, UserRole.SUPERADMIN])
require_superadmin = require_role([UserRole.SUPERADMIN])
