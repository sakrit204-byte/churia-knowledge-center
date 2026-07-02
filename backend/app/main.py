"""
BRCRN Knowledge Center — FastAPI Application
Main application factory with:
  - Startup/shutdown lifespan (PostgreSQL pool, Sentry)
  - Security middleware stack
  - Rate limiting
  - CORS (strict allowlist)
  - Global exception handlers
  - API router mounting
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.database import (
    close_db_pool,
    init_db_pool,
)
from app.middleware.security import (
    LoginProtectionMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
)
import os
from fastapi.staticfiles import StaticFiles

log = structlog.get_logger(__name__)


# ── Rate Limiter ──────────────────────────────────────────────────────────────

# Use Redis for shared rate-limit state when configured; otherwise fall back to
# in-memory (single-process) so the API runs without a Redis dependency.
_rl_storage = settings.REDIS_URL if settings.REDIS_URL.startswith(("redis://", "rediss://")) else "memory://"
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.RATE_LIMIT_PUBLIC],
    storage_uri=_rl_storage,
)


# ── Application Lifespan ──────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    # ── Startup ──────────────────────────────────────────────
    configure_logging()
    log.info("brcrn_backend_starting", version=settings.APP_VERSION, env=settings.APP_ENV)

    # Sentry error tracking
    if settings.SENTRY_DSN:
        import sentry_sdk  # noqa: PLC0415
        from sentry_sdk.integrations.fastapi import FastApiIntegration  # noqa: PLC0415
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration  # noqa: PLC0415
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            integrations=[FastApiIntegration(), SqlalchemyIntegration()],
            environment=settings.APP_ENV,
            traces_sample_rate=0.1 if settings.is_production else 0.0,
        )
        log.info("sentry_initialized")

    # Create storage folders locally
    os.makedirs("storage/documents", exist_ok=True)
    os.makedirs("storage/thumbnails", exist_ok=True)

    await init_db_pool()

    # Kick off a full multi-site PDF discovery as soon as the backend starts.
    # Enqueued to Celery (non-blocking); requires a running worker. Failures to
    # enqueue (e.g. broker down) must never block startup.
    if settings.DISCOVERY_ON_STARTUP:
        try:
            from app.worker.celery_app import run_discovery_task  # noqa: PLC0415
            run_discovery_task.delay(full=True)
            log.info("startup_discovery_enqueued")
        except Exception as exc:  # noqa: BLE001
            log.warning("startup_discovery_enqueue_failed", error=str(exc))

    log.info("brcrn_backend_ready")

    yield

    # ── Shutdown ─────────────────────────────────────────────
    log.info("brcrn_backend_shutting_down")
    await close_db_pool()
    log.info("brcrn_backend_stopped")


# ── Application Factory ───────────────────────────────────────────────────────

def create_app() -> FastAPI:
    # Ensure storage directories exist before mounting StaticFiles
    os.makedirs("storage/documents", exist_ok=True)
    os.makedirs("storage/thumbnails", exist_ok=True)

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Secure REST API for the BRCRN Interactive Knowledge Center — "
            "Government of Nepal · Ministry of Forests and Environment"
        ),
        docs_url="/docs" if not settings.is_production else None,   # Disable Swagger in prod
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── Rate Limiting ─────────────────────────────────────────
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # ── CORS ──────────────────────────────────────────────────
    # Strict allowlist — no wildcard
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )

    # ── Security Middleware (order matters — outermost applied last) ──────────
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(LoginProtectionMiddleware)

    # ── Exception Handlers ────────────────────────────────────

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return clean validation errors without leaking internal details."""
        errors: list[dict[str, Any]] = []
        for err in exc.errors():
            errors.append({
                "field": " → ".join(str(loc) for loc in err["loc"] if loc != "body"),
                "message": err["msg"],
            })
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"success": False, "message": "Validation failed", "errors": errors},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch-all handler — never expose stack traces in production."""
        request_id = getattr(request.state, "request_id", "unknown")
        log.error(
            "unhandled_exception",
            request_id=request_id,
            path=request.url.path,
            error=str(exc),
            exc_info=True,
        )
        message = (
            "An unexpected error occurred. Please try again or contact support."
            if settings.is_production
            else str(exc)
        )
        # This handler runs in Starlette's outermost error middleware, which is
        # OUTSIDE CORSMiddleware — so we must attach CORS headers ourselves.
        # Without them the browser blocks the 500 and the client sees an opaque
        # "Network Error" instead of the real message.
        headers: dict[str, str] = {}
        origin = request.headers.get("origin")
        if origin and origin in settings.allowed_origins_list:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
            headers["Vary"] = "Origin"
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"success": False, "message": message, "request_id": request_id},
            headers=headers,
        )

    # ── API Routes ────────────────────────────────────────────
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    # ── Local File Storage Mount ──────────────────────────────
    app.mount("/storage", StaticFiles(directory="storage"), name="storage")

    return app


# ── Entry Point ───────────────────────────────────────────────────────────────
app = create_app()
