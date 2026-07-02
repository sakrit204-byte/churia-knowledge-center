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
from app.core.request_ip import get_client_ip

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
                ip=get_client_ip(request),
                user_agent=request.headers.get("User-Agent", "")[:256],
            )

        response.headers["X-Request-ID"] = request_id

        return response


# ─────────────────────────────────────────────────────────────
# LOGIN PROTECTION
# ─────────────────────────────────────────────────────────────

class LoginProtectionMiddleware(BaseHTTPMiddleware):
    """
    Per-IP login lockout. Backed by Redis so the limit is shared across workers
    and survives restarts, with a bounded in-process fallback when Redis is
    unavailable. The client IP comes from the trusted-proxy-aware helper, so
    forwarded-header spoofing cannot reset the counter or evade the lock.
    """

    _FAIL_PREFIX = "login:fail:"
    _LOCK_PREFIX = "login:lock:"
    _MEM_CAP = 10000

    def __init__(self, app, redis_client=None) -> None:
        super().__init__(app)
        self._redis = redis_client
        self._redis_disabled = False
        self._mem: dict[str, dict] = {}

    async def _get_redis(self):
        if self._redis is None and not self._redis_disabled:
            try:
                import redis.asyncio as aioredis  # noqa: PLC0415
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
                await client.ping()
                self._redis = client
            except Exception as exc:  # noqa: BLE001
                log.warning("login_lockout_redis_unavailable", error=str(exc))
                self._redis_disabled = True
        return self._redis

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path != f"{settings.API_V1_PREFIX}/auth/login":
            return await call_next(request)

        ip = get_client_ip(request)
        remaining = await self._lock_remaining(ip)
        if remaining > 0:
            log.warning("login_blocked_lockout", ip=ip, remaining_seconds=remaining)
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
            await self._clear(ip)
        return response

    async def _lock_remaining(self, ip: str) -> int:
        """Seconds remaining on the lock for *ip* (0 if not locked)."""
        redis = await self._get_redis()
        if redis is not None:
            try:
                ttl = await redis.ttl(self._LOCK_PREFIX + ip)
                return ttl if ttl and ttl > 0 else 0
            except Exception:  # noqa: BLE001
                pass
        rec = self._mem.get(ip)
        if rec and rec.get("locked_until", 0) > time.time():
            return int(rec["locked_until"] - time.time())
        return 0

    async def _record_failure(self, ip: str) -> None:
        window = settings.LOCKOUT_MINUTES * 60
        redis = await self._get_redis()
        if redis is not None:
            try:
                key = self._FAIL_PREFIX + ip
                count = await redis.incr(key)
                if count == 1:
                    await redis.expire(key, window)
                if count >= settings.MAX_LOGIN_ATTEMPTS:
                    await redis.set(self._LOCK_PREFIX + ip, "1", ex=window)
                    await redis.delete(key)
                    log.warning("login_ip_locked", ip=ip, lockout_minutes=settings.LOCKOUT_MINUTES)
                return
            except Exception:  # noqa: BLE001
                pass
        # In-memory fallback (bounded so it can't grow without limit).
        if len(self._mem) > self._MEM_CAP:
            self._mem.clear()
        rec = self._mem.setdefault(ip, {"count": 0, "locked_until": 0})
        rec["count"] += 1
        if rec["count"] >= settings.MAX_LOGIN_ATTEMPTS:
            rec["locked_until"] = time.time() + window
            log.warning("login_ip_locked", ip=ip, lockout_minutes=settings.LOCKOUT_MINUTES)

    async def _clear(self, ip: str) -> None:
        redis = await self._get_redis()
        if redis is not None:
            try:
                await redis.delete(self._FAIL_PREFIX + ip, self._LOCK_PREFIX + ip)
                return
            except Exception:  # noqa: BLE001
                pass
        self._mem.pop(ip, None)