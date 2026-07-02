"""
API keys + the external data API.

- Superadmins issue/revoke keys for partner websites (the full key is returned
  once at creation).
- External sites call the /data endpoints with an ``X-API-Key`` header to pull
  the published documents directly — the same data the site shows, no RAG tool
  or scraping required.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.api.deps import get_client_ip, get_current_user, require_superadmin
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import UserProfile
from app.services.api_key_service import generate_api_key, hash_key
from app.services.audit_service import log_audit_event

log = structlog.get_logger(__name__)

admin_router = APIRouter(prefix="/admin/api-keys", tags=["API Keys — Admin"])
data_router = APIRouter(prefix="/data", tags=["Data API (key auth)"])


# ── API-key authentication ────────────────────────────────────────────────────

async def require_api_key(
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> dict:
    """Authenticate an external caller by their API key."""
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Send it in the 'X-API-Key' header.",
        )
    row = await fetchrow(
        "SELECT * FROM api_keys WHERE key_hash = $1 AND is_active = TRUE",
        hash_key(x_api_key),
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked API key.",
        )
    await execute("UPDATE api_keys SET last_used_at = NOW() WHERE id = $1", row["id"])
    return dict(row)


# ── Admin: manage keys (superadmin only) ──────────────────────────────────────

@admin_router.get("", summary="List issued API keys")
async def list_keys(_su: UserProfile = Depends(require_superadmin)):
    rows = await fetch(
        """
        SELECT id, name, key_prefix, scopes, is_active, last_used_at, created_at
        FROM api_keys ORDER BY created_at DESC
        """
    )
    return {"items": [dict(r) for r in rows]}


@admin_router.post("", status_code=status.HTTP_201_CREATED, summary="Issue a new API key")
async def create_key(
    body: dict,
    request: Request,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    _su: UserProfile = Depends(require_superadmin),
):
    name = (body.get("name") or "").strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="A name/label for the key is required.")
    full, prefix, key_hash = generate_api_key()
    row = await fetchrow(
        """
        INSERT INTO api_keys (name, key_prefix, key_hash, created_by)
        VALUES ($1, $2, $3, $4)
        RETURNING id, name, key_prefix, created_at
        """,
        name, prefix, key_hash, current_user.id,
    )
    await log_audit_event(
        actor_id=current_user.id, action="API_KEY_ISSUED", target_table="api_keys",
        target_id=row["id"], new_value={"name": name}, ip_address=get_client_ip(request),
    )
    # The full key is returned ONCE — it is never retrievable again.
    return {
        "id": row["id"], "name": row["name"], "key_prefix": row["key_prefix"],
        "api_key": full,
        "warning": "Copy this key now — it is shown only once and cannot be recovered.",
    }


@admin_router.delete("/{key_id}", summary="Revoke an API key")
async def revoke_key(
    key_id: uuid.UUID,
    request: Request,
    current_user: Annotated[UserProfile, Depends(get_current_user)],
    _su: UserProfile = Depends(require_superadmin),
):
    await execute("UPDATE api_keys SET is_active = FALSE WHERE id = $1", key_id)
    await log_audit_event(
        actor_id=current_user.id, action="API_KEY_REVOKED", target_table="api_keys",
        target_id=key_id, ip_address=get_client_ip(request),
    )
    return {"success": True}


# ── Public: the API users guide ───────────────────────────────────────────────

@data_router.get("/guide", response_class=PlainTextResponse, summary="API users guide (markdown)")
async def api_guide():
    p = Path("docs/API_USERS_GUIDE.md")
    if not p.exists():
        raise HTTPException(status_code=404, detail="Guide not available")
    return PlainTextResponse(p.read_text(encoding="utf-8"), media_type="text/markdown")


@data_router.get("/onboarding", response_class=PlainTextResponse, summary="API access onboarding & prerequisites")
async def api_onboarding():
    p = Path("docs/API_ACCESS_ONBOARDING.md")
    if not p.exists():
        raise HTTPException(status_code=404, detail="Onboarding guide not available")
    return PlainTextResponse(p.read_text(encoding="utf-8"), media_type="text/markdown")


# ── External data API (API-key authenticated) ─────────────────────────────────

def _doc(row: dict) -> dict:
    from app.api.v1.endpoints.content import _storage_url  # noqa: PLC0415
    import json  # noqa: PLC0415
    meta = row.get("metadata")
    if isinstance(meta, str):
        try: meta = json.loads(meta)
        except Exception: meta = {}
    return {
        "id": str(row["id"]),
        "title": row["title"],
        "abstract": row.get("abstract"),
        "content_type": row["content_type"],
        "tags": row.get("tags") or [],
        "language": row.get("language", "en"),
        "publication_year": row.get("publication_year"),
        "published_at": row.get("published_at").isoformat() if row.get("published_at") else None,
        "file_url": _storage_url(row.get("file_path")),
        "thumbnail_url": _storage_url(row.get("thumbnail_path")),
        "metadata": meta or {},
    }


@data_router.get("/documents", summary="List all published documents (API key)")
async def data_documents(
    _key: Annotated[dict, Depends(require_api_key)],
    content_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    conds = ["status = 'published'", "deleted_at IS NULL"]
    params: list = []
    if content_type:
        params.append(content_type); conds.append(f"content_type = ${len(params)}")
    if q:
        params.append(f"%{q}%"); conds.append(f"(title ILIKE ${len(params)} OR abstract ILIKE ${len(params)})")
    where = " AND ".join(conds)
    total = await fetchval(f"SELECT COUNT(*) FROM content_items WHERE {where}", *params) or 0
    params.append(limit); lp = len(params)
    params.append(offset); op = len(params)
    rows = await fetch(
        f"SELECT * FROM content_items WHERE {where} ORDER BY published_at DESC NULLS LAST LIMIT ${lp} OFFSET ${op}",
        *params,
    )
    return {"total": total, "limit": limit, "offset": offset, "documents": [_doc(dict(r)) for r in rows]}


@data_router.get("/documents/{doc_id}", summary="Get one published document (API key)")
async def data_document(doc_id: uuid.UUID, _key: Annotated[dict, Depends(require_api_key)]):
    row = await fetchrow(
        "SELECT * FROM content_items WHERE id = $1 AND status = 'published' AND deleted_at IS NULL",
        doc_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    return _doc(dict(row))
