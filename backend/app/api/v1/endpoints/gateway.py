"""
BRCRN Knowledge Center — Forest Gateway Endpoints
Manages Forest Inventories metrics, FUG/DFO Operational Plans workflows, and NFIS sync logs.
"""

from __future__ import annotations

import json
from uuid import UUID
from datetime import datetime
from typing import Annotated
import structlog
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user, require_publisher
from app.db.database import execute, fetch, fetchrow
from app.schemas.schemas import InventoryCreate, PlanCreate, UserProfile, UserRole

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/gateway", tags=["Forest Gateway"])


# ── Forest Inventories ────────────────────────────────────────────────────────

@router.get(
    "/inventory",
    summary="List all forest inventories metrics",
)
async def list_inventories(
    current_user: Annotated[UserProfile, Depends(get_current_user)]
):
    """Retrieve all forest ecosystem inventories logged in the gateway."""
    try:
        rows = await fetch(
            "SELECT * FROM forest_inventories ORDER BY forest_name ASC, created_at DESC"
        )
        return [dict(r) for r in rows]
    except Exception as exc:
        log.error("gateway_list_inventory_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve forest inventories.",
        )


@router.post(
    "/inventory",
    status_code=status.HTTP_201_CREATED,
    summary="Log a new forest inventory metric",
)
async def create_inventory(
    body: InventoryCreate,
    current_user: Annotated[UserProfile, Depends(require_publisher)]
):
    """Logs species counts, area hectares, tree counts, carbon stock, and location coordinates."""
    try:
        row = await fetchrow(
            """
            INSERT INTO forest_inventories (
                forest_name, fug_name, dfo_office, area_hectares,
                major_species, tree_count, carbon_stock_tons, latitude, longitude,
                created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4,
                $5, $6, $7, $8, $9,
                NOW(), NOW()
            ) RETURNING id
            """,
            body.forest_name,
            body.fug_name,
            body.dfo_office,
            body.area_hectares,
            body.major_species,
            body.tree_count,
            body.carbon_stock_tons,
            body.latitude,
            body.longitude
        )
        log.info("gateway_inventory_created", inventory_id=str(row["id"]), user_id=str(current_user.id))
        return {
            "success": True,
            "message": "Forest inventory metric logged successfully.",
            "inventory_id": row["id"]
        }
    except Exception as exc:
        log.error("gateway_create_inventory_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to log forest inventory metrics.",
        )


# ── Operational Plans ────────────────────────────────────────────────────────

@router.get(
    "/plans",
    summary="List all DFO/FUG Operational Plans",
)
async def list_operational_plans(
    current_user: Annotated[UserProfile, Depends(get_current_user)]
):
    """Retrieve all operational plan documents submitted to the gateway."""
    try:
        rows = await fetch(
            """
            SELECT op.*, u.full_name as submitter_name
            FROM operational_plans op
            LEFT JOIN users u ON op.submitted_by = u.id
            ORDER BY op.submitted_at DESC
            """
        )
        return [dict(r) for r in rows]
    except Exception as exc:
        log.error("gateway_list_plans_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query operational plans.",
        )


@router.post(
    "/plans",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a FUG Operational Plan",
)
async def create_operational_plan(
    body: PlanCreate,
    current_user: Annotated[UserProfile, Depends(require_publisher)]
):
    """Submit a local FUG Operational Plan for review and archiving."""
    try:
        row = await fetchrow(
            """
            INSERT INTO operational_plans (
                forest_name, fug_name, dfo_office, plan_file_path,
                status, submitted_by, submitted_at, created_at
            ) VALUES (
                $1, $2, $3, $4,
                'submitted', $5, NOW(), NOW()
            ) RETURNING id
            """,
            body.forest_name,
            body.fug_name,
            body.dfo_office,
            body.plan_file_path,
            current_user.id
        )
        log.info("gateway_plan_submitted", plan_id=str(row["id"]), user_id=str(current_user.id))
        return {
            "success": True,
            "message": "Operational plan submitted for DFO approval review.",
            "plan_id": row["id"]
        }
    except Exception as exc:
        log.error("gateway_submit_plan_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit operational plan.",
        )


# ── NFIS Sync Logging ─────────────────────────────────────────────────────────

@router.post(
    "/sync",
    status_code=status.HTTP_201_CREATED,
    summary="Log a synchronization event with NFIS",
)
async def log_nfis_sync(
    sync_type: str,
    status_state: str,
    records_synced: int,
    error_message: str | None = None,
    current_user: Annotated[UserProfile, Depends(require_publisher)] = None
):
    """Records an entry in the nfis_sync_logs to track synchronization status with the central gateway."""
    try:
        await execute(
            """
            INSERT INTO nfis_sync_logs (sync_type, status, records_synced, error_message, synced_at)
            VALUES ($1, $2, $3, $4, NOW())
            """,
            sync_type,
            status_state,
            records_synced,
            error_message
        )
        log.info("nfis_sync_logged", sync_type=sync_type, status=status_state, records=records_synced)
        return {
            "success": True,
            "message": "NFIS sync session logged successfully."
        }
    except Exception as exc:
        log.error("nfis_sync_log_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to log synchronization audit event.",
        )
