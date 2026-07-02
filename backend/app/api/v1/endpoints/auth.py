"""
BRCRN Knowledge Center — Authentication Endpoints
Local PostgreSQL auth management replacing Supabase.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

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
from app.db.database import execute, fetchrow, fetchval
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
from app.services.email_service import send_welcome_email
from app.services.audit_service import log_audit_event

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Register ─────────────────────────────────────────────────────────────────

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register a new publisher account",
    description=(
        "Self-registration creates a **publisher** account. "
        "All other roles must be assigned by a SuperAdmin. "
        "Email verification is required before submitting content."
    ),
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

    # 2. Hash password and insert user profile.
    #    Self-registration only ever creates a reader (viewer) or a researcher
    #    (publisher). Reviewer/operator/superadmin are assigned by an admin or
    #    created directly in the database — never via this endpoint.
    pwd_hash = hash_password(body.password)
    new_role = (
        UserRole.PUBLISHER.value if body.account_type == "researcher"
        else UserRole.VIEWER.value
    )
    try:
        user_row = await fetchrow(
            """
            INSERT INTO users (email, password_hash, full_name, organization, institution_id, role, is_active, email_verified)
            VALUES ($1, $2, $3, $4, $5, $6, TRUE, FALSE)
            RETURNING id
            """,
            body.email,
            pwd_hash,
            body.full_name,
            body.organization,
            body.institution_id,
            new_role,
        )
    except Exception as exc:
        log.error("registration_db_failed", email=body.email, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Account creation failed. Please try again.",
        ) from exc

    user_id = user_row["id"]

    # 3. Log audit event
    await log_audit_event(
        actor_id=user_id,
        action="USER_REGISTERED",
        target_table="users",
        target_id=user_id,
        new_value={"email": body.email, "role": new_role},
        ip_address=ip,
    )

    # 4. Send welcome email (async via Celery)
    await send_welcome_email(email=body.email, full_name=body.full_name)

    log.info("user_registered", email=body.email, user_id=str(user_id), ip=ip)

    return {
        "success": True,
        "message": "Account created. Please check your email to verify your address.",
        "user_id": user_id,
    }


# ── Login ─────────────────────────────────────────────────────────────────────

_REFRESH_COOKIE = "refresh_token"
_REFRESH_COOKIE_PATH = f"{settings.API_V1_PREFIX}/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    """Store the refresh token in an httpOnly cookie so JS/XSS cannot read it.
    Scoped to the auth path + SameSite=Lax to limit CSRF exposure."""
    response.set_cookie(
        key=_REFRESH_COOKIE,
        value=token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        path=_REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(_REFRESH_COOKIE, path=_REFRESH_COOKIE_PATH)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and receive JWT tokens",
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
):
    ip = get_client_ip(request)

    # 1. Fetch user by email
    user = await fetchrow(
        "SELECT id, password_hash, role, is_active, deleted_at FROM users WHERE email = $1",
        body.email
    )

    if not user:
        log.warning("login_failed_user_not_found", email=body.email, ip=ip)
        await log_audit_event(
            action="LOGIN_FAILURE",
            new_value={"email": body.email, "reason": "User not found"},
            ip_address=ip,
            user_agent=request.headers.get("User-Agent", ""),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 2. Verify password hash
    if not verify_password(body.password, user["password_hash"]):
        log.warning("login_failed_wrong_password", email=body.email, ip=ip)
        await log_audit_event(
            action="LOGIN_FAILURE",
            new_value={"email": body.email, "reason": "Password incorrect"},
            ip_address=ip,
            user_agent=request.headers.get("User-Agent", ""),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # 3. Check account state
    if not user["is_active"] or user["deleted_at"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated",
        )

    user_id = user["id"]
    role = user["role"]

    # 4. Issue access and refresh tokens
    access_token = create_access_token(subject=user_id, role=role)
    refresh_token = create_refresh_token(subject=user_id)

    # 5. Update last_login_at
    await execute(
        "UPDATE users SET last_login_at = $1 WHERE id = $2",
        datetime.now(UTC),
        user_id
    )

    # 6. Audit log
    await log_audit_event(
        actor_id=user_id,
        action="LOGIN_SUCCESS",
        target_table="users",
        target_id=user_id,
        ip_address=ip,
        user_agent=request.headers.get("User-Agent", ""),
    )

    log.info("user_logged_in", user_id=str(user_id), role=role, ip=ip)

    # Refresh token → httpOnly cookie (not readable by JS). The access token is
    # returned in the body for the SPA to hold in memory and send as a Bearer.
    _set_refresh_cookie(response, refresh_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user_id,
        role=UserRole(role),
    )


# ── Refresh Token ─────────────────────────────────────────────────────────────

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Exchange refresh token for a new access token",
)
async def refresh_token(request: Request, response: Response, body: RefreshRequest | None = None):
    ip = get_client_ip(request)

    # Prefer the httpOnly cookie; fall back to the body for non-browser clients.
    token = request.cookies.get(_REFRESH_COOKIE) or (body.refresh_token if body else None)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token provided",
        )

    try:
        payload = decode_token(token, expected_type="refresh")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        ) from exc

    user_id_str = payload["sub"]
    try:
        user_id = UUID(user_id_str)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid token subject")

    # Verify user is still active
    user = await fetchrow(
        "SELECT id, role, is_active, deleted_at FROM users WHERE id = $1",
        user_id
    )

    if not user or not user["is_active"] or user["deleted_at"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is no longer active",
        )

    new_access = create_access_token(subject=user["id"], role=user["role"])
    new_refresh = create_refresh_token(subject=user["id"])

    # Rotate the refresh cookie on every use.
    _set_refresh_cookie(response, new_refresh)

    return TokenResponse(
        access_token=new_access,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=user["id"],
        role=UserRole(user["role"]),
    )


# ── Logout ────────────────────────────────────────────────────────────────────

@router.post(
    "/logout",
    summary="Clear the refresh-token cookie",
)
async def logout(response: Response):
    """Clear the httpOnly refresh cookie. The short-lived access token is held
    only in the client's memory, so dropping it there completes sign-out."""
    _clear_refresh_cookie(response)
    return {"success": True}


# ── Current User ──────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get current user profile",
)
async def get_me(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    return current_user


# ── Update Own Profile ────────────────────────────────────────────────────────

@router.patch(
    "/me",
    response_model=UserProfile,
    summary="Update own profile (name, organization)",
)
async def update_profile(
    body: UpdateProfileRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    update_fields = []
    params = []
    param_idx = 1

    if body.full_name is not None:
        update_fields.append(f"full_name = ${param_idx}")
        params.append(body.full_name)
        param_idx += 1

    if body.organization is not None:
        update_fields.append(f"organization = ${param_idx}")
        params.append(body.organization)
        param_idx += 1

    if not update_fields:
        return current_user

    # Add user_id to params
    params.append(current_user.id)
    query = f"UPDATE users SET {', '.join(update_fields)} WHERE id = ${param_idx} RETURNING *"
    
    updated_user = await fetchrow(query, *params)
    
    return UserProfile(
        id=updated_user["id"],
        email=updated_user["email"],
        full_name=updated_user["full_name"],
        role=UserRole(updated_user["role"]),
        organization=updated_user.get("organization"),
        is_active=updated_user["is_active"],
        email_verified=updated_user["email_verified"],
        mfa_enabled=updated_user["mfa_enabled"],
        created_at=updated_user["created_at"],
        last_login_at=updated_user.get("last_login_at"),
    )


# ── SuperAdmin: Change User Role ──────────────────────────────────────────────

@router.patch(
    "/users/{user_id}/role",
    summary="Change a user's role (SuperAdmin only)",
    dependencies=[Depends(require_superadmin)],
)
async def change_user_role(
    user_id: UUID,
    body: UpdateUserRoleRequest,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    request: Request,
):
    ip = get_client_ip(request)

    # Fetch old role for audit
    user = await fetchrow("SELECT role, email FROM users WHERE id = $1", user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    old_role = user["role"]

    # Enforce reviewer seat limit (max 3 reviewers)
    if body.role == UserRole.REVIEWER:
        count = await fetchval(
            "SELECT COUNT(*) FROM users WHERE role = 'reviewer' AND is_active = TRUE AND deleted_at IS NULL"
        )
        if count and count >= 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum of 3 reviewers are allowed. Revoke another reviewer's role first.",
            )

    await execute(
        "UPDATE users SET role = $1 WHERE id = $2",
        body.role.value,
        user_id
    )

    await log_audit_event(
        actor_id=current_user.id,
        action="USER_ROLE_CHANGED",
        target_table="users",
        target_id=user_id,
        old_value={"role": old_role},
        new_value={"role": body.role.value, "reason": body.reason},
        ip_address=ip,
    )

    log.info("user_role_changed", target_user=str(user_id), old=old_role, new=body.role.value, by=str(current_user.id))

    return {"success": True, "message": f"Role updated to {body.role.value}"}
