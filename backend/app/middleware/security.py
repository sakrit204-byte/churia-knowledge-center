"""
BRCRN Knowledge Center — Security Middleware Stack
"""

from __future__ import annotations

import time
import uuid
from typing import Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings

log = structlog.get_logger(__name__)


# ─────────────────────────────────────────────────────────────
# SECURITY HEADERS
# ─────────────────────────────────────────────────────────────

class SecurityHeadersMiddleware(BaseHTTPMiddleware):

    SECURITY_HEADERS = {
        "X-Frame-Options": "DENY",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
        "X-Content-Type-Options": "nosniff",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": (
            "camera=(), microphone=(), geolocation=(), "
            "interest-cohort=(), payment=()"
        ),
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: blob: https:; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        ),
        "Server": "BRCRN-API",
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:

        response = await call_next(request)

        for header, value in self.SECURITY_HEADERS.items():
            response.headers[header] = value

        # FIXED
        if "X-Powered-By" in response.headers:
            del response.headers["X-Powered-By"]

        return response


# ─────────────────────────────────────────────────────────────
# REQUEST LOGGING
# ─────────────────────────────────────────────────────────────

class RequestLoggingMiddleware(BaseHTTPMiddleware):

    SKIP_PATHS = {"/health", "/metrics", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next: Callable) -> Response:

        request_id = str(uuid.uuid4())
        start = time.perf_counter()

        structlog.contextvars.clear_contextvars()

        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        request.state.request_id = request_id

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        if request.url.path not in self.SKIP_PATHS:
            log.info(
                "http_request",
                status_code=response.status_code,
                duration_ms=duration_ms,
                ip=self._get_ip(request),
                user_agent=request.headers.get("User-Agent", "")[:256],
            )

        response.headers["X-Request-ID"] = request_id

        return response

    @staticmethod
    def _get_ip(request: Request) -> str:

        cf = request.headers.get("CF-Connecting-IP")

        if cf:
            return cf

        fwd = request.headers.get("X-Forwarded-For")

        if fwd:
            return fwd.split(",")[0].strip()

        return request.client.host if request.client else "unknown"


# ─────────────────────────────────────────────────────────────
# LOGIN PROTECTION
# ─────────────────────────────────────────────────────────────

class LoginProtectionMiddleware(BaseHTTPMiddleware):

    def __init__(self, app, redis_client=None) -> None:
        super().__init__(app)

        self._attempts: dict[str, dict] = {}
        self._redis = redis_client

    async def dispatch(self, request: Request, call_next: Callable) -> Response:

        if request.url.path != f"{settings.API_V1_PREFIX}/auth/login":
            return await call_next(request)

        ip = self._get_ip(request)

        locked_until = await self._get_lockout(ip)

        if locked_until and locked_until > time.time():

            remaining = int(locked_until - time.time())

            log.warning(
                "login_blocked_lockout",
                ip=ip,
                remaining_seconds=remaining,
            )

            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "message": (
                        "Too many failed attempts. "
                        f"Try again in {remaining // 60 + 1} minute(s)."
                    ),
                },
                headers={"Retry-After": str(remaining)},
            )

        response = await call_next(request)

        if response.status_code == 401:
            await self._record_failure(ip)

        elif response.status_code == 200:
            await self._clear_failures(ip)

        return response

    @staticmethod
    def _get_ip(request: Request) -> str:

        cf = request.headers.get("CF-Connecting-IP")

        if cf:
            return cf

        fwd = request.headers.get("X-Forwarded-For")

        if fwd:
            return fwd.split(",")[0].strip()

        return request.client.host if request.client else "unknown"

    async def _get_lockout(self, ip: str) -> float | None:

        record = self._attempts.get(ip, {})

        return record.get("locked_until")

    async def _record_failure(self, ip: str) -> None:

        record = self._attempts.setdefault(
            ip,
            {
                "count": 0,
                "locked_until": None,
            },
        )

        record["count"] += 1

        log.warning(
            "login_failure_recorded",
            ip=ip,
            attempt=record["count"],
        )

        if record["count"] >= settings.MAX_LOGIN_ATTEMPTS:

            record["locked_until"] = (
                time.time()
                + (settings.LOCKOUT_MINUTES * 60)
            )

            log.warning(
                "login_ip_locked",
                ip=ip,
                lockout_minutes=settings.LOCKOUT_MINUTES,
            )

    async def _clear_failures(self, ip: str) -> None:

        self._attempts.pop(ip, None)