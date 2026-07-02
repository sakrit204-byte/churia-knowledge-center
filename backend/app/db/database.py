"""
BRCRN Knowledge Center — Database Connection Management
Using direct asyncpg pool for PostgreSQL operations, removing Supabase.
Initializes the database schema on startup if it doesn't exist.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import asyncpg
import structlog

from app.core.config import settings

log = structlog.get_logger(__name__)

# Module-level singletons
_db_pool: asyncpg.Pool | None = None


async def init_db_pool() -> None:
    """Create asyncpg connection pool and initialize the database schema."""
    global _db_pool

    # Replace postgresql+asyncpg:// with postgresql:// for asyncpg DSN
    dsn = settings.DATABASE_URL
    if dsn.startswith("postgresql+asyncpg://"):
        dsn = dsn.replace("postgresql+asyncpg://", "postgresql://")

    _db_pool = await asyncpg.create_pool(
        dsn=dsn,
        min_size=2,
        max_size=settings.DATABASE_POOL_SIZE,
        max_inactive_connection_lifetime=300,
        command_timeout=60,
        server_settings={
            "application_name": "brcrn_backend"
        },
    )

    log.info(
        "db_pool_initialized",
        pool_size=settings.DATABASE_POOL_SIZE
    )

    # Automatically execute schema.sql on startup
    await init_db_schema()


async def init_db_schema() -> None:
    """Read schema.sql and execute it to verify tables exist."""
    schema_path = Path(__file__).parent / "schema.sql"
    if not schema_path.exists():
        log.warning("schema_sql_not_found", path=str(schema_path))
        return

    try:
        schema_sql = schema_path.read_text(encoding="utf-8")
        pool = get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(schema_sql)
        log.info("database_schema_initialized")
    except Exception as exc:
        log.error("database_schema_initialization_failed", error=str(exc))
        raise


async def close_db_pool() -> None:
    """Close database pool."""
    global _db_pool

    if _db_pool:
        await _db_pool.close()
        _db_pool = None

    log.info("db_pool_closed")


def get_db_pool() -> asyncpg.Pool:
    """Return asyncpg pool."""
    if _db_pool is None:
        raise RuntimeError(
            "DB pool not initialized. Call init_db_pool() first."
        )

    return _db_pool


# ── Direct SQL Helpers ────────────────────────────────────────────────────────

async def execute(query: str, *args) -> str:
    """Execute a write/update query and return status."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        return await conn.execute(query, *args)


async def fetch(query: str, *args) -> list[asyncpg.Record]:
    """Execute a select query and return multiple records."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        return await conn.fetch(query, *args)


async def fetchrow(query: str, *args) -> asyncpg.Record | None:
    """Execute a select query and return a single record or None."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow(query, *args)


async def fetchval(query: str, *args):
    """Execute a query and return a single value (e.g. COUNT(*))."""
    pool = get_db_pool()
    async with pool.acquire() as conn:
        return await conn.fetchval(query, *args)


@asynccontextmanager
async def transaction():
    """
    Acquire a pooled connection inside a single transaction, for multi-statement
    atomic operations (e.g. advisory-locked count-then-update). All statements
    run on the yielded connection; the block commits on success, rolls back on
    exception. Use ``conn.execute/fetch/fetchrow/fetchval`` inside.
    """
    pool = get_db_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            yield conn


# ── Health Check ─────────────────────────────────────────────────────────────

async def check_db_health() -> bool:
    """Return True if DB reachable."""
    try:
        pool = get_db_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return True
    except Exception:
        return False