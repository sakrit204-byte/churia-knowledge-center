"""
BRCRN Knowledge Center — Audit Logging Service
Logs user actions and system changes to the immutable audit_logs database table.
"""

from __future__ import annotations

import json
from uuid import UUID
from typing import Any
import structlog

from app.db.database import execute

log = structlog.get_logger(__name__)


async def log_audit_action(
    actor_id: UUID | None,
    action: str,
    target_table: str | None = None,
    target_id: UUID | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    """Insert an entry into the audit_logs table."""
    try:
        old_val_json = json.dumps(old_value) if old_value is not None else None
        new_val_json = json.dumps(new_value) if new_value is not None else None

        await execute(
            """
            INSERT INTO audit_logs (actor_id, action, target_table, target_id, old_value, new_value, ip_address)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            actor_id,
            action,
            target_table,
            target_id,
            old_val_json,
            new_val_json,
            ip_address,
        )
        log.info(
            "audit_logged",
            actor_id=str(actor_id) if actor_id else "system",
            action=action,
            target_table=target_table,
            target_id=str(target_id) if target_id else None,
        )
    except Exception as exc:
        log.error(
            "audit_logging_failed",
            action=action,
            error=str(exc),
        )
        # We fail silently to not block the main transaction in case of audit logging errors,
        # but in production, this should raise or be queued.
