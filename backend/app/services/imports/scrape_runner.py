"""
One-shot scrape runner, launched as a detached subprocess by the admin
"Scraping" tab. It runs a full discovery crawl, records the outcome in the
``scrape_runs`` row it was given, and then unloads the local model so the ~5 GB
is freed as soon as the run finishes.

Usage (internal):  python -m app.services.imports.scrape_runner <run_id>
"""

from __future__ import annotations

import asyncio
import json
import sys
from uuid import UUID

from app.core.config import settings
from app.db.database import init_db_pool, close_db_pool, execute
from app.services.imports.run_importer import run_discovery


def _unload_model() -> None:
    """Best-effort: tell Ollama to drop the model from RAM immediately."""
    if not settings.LOCAL_MODEL_ENABLED:
        return
    try:
        import requests  # noqa: PLC0415
        base = settings.LOCAL_MODEL_BASE_URL.rstrip("/")
        if base.endswith("/v1"):
            base = base[: -len("/v1")]
        requests.post(
            f"{base}/api/generate",
            json={"model": settings.LOCAL_MODEL, "keep_alive": 0},
            timeout=15,
        )
    except Exception:  # noqa: BLE001
        pass


async def _run(run_id: str) -> None:
    await init_db_pool()
    try:
        try:
            stats = await run_discovery(full=True)
            await execute(
                "UPDATE scrape_runs SET status='success', stats=$1, finished_at=NOW() WHERE id=$2",
                json.dumps(stats or {}), UUID(run_id),
            )
        except Exception as exc:  # noqa: BLE001
            await execute(
                "UPDATE scrape_runs SET status='failed', error=$1, finished_at=NOW() WHERE id=$2",
                str(exc)[:2000], UUID(run_id),
            )
    finally:
        await close_db_pool()
    # Free the model RAM now that the run is done.
    _unload_model()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python -m app.services.imports.scrape_runner <run_id>")
        sys.exit(1)
    asyncio.run(_run(sys.argv[1]))
