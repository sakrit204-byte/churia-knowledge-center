"""
BRCRN Knowledge Center — Forest Ecosystem Digital Gateway Endpoints
Implements forest inventories, DFO/FUG operational plan pipelines, and NFIS sync logs.
"""

from __future__ import annotations

from uuid import UUID
from typing import Annotated
from datetime import datetime

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    get_current_user,
    require_operator,
    require_publisher,
)
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import (
    ForestInventoryCreate,
    ForestInventoryResponse,
    OperationalPlanCreate,
    OperationalPlanDecide,
    OperationalPlanResponse,
    NfisSyncLogResponse,
    UserProfile,
    UserRole,
    PaginatedMeta,
)

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/gateway", tags=["Forest Ecosystem Gateway"])


# ── Forest Inventory Digitalization ───────────────────────────────────────────

@router.post(
    "/inventory",
    response_model=ForestInventoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log a digitized forest inventory — Publisher+",
    dependencies=[Depends(require_publisher)],
)
async def create_inventory(
    body: ForestInventoryCreate,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    row = await fetchrow(
        """
        INSERT INTO forest_inventories (
            forest_name, fug_name, dfo_office, area_hectares, major_species,
            tree_count, carbon_stock_tons, latitude, longitude, created_at, updated_at
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, NOW(), NOW())
        RETURNING *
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

    item = dict(row)
    log.info("forest_inventory_digitized", forest=body.forest_name, user=str(current_user.id))
    return ForestInventoryResponse(**item)


@router.get(
    "/inventory",
    summary="Get all digitized forest inventories",
)
async def list_inventories(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    forest_name: str | None = Query(default=None),
    dfo_office: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    params = []

    if forest_name:
        params.append(f"%{forest_name}%")
        conditions.append(f"forest_name ILIKE ${len(params)}")
    if dfo_office:
        params.append(f"%{dfo_office}%")
        conditions.append(f"dfo_office ILIKE ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"SELECT COUNT(*) FROM forest_inventories {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM forest_inventories
        {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)
    items = [dict(r) for r in rows]

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }


# ── FUG / DFO Operational Plan Pipeline ────────────────────────────────────────

@router.post(
    "/plans",
    response_model=OperationalPlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a Forest Operational Plan for DFO review — Publisher+",
)
async def submit_operational_plan(
    body: OperationalPlanCreate,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    _: None = Depends(require_publisher),
):
    row = await fetchrow(
        """
        INSERT INTO operational_plans (
            forest_name, fug_name, dfo_office, plan_file_path, status,
            submitted_by, submitted_at, expiration_date, created_at
        ) VALUES ($1, $2, $3, $4, 'submitted', $5, NOW(), $6, NOW())
        RETURNING *
        """,
        body.forest_name,
        body.fug_name,
        body.dfo_office,
        body.plan_file_path,
        current_user.id,
        body.expiration_date
    )

    item = dict(row)
    log.info("operational_plan_submitted", forest=body.forest_name, user=str(current_user.id))
    return OperationalPlanResponse(**item)


@router.get(
    "/plans",
    summary="List Forest Operational Plans",
)
async def list_operational_plans(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    status_filter: str | None = Query(default=None, alias="status"),
    dfo_office: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    params = []

    # Publishers only see their own plans
    if current_user.role == UserRole.PUBLISHER:
        params.append(current_user.id)
        conditions.append(f"submitted_by = ${len(params)}")

    if status_filter:
        params.append(status_filter)
        conditions.append(f"status = ${len(params)}")

    if dfo_office:
        params.append(f"%{dfo_office}%")
        conditions.append(f"dfo_office ILIKE ${len(params)}")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_query = f"SELECT COUNT(*) FROM operational_plans {where_clause}"
    total = await fetchval(count_query, *params) or 0

    params.append(limit)
    limit_param = len(params)
    params.append(offset)
    offset_param = len(params)

    select_query = f"""
        SELECT * FROM operational_plans
        {where_clause}
        ORDER BY created_at DESC
        LIMIT ${limit_param} OFFSET ${offset_param}
    """
    rows = await fetch(select_query, *params)
    items = [dict(r) for r in rows]

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }


@router.patch(
    "/plans/{plan_id}/decide",
    response_model=OperationalPlanResponse,
    summary="Approve or request revision for an Operational Plan — Operator+",
)
async def decide_operational_plan(
    plan_id: UUID,
    body: OperationalPlanDecide,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    _: None = Depends(require_operator),
):
    plan = await fetchrow(
        "SELECT * FROM operational_plans WHERE id = $1",
        plan_id
    )

    if not plan:
        raise HTTPException(status_code=404, detail="Operational plan not found")

    approved_by_val = current_user.id if body.status == "approved" else None
    
    updated_row = await fetchrow(
        """
        UPDATE operational_plans
        SET status = $1, approved_by = $2, reviewed_at = NOW(), expiration_date = COALESCE($3, expiration_date)
        WHERE id = $4
        RETURNING *
        """,
        body.status,
        approved_by_val,
        body.expiration_date,
        plan_id
    )

    # Insert notification for the submitter
    if plan["submitted_by"]:
        msg = f"Your Operational Plan for '{plan['forest_name']}' has been {body.status.replace('_', ' ')}."
        await execute(
            """
            INSERT INTO notifications (user_id, type, title, message, related_table, related_id)
            VALUES ($1, 'operational_plan_decision', 'Operational Plan Review', $2, 'operational_plans', $3)
            """,
            plan["submitted_by"],
            msg,
            plan_id
        )

    log.info("operational_plan_decided", plan_id=str(plan_id), decision=body.status, operator=str(current_user.id))
    return OperationalPlanResponse(**dict(updated_row))


# ── NFIS & FAO Linkages Sync ──────────────────────────────────────────────────

@router.post(
    "/sync",
    response_model=NfisSyncLogResponse,
    summary="Trigger database sync with National Forest Information System (NFIS) — Operator+",
    dependencies=[Depends(require_operator)],
)
async def trigger_nfis_sync(
    current_user: Annotated[UserProfile, Depends(get_current_user)],
):
    # Simulate syncing forest inventory and plan data
    inventories_count = await fetchval("SELECT COUNT(*) FROM forest_inventories") or 0
    plans_count = await fetchval("SELECT COUNT(*) FROM operational_plans WHERE status = 'approved'") or 0
    records_synced = inventories_count + plans_count

    # Insert sync log
    row = await fetchrow(
        """
        INSERT INTO nfis_sync_logs (sync_type, status, records_synced, error_message, synced_at)
        VALUES ('all_data', 'success', $1, NULL, NOW())
        RETURNING *
        """,
        records_synced
    )

    item = dict(row)
    log.info("nfis_sync_completed", records=records_synced, operator=str(current_user.id))
    return NfisSyncLogResponse(**item)


@router.get(
    "/sync/logs",
    summary="Get sync logs history — Operator+",
    dependencies=[Depends(require_operator)],
)
async def list_sync_logs(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    total = await fetchval("SELECT COUNT(*) FROM nfis_sync_logs") or 0

    rows = await fetch(
        """
        SELECT * FROM nfis_sync_logs
        ORDER BY synced_at DESC
        LIMIT $1 OFFSET $2
        """,
        limit,
        offset
    )
    items = [dict(r) for r in rows]

    return {
        "items": items,
        "meta": PaginatedMeta(
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + limit) < total,
        ),
    }
