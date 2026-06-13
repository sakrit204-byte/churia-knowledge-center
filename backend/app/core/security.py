"""
BRCRN Knowledge Center — Security Utilities
JWT creation/validation, password hashing, token helpers.
All cryptographic operations are centralised here.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import structlog
from jose import JWTError, jwt
import bcrypt

from app.core.config import settings

log = structlog.get_logger(__name__)

# ── Password Hashing ─────────────────────────────────────────────────────────
# Native bcrypt with cost factor 12 — deliberately slow to resist brute-force

def hash_password(plain: str) -> str:
    """Return bcrypt hash of *plain* text password."""
    password_bytes = plain.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Constant-time comparison of plain vs hashed password."""
    try:
        password_bytes = plain.encode("utf-8")
        hashed_bytes = hashed.encode("utf-8")
        return bcrypt.checkpw(password_bytes, hashed_bytes)
    except Exception:
        return False


# ── JWT ───────────────────────────────────────────────────────────────────────
ALGORITHM = "HS256"


def _now() -> datetime:
    return datetime.now(UTC)


def create_access_token(
    subject: str | UUID,
    role: str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """
    Create a short-lived JWT access token.
    *subject* is the public.users.id (UUID).
    *role* is the user_role enum value.
    """
    expire = _now() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "user_role": role,
        "type": "access",
        "iat": _now(),
        "exp": expire,
        "jti": secrets.token_hex(16),   # JWT ID — allows revocation tracking
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(subject: str | UUID) -> str:
    """Create a long-lived refresh token (opaque, stored in Redis)."""
    expire = _now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": "refresh",
        "iat": _now(),
        "exp": expire,
        "jti": secrets.token_hex(32),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decode and validate a JWT.  Raises JWTError on failure.
    Validates: signature, expiry, token type.
    """
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        log.warning("jwt_decode_failed", error=str(exc))
        raise

    if payload.get("type") != expected_type:
        raise JWTError(f"Expected token type '{expected_type}', got '{payload.get('type')}'")

    return payload


def extract_user_id(payload: dict[str, Any]) -> UUID:
    """Extract and parse the user UUID from a decoded JWT payload."""
    try:
        return UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise JWTError("Invalid 'sub' claim in token") from exc


def extract_role(payload: dict[str, Any]) -> str:
    """Extract the user_role claim from a decoded JWT payload."""
    role = payload.get("user_role", "public")
    return role


# ── Supabase JWT Validation ───────────────────────────────────────────────────
def validate_supabase_token(token: str) -> dict[str, Any]:
    """
    Validate a token issued by Supabase Auth (uses SUPABASE_JWT_SECRET).
    Used to verify tokens coming directly from the Supabase client SDK.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=[ALGORITHM],
            options={"verify_aud": False},   # Supabase tokens may have custom audience
        )
        return payload
    except JWTError as exc:
        log.warning("supabase_jwt_validation_failed", error=str(exc))
        raise


# ── CSRF / State Tokens ───────────────────────────────────────────────────────
def generate_csrf_token() -> str:
    """Generate a cryptographically secure CSRF token."""
    return secrets.token_urlsafe(32)


def constant_time_compare(a: str, b: str) -> bool:
    """Timing-safe string comparison to prevent timing attacks."""
    return secrets.compare_digest(
        hashlib.sha256(a.encode()).digest(),
        hashlib.sha256(b.encode()).digest(),
    )


# ── Bypass Confirmation Token ─────────────────────────────────────────────────
def generate_bypass_challenge() -> str:
    """Return the string the operator must type to confirm bypass."""
    return "CONFIRM"


def validate_bypass_confirmation(user_input: str) -> bool:
    return constant_time_compare(user_input.strip().upper(), "CONFIRM")
