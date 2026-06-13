"""
BRCRN Knowledge Center — Manual Importer Executor
Initializes the database pool and executes the scraper importer pipeline.
"""

from __future__ import annotations

import asyncio
import structlog

from app.db.database import init_db_pool, close_db_pool
from app.services.imports.importer import run_scraper_importer

# Configure basic console logging
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)

log = structlog.get_logger(__name__)


async def main():
    try:
        # Initialize connection pool
        await init_db_pool()
        
        # Run scraper importer
        await run_scraper_importer()
        
    except Exception as e:
        log.exception("manual_import_run_failed", error=str(e))
    finally:
        # Clean shutdown of DB pool
        await close_db_pool()


if __name__ == "__main__":
    asyncio.run(main())
