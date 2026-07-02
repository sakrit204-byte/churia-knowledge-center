"""
Events — public photo/video gallery.

Anyone can browse (no login). Operators/superadmins create events and upload
media. An event is either a *single* photo/video or a *collection* of many,
browsed in a modal. A collection downloads as a ZIP; a single item downloads
directly.
"""

from __future__ import annotations

import os
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.api.deps import get_client_ip, get_current_user, require_operator
from app.core.config import settings
from app.db.database import execute, fetch, fetchrow, fetchval
from app.schemas.schemas import UserProfile
from app.services.audit_service import log_audit_event

log = structlog.get_logger(__name__)

public_router = APIRouter(prefix="/events", tags=["Events — Public"])
admin_router = APIRouter(prefix="/admin/events", tags=["Events — Admin"])

EVENTS_DIR = Path("storage/events")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".ogg"}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _media_url(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith(("http://", "https://")):
        return path
    base = settings.public_backend_base
    if not base:
        return path
    return f"{base}{path}" if path.startswith("/") else f"{base}/{path}"


def _detect_kind(filename: str, content_type: str | None) -> str | None:
    ext = Path(filename or "").suffix.lower()
    if ext in IMAGE_EXTS or (content_type or "").startswith("image/"):
        return "photo"
    if ext in VIDEO_EXTS or (content_type or "").startswith("video/"):
        return "video"
    return None


def _safe_disk_path(file_path: str) -> Path:
    """Map a stored '/storage/events/<uuid>.<ext>' path to the on-disk file,
    refusing anything that escapes the storage directory."""
    p = Path(file_path.lstrip("/")).resolve()
    base = Path("storage").resolve()
    if base != p and base not in p.parents:
        raise HTTPException(status_code=400, detail="Invalid path")
    return p


async def _event_media(event_id) -> list[dict]:
    rows = await fetch(
        "SELECT * FROM event_media WHERE event_id = $1 ORDER BY sort_order, created_at",
        event_id,
    )
    out = []
    for r in rows:
        thumb = _media_url(r["thumbnail_path"])
        if not thumb and r["media_type"] == "photo":
            thumb = _media_url(r["file_path"])
        out.append({
            "id": r["id"],
            "media_type": r["media_type"],
            "file_url": _media_url(r["file_path"]),
            "thumbnail_url": thumb,
            "caption": r["caption"],
            "original_filename": r["original_filename"],
        })
    return out


async def _event_public(row: dict) -> dict:
    media = await _event_media(row["id"])
    cover = _media_url(row.get("cover_path"))
    if not cover and media:
        photo = next((m for m in media if m["media_type"] == "photo"), None)
        src = photo or media[0]
        cover = src.get("thumbnail_url") or src.get("file_url")
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "kind": row["kind"],
        "cover_url": cover,
        "media_count": len(media),
        "media": media,
        "created_at": row["created_at"],
    }


# ── Public endpoints (no auth) ────────────────────────────────────────────────

@public_router.get("", summary="List events (public)")
async def list_events(limit: int = 24, offset: int = 0):
    rows = await fetch(
        "SELECT * FROM events WHERE deleted_at IS NULL ORDER BY created_at DESC LIMIT $1 OFFSET $2",
        limit, offset,
    )
    total = await fetchval("SELECT COUNT(*) FROM events WHERE deleted_at IS NULL") or 0
    items = [await _event_public(dict(r)) for r in rows]
    return {"items": items, "total": total}


@public_router.get("/{event_id}", summary="Event detail with media (public)")
async def get_event(event_id: uuid.UUID):
    row = await fetchrow("SELECT * FROM events WHERE id = $1 AND deleted_at IS NULL", event_id)
    if not row:
        raise HTTPException(status_code=404, detail="Event not found")
    return await _event_public(dict(row))


@public_router.get("/media/{media_id}/download", summary="Download a single media file")
async def download_media(media_id: uuid.UUID):
    row = await fetchrow("SELECT * FROM event_media WHERE id = $1", media_id)
    if not row:
        raise HTTPException(status_code=404, detail="Media not found")
    p = _safe_disk_path(row["file_path"])
    if not p.exists():
        raise HTTPException(status_code=404, detail="File missing")
    return FileResponse(str(p), filename=row["original_filename"] or p.name)


@public_router.get("/{event_id}/download", summary="Download a whole collection as a ZIP")
async def download_collection(event_id: uuid.UUID):
    ev = await fetchrow("SELECT * FROM events WHERE id = $1 AND deleted_at IS NULL", event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    media = await fetch(
        "SELECT * FROM event_media WHERE event_id = $1 ORDER BY sort_order, created_at",
        event_id,
    )
    if not media:
        raise HTTPException(status_code=404, detail="No media to download")

    # Write the zip to a temp file (memory-friendly for large videos), then
    # stream it and delete it afterwards. STORED — videos don't recompress.
    tmp = tempfile.NamedTemporaryFile(prefix="ckc_ev_", suffix=".zip", delete=False)
    tmp_path = tmp.name
    tmp.close()
    used: set[str] = set()
    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_STORED) as zf:
        for m in media:
            try:
                p = _safe_disk_path(m["file_path"])
            except HTTPException:
                continue
            if not p.exists():
                continue
            name = m["original_filename"] or p.name
            arc = name
            n = 1
            while arc in used:
                arc = f"{Path(name).stem}_{n}{Path(name).suffix}"
                n += 1
            used.add(arc)
            zf.write(str(p), arcname=arc)

    safe = "".join(c for c in (ev["title"] or "collection") if c.isalnum() or c in " -_").strip() or "collection"
    return FileResponse(
        tmp_path,
        media_type="application/zip",
        filename=f"{safe}.zip",
        background=BackgroundTask(os.remove, tmp_path),
    )


# ── Admin endpoints (operator+) ───────────────────────────────────────────────

@admin_router.post("", status_code=status.HTTP_201_CREATED, summary="Create an event")
async def create_event(
    request: Request,
    title: Annotated[str, Form()],
    description: Annotated[str, Form()] = "",
    kind: Annotated[str, Form()] = "collection",
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    _op: UserProfile = Depends(require_operator),
):
    if kind not in ("single", "collection"):
        kind = "collection"
    row = await fetchrow(
        "INSERT INTO events (title, description, kind, created_by) VALUES ($1, $2, $3, $4) RETURNING *",
        title, description, kind, current_user.id,
    )
    await log_audit_event(
        actor_id=current_user.id, action="EVENT_CREATED", target_table="events",
        target_id=row["id"], new_value={"title": title, "kind": kind},
        ip_address=get_client_ip(request),
    )
    return await _event_public(dict(row))


@admin_router.post("/{event_id}/media", status_code=status.HTTP_201_CREATED, summary="Upload a photo/video")
async def upload_event_media(
    event_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    caption: Annotated[str, Form()] = "",
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    _op: UserProfile = Depends(require_operator),
):
    ev = await fetchrow("SELECT id FROM events WHERE id = $1 AND deleted_at IS NULL", event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")

    kind = _detect_kind(file.filename, file.content_type)
    if not kind:
        raise HTTPException(status_code=400, detail="Only image or video files are allowed.")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file.")
    if len(data) > settings.MAX_MEDIA_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum is {settings.MAX_MEDIA_SIZE_MB} MB.",
        )

    EVENTS_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "").suffix.lower() or (".jpg" if kind == "photo" else ".mp4")
    fname = f"{uuid.uuid4()}{ext}"
    with open(EVENTS_DIR / fname, "wb") as f:
        f.write(data)
    db_path = f"/storage/events/{fname}"

    order = await fetchval("SELECT COUNT(*) FROM event_media WHERE event_id = $1", event_id) or 0
    row = await fetchrow(
        """
        INSERT INTO event_media
            (event_id, media_type, file_path, caption, sort_order, file_size_bytes, original_filename)
        VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING *
        """,
        event_id, kind, db_path, caption, order, len(data), (file.filename or fname)[:255],
    )
    # First photo becomes the cover if none set yet.
    if kind == "photo":
        await execute("UPDATE events SET cover_path = COALESCE(cover_path, $1), updated_at = NOW() WHERE id = $2", db_path, event_id)
    else:
        await execute("UPDATE events SET updated_at = NOW() WHERE id = $1", event_id)

    return {
        "id": row["id"], "media_type": kind, "file_url": _media_url(db_path),
        "thumbnail_url": _media_url(db_path) if kind == "photo" else None,
        "caption": caption, "original_filename": row["original_filename"],
    }


@admin_router.delete("/media/{media_id}", summary="Delete a media item")
async def delete_media(
    media_id: uuid.UUID,
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    _op: UserProfile = Depends(require_operator),
):
    row = await fetchrow("SELECT file_path FROM event_media WHERE id = $1", media_id)
    if row:
        await execute("DELETE FROM event_media WHERE id = $1", media_id)
        try:
            p = _safe_disk_path(row["file_path"])
            if p.exists():
                p.unlink()
        except Exception:  # noqa: BLE001
            pass
    return {"success": True}


@admin_router.delete("/{event_id}", summary="Delete an event")
async def delete_event(
    event_id: uuid.UUID,
    request: Request,
    current_user: Annotated[UserProfile, Depends(get_current_user)] = None,
    _op: UserProfile = Depends(require_operator),
):
    await execute("UPDATE events SET deleted_at = NOW() WHERE id = $1", event_id)
    await log_audit_event(
        actor_id=current_user.id, action="EVENT_DELETED", target_table="events",
        target_id=event_id, ip_address=get_client_ip(request),
    )
    return {"success": True}
