"""
BRCRN Knowledge Center — Main Application Entrypoint
Bootstraps FastAPI, configures CORS, mounts storage routes, and runs the continuous background scraper task.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import structlog

from app.core.config import settings
from app.db.database import init_db_pool, close_db_pool, check_db_health
from app.api.v1.router import api_router

# Configure structural logging
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)

log = structlog.get_logger(__name__)

# References to background tasks to prevent garbage collection and allow clean cancellation
_scraper_task: asyncio.Task | None = None


async def continuous_scraper_loop() -> None:
    """Run the BS4 scraper pipeline in a continuous loop while the backend is active."""
    log.info("continuous_scraper_loop_started")
    
    # Wait initially for database pool to settle
    await asyncio.sleep(10)
    
    while True:
        try:
            log.info("continuous_scraper_tick_start")
            
            from app.services.imports.importer import run_scraper_importer
            imported = await run_scraper_importer()
            
            log.info("continuous_scraper_tick_finished", new_items_imported=imported)
        except asyncio.CancelledError:
            log.info("continuous_scraper_loop_cancelled")
            break
        except Exception as exc:
            log.error("continuous_scraper_tick_failed", error=str(exc))
            
        # Run the scraper once per hour (3600 seconds)
        # For testing and immediate feedback, we sleep 3600 seconds.
        try:
            await asyncio.sleep(3600)
        except asyncio.CancelledError:
            log.info("continuous_scraper_loop_sleep_interrupted")
            break


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handles connection pool lifecycle and triggers background services."""
    global _scraper_task
    
    # ── Startup ──
    log.info("app_starting")
    # Initialize connection pool & apply migrations
    await init_db_pool()
    
    # Spawn continuous background scraper
    _scraper_task = asyncio.create_task(
        continuous_scraper_loop(),
        name="continuous_scraper_task"
    )
    
    yield
    
    # ── Shutdown ──
    log.info("app_stopping")
    
    # Cancel background scraper task
    if _scraper_task:
        log.info("cancelling_background_scraper")
        _scraper_task.cancel()
        try:
            await _scraper_task
        except asyncio.CancelledError:
            pass
        _scraper_task = None
        
    # Close database connection pool
    await close_db_pool()
    log.info("app_stopped")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware config
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Local Storage for PDF Documents and Thumbnails Serving
# Creates the directory structure if not exists, then mounts
import os
os.makedirs("storage/documents", exist_ok=True)
os.makedirs("storage/thumbnails", exist_ok=True)
app.mount("/storage", StaticFiles(directory="storage"), name="storage")


# Root health checks
@app.get("/health", tags=["System"])
async def health_check():
    db_ok = await check_db_health()
    return {
        "status": "healthy" if db_ok else "unhealthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
    }


# Mount all endpoints under API router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
