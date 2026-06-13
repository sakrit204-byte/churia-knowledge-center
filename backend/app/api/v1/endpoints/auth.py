"""
BRCRN Knowledge Center — Authentication Endpoints
Defines local authentication routes.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID
import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import (
    get_current_user,
    get_client_ip,
    require_superadmin,
)
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.database import execute, fetchrow
from app.schemas.schemas import (
    LoginRequest,
    RegisterRequest,
    RefreshRequest,
    TokenResponse,
    UpdateProfileRequest,
    UpdateUserRoleRequest,
    UserProfile,
    UserRole,
)

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Register ─────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register a new publisher account",
)
async def register(
    body: RegisterRequest,
    request: Request,
):
    ip = get_client_ip(request)

    # 1. Check if email already exists
    existing = await fetchrow("SELECT id FROM users WHERE email = $1", body.email)
    if existing:
        log.warning("registration_email_taken", email=body.email, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration failed. This email may already be in use.",
        )

    # 2. Hash password and insert user profile
    pwd_hash = hash_password(body.password)
    try:
        user_row = await fetchrow(
            """
            INSERT INTO users (email, password_hash, full_name, organization, role, is_active, email_verified)
            VALUES ($1, $2, $3, $4, $5, TRUE, FALSE)
            RETURNING id
            """,
            body.email,
            pwd_hash,
            body.full_name,
            body.organization,
            UserRole.PUBLISHER.value,
        )
    except Exception as exc:
        log.error("registration_db_failed", email=body.email, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Account creation failed. Please try again.",
        ) from exc

    user_id = user_row["id"]
    log.info("user_registered", email=body.email, user_id=str(user_id), ip=ip)

    return {
        "success": True,
        "message": "Account created successfully.",
        "user_id": user_id,
    }


# ── Login ─────────────────────────────────────────────────────────────────────

@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT tokens",
)
async def login(
    body: LoginRequest,
    request: Request,
):
    ip = get_client_ip(request)

    # 1. Fetch user by email
    user = await fetchrow(
        "SELECT id, email, password_hash, role, full_name, is_active FROM users WHERE email = $1 AND deleted_at IS NULL",
        body.email
    )

    if not user:
        log.warning("login_failed_user_not_found", email=body.email, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 2. Check active
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account has been deactivated.",
        )

    # 3. Verify password
    if not verify_password(body.password, user["password_hash"]):
        log.warning("login_failed_invalid_password", email=body.email, ip=ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 4. Generate tokens
    access_token = create_access_token(subject=user["id"], role=user["role"])
    refresh_token = create_refresh_token(subject=user["id"])

    # Update last login time
    await execute(
        "UPDATE users SET last_login_at = NOW() WHERE id = $1",
        user["id"]
    )

    log.info("login_success", email=user["email"], user_id=str(user["id"]), ip=ip)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        email=user["email"],
        role=user["role"],
        full_name=user["full_name"],
    )


# ── Refresh ───────────────────────────────────────────────────────────────────

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access tokens",
)
async def refresh(
    body: RefreshRequest,
    request: Request,
):
    ip = get_client_ip(request)

    try:
        payload = decode_token(body.refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type.",
            )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token subject.",
            )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is expired or invalid.",
        ) from exc

    # Fetch user
    user = await fetchrow(
        "SELECT id, email, role, full_name, is_active FROM users WHERE id = $1 AND deleted_at IS NULL",
        UUID(user_id)
    )

    if not user or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer active.",
        )

    access_token = create_access_token(subject=user["id"], role=user["role"])
    refresh_token = create_refresh_token(subject=user["id"])

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        email=user["email"],
        role=user["role"],
        full_name=user["full_name"],
    )


# ── Profile ───────────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserProfile,
    summary="Retrieve current user profile",
)
async def get_me(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    return current_user


@router.put(
    "/me",
    response_model=UserProfile,
    summary="Update current user profile info",
)
async def update_me(
    body: UpdateProfileRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    full_name = body.full_name if body.full_name is not None else current_user.full_name
    organization = body.organization if body.organization is not None else current_user.organization

    await execute(
        "UPDATE users SET full_name = $1, organization = $2 WHERE id = $3",
        full_name,
        organization,
        current_user.id
    )

    updated_row = await fetchrow(
        "SELECT id, email, full_name, role, organization, is_active, email_verified, created_at FROM users WHERE id = $1",
        current_user.id
    )

    return UserProfile(
        id=updated_row["id"],
        email=updated_row["email"],
        full_name=updated_row["full_name"],
        role=UserRole(updated_row["role"]),
        organization=updated_row["organization"],
        is_active=updated_row["is_active"],
        email_verified=updated_row["email_verified"],
        created_at=updated_row["created_at"],
    )


# ── Role Management (Admin only) ──────────────────────────────────────────────

@router.patch(
    "/users/{user_id}/role",
    response_model=UserProfile,
    summary="Alter user role (SuperAdmin only)",
)
async def update_user_role(
    user_id: UUID,
    body: UpdateUserRoleRequest,
    current_user: Annotated[UserProfile, Depends(require_superadmin)],
):
    # Enforce that user cannot change their own role
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot alter your own administrative role.",
        )

    updated = await fetchrow(
        "UPDATE users SET role = $1 WHERE id = $2 RETURNING id, email, full_name, role, organization, is_active, email_verified, created_at",
        body.role.value,
        user_id
    )

    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return UserProfile(
        id=updated["id"],
        email=updated["email"],
        full_name=updated["full_name"],
        role=UserRole(updated["role"]),
        organization=updated["organization"],
        is_active=updated["is_active"],
        email_verified=updated["email_verified"],
        created_at=updated["created_at"],
    )
