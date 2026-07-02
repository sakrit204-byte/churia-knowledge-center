"""
BRCRN Import Endpoints

- POST /imports/start                  : run the built-in BRCRN crawl (operator+)
- POST /imports/sources                : register a generic API/URL source (superadmin)
- GET  /imports/sources                : list registered sources (superadmin)
- DELETE /imports/sources/{id}         : remove a source (superadmin)
- POST /imports/sources/{id}/run       : ingest a source now (superadmin)
"""

from __future__ import annotations

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import require_operator, require_superadmin
from app.db.database import execute, fetch, fetchrow
from app.schemas.schemas import (
    ImportSourceCreate,
    ImportSourceResponse,
    UserProfile,
)
from app.worker.celery_app import (
    run_brcrn_import_task,
    run_import_source_task,
)

router = APIRouter()


# ── Built-in BRCRN crawl ──────────────────────────────────────────────────────

@router.post("/start")
async def start_import(
    operator: Annotated[UserProfile, Depends(require_operator)],
):
    """
    Start the BRCRN background import. Operator+ only — imports are heavy and
    write to shared storage, so this must never be publicly triggerable.
    """
    task = run_brcrn_import_task.delay()
    return {
        "message": "BRCRN import started",
        "task_id": task.id,
    }


# ── Generic external API/URL sources (superadmin) ─────────────────────────────

def _row_to_source(row) -> ImportSourceResponse:
    last_result = row["last_result"]
    # asyncpg returns JSONB as a string — decode for the response model.
    if isinstance(last_result, str):
        try:
            last_result = json.loads(last_result)
        except ValueError:
            last_result = None

    return ImportSourceResponse(
        id=row["id"],
        name=row["name"],
        url=row["url"],
        is_active=row["is_active"],
        created_at=row["created_at"],
        last_run_at=row["last_run_at"],
        last_status=row["last_status"],
        last_error=row["last_error"],
        last_result=last_result,
    )


@router.post(
    "/sources",
    response_model=ImportSourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a generic external API/URL source (SuperAdmin)",
)
async def create_source(
    body: ImportSourceCreate,
    admin: Annotated[UserProfile, Depends(require_superadmin)],
):
    row = await fetchrow(
        """
        INSERT INTO import_sources (name, url, headers, created_by)
        VALUES ($1, $2, $3, $4)
        RETURNING *
        """,
        body.name,
        body.url,
        json.dumps(body.headers or {}),
        admin.id,
    )
    return _row_to_source(row)


@router.get(
    "/sources",
    response_model=list[ImportSourceResponse],
    summary="List registered import sources (SuperAdmin)",
)
async def list_sources(
    admin: Annotated[UserProfile, Depends(require_superadmin)],
):
    rows = await fetch("SELECT * FROM import_sources ORDER BY created_at DESC")
    return [_row_to_source(r) for r in rows]


@router.delete(
    "/sources/{source_id}",
    summary="Delete an import source (SuperAdmin)",
)
async def delete_source(
    source_id: UUID,
    admin: Annotated[UserProfile, Depends(require_superadmin)],
):
    result = await execute("DELETE FROM import_sources WHERE id = $1", source_id)
    # asyncpg returns e.g. "DELETE 1"; "DELETE 0" means nothing matched.
    if result.endswith("0"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    return {"success": True, "message": "Import source deleted"}


@router.post(
    "/sources/{source_id}/run",
    summary="Ingest an import source now (SuperAdmin)",
)
async def run_source_endpoint(
    source_id: UUID,
    admin: Annotated[UserProfile, Depends(require_superadmin)],
):
    source = await fetchrow("SELECT id FROM import_sources WHERE id = $1", source_id)
    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    task = run_import_source_task.delay(str(source_id))
    return {
        "message": "Import source run started",
        "source_id": str(source_id),
        "task_id": task.id,
    }
