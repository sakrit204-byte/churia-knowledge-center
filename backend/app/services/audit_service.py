"""
BRCRN Knowledge Center — Audit Service
Centralised writer for the local audit_logs table.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import structlog
from app.db.database import execute

log = structlog.get_logger(__name__)


async def log_audit_event(
    action: str,
    actor_id: str | UUID | None = None,
    target_table: str | None = None,
    target_id: str | UUID | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """
    Insert a row into the audit_logs table in the local PostgreSQL database.
    This function never raises — audit failures are logged but
    must not break the primary operation.
    """
    try:
        actor_uuid = UUID(str(actor_id)) if actor_id else None
        target_uuid = UUID(str(target_id)) if target_id else None

        # Convert dictionaries to JSON strings for PostgreSQL JSONB format
        old_json = json.dumps(old_value) if old_value else None
        new_json = json.dumps(new_value) if new_value else None

        await execute(
            """
            INSERT INTO audit_logs (actor_id, action, target_table, target_id, old_value, new_value, ip_address)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            actor_uuid,
            action.upper(),
            target_table,
            target_uuid,
            old_json,
            new_json,
            ip_address,
        )

    except Exception as exc:
        log.error(
            "audit_log_write_failed",
            action=action,
            actor_id=str(actor_id) if actor_id else None,
            error=str(exc),
        )
