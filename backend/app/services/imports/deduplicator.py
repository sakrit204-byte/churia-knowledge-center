"""
BRCRN Knowledge Center — Scraper Deduplicator
Checks the database to verify if a scraped content item already exists.
"""

from __future__ import annotations

import structlog

from app.db.database import fetchrow

log = structlog.get_logger(__name__)


async def is_duplicate(title: str, source_url: str | None = None) -> bool:
    """
    Check if a publication exists in the database by matching either:
    1. Exact title
    2. The source_url inside the JSONB metadata field
    """
    try:
        # Check by title
        row = await fetchrow(
            "SELECT id FROM content_items WHERE title = $1 AND deleted_at IS NULL",
            title
        )
        if row:
            return True

        # Check by source URL inside metadata JSONB
        if source_url:
            row_meta = await fetchrow(
                "SELECT id FROM content_items WHERE metadata->>'source_url' = $1 AND deleted_at IS NULL",
                source_url
            )
            if row_meta:
                return True

        return False
    except Exception as exc:
        log.error("deduplication_query_failed", title=title, error=str(exc))
        # Default to False in case of errors to avoid locking uploads,
        # but log it.
        return False
