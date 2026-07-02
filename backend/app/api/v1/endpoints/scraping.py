"""
Admin "Scraping" controls.

A superadmin starts a document-discovery run from the dashboard. The run is a
detached subprocess (the crawl + local-model classification), so the request
returns immediately. Each run is recorded in ``scrape_runs`` — that history is
the "last updates" table. The model is loaded only for the run and unloaded when
it finishes (see scrape_runner).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_client_ip, get_current_user, require_superadmin
from app.core.config import settings
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import UserProfile
from app.services.audit_service import log_audit_event

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/admin/scrape", tags=["Scraping — Admin"])


@router.get("/runs", summary="List recent scrape runs (last updates)")
async def list_runs(_su: UserProfile = Depends(require_superadmin)):
    rows = await fetch(
        """
        SELECT id, status, trigger, stats, error, started_at, finished_at
        FROM scrape_runs ORDER BY started_at DESC LIMIT 30
        """
    )
    items = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("stats"), str):
            try:
                d["stats"] = json.loads(d["stats"])
            except Exception:  # noqa: BLE001
                d["stats"] = {}
        items.append(d)
    return {
        "items": items,
        "model": settings.LOCAL_MODEL,
        "model_enabled": settings.LOCAL_MODEL_ENABLED,
    }


@router.post("/run", status_code=status.HTTP_202_ACCEPTED, summary="Start a document-discovery run")
async def start_run(
    request: Request,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    _su: UserProfile = Depends(require_superadmin),
):
    # Don't start a second run while one is genuinely in progress (a row stuck
    # 'running' for >2h is treated as stale so the button never locks up).
    active = await fetchval(
        "SELECT COUNT(*) FROM scrape_runs WHERE status = 'running' AND started_at > NOW() - INTERVAL '2 hours'"
    )
    if active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A scrape run is already in progress.")

    row = await fetchrow(
        "INSERT INTO scrape_runs (status, trigger, triggered_by) VALUES ('running', 'manual', $1) RETURNING id, status, started_at",
        current_user.id,
    )
    run_id = str(row["id"])

    try:
        kwargs = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if os.name == "nt":
            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP — survives the request.
            kwargs["creationflags"] = 0x00000008 | 0x00000200
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen(
            [sys.executable, "-m", "app.services.imports.scrape_runner", run_id],
            **kwargs,
        )
    except Exception as exc:  # noqa: BLE001
        await execute(
            "UPDATE scrape_runs SET status='failed', error=$1, finished_at=NOW() WHERE id=$2",
            f"could not start runner: {exc}", row["id"],
        )
        raise HTTPException(status_code=500, detail="Could not start the scrape process.")

    await log_audit_event(
        actor_id=current_user.id, action="SCRAPE_RUN_STARTED", target_table="scrape_runs",
        target_id=row["id"], ip_address=get_client_ip(request),
    )
    return {"id": run_id, "status": "running", "started_at": row["started_at"]}
