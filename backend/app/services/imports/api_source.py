"""
Generic external "API source" ingestion.

A superadmin registers a source as a **URL + optional headers**. We fetch it and
auto-extract every PDF link — whether the response is JSON or HTML — then run
each candidate through the same Chure relevance gate + classifier + reference-
only importer used for the BRCRN crawl.

PDFs are never stored: only the external URL is referenced. A PDF may be fetched
transiently (in memory) to decide relevance and/or render a first-page
thumbnail; those bytes are then discarded.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import structlog

from app.core.config import settings
from app.services.file_service import extract_pdf_text
from app.services.imports.deduplicator import content_exists
from app.services.imports.importer import import_content
from app.services.imports.local_model import classify_document
from app.services.imports.safe_fetch import safe_get

log = structlog.get_logger(__name__)

# Absolute PDF URL anywhere in text (JSON values, embedded scripts, raw HTML).
PDF_URL_RE = re.compile(r"https?://[^\s\"'<>\\)\]}]+\.pdf", re.IGNORECASE)


# ── PDF-link extraction ───────────────────────────────────────────────────────

def _looks_like_pdf(url: str) -> bool:
    return urlparse(url).path.lower().endswith(".pdf")


def _extract_from_json(data, base_url: str) -> list[tuple[str, str]]:
    """Recursively collect (pdf_url, '') from any string value in a JSON tree."""
    found: list[tuple[str, str]] = []

    def walk(node) -> None:
        if isinstance(node, str):
            candidate = node.strip()
            if _looks_like_pdf(candidate.split("?")[0]):
                found.append((urljoin(base_url, candidate), ""))
            else:
                for match in PDF_URL_RE.findall(node):
                    found.append((match, ""))
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return found


def _extract_from_html(html: str, base_url: str) -> list[tuple[str, str]]:
    """Collect (pdf_url, link_text) from anchors plus any raw-text PDF URLs."""
    from bs4 import BeautifulSoup  # noqa: PLC0415

    results: list[tuple[str, str]] = []
    soup = BeautifulSoup(html, "html.parser")
    for anchor in soup.find_all("a"):
        href = anchor.get("href")
        if href and _looks_like_pdf(href.strip().split("?")[0]):
            results.append((urljoin(base_url, href.strip()), anchor.get_text(strip=True)))

    for match in PDF_URL_RE.findall(html):
        results.append((match, ""))

    return results


def _dedupe(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for url, text in pairs:
        if url not in seen:
            seen.add(url)
            unique.append((url, text))
    return unique


# ── Transient PDF fetch (in memory only) ──────────────────────────────────────

def _fetch_bytes(url: str, headers: dict | None) -> bytes | None:
    try:
        resp = safe_get(url, headers=headers, timeout=settings.IMPORT_THUMBNAIL_FETCH_TIMEOUT)
        return resp.content
    except Exception as exc:  # noqa: BLE001
        log.warning("api_source_pdf_fetch_failed", url=url, error=str(exc))
        return None


# ── Main entry point ──────────────────────────────────────────────────────────

async def ingest_source(url: str, headers: dict | None = None) -> dict:
    """
    Fetch *url*, extract all PDF links, and ingest the Chure-related ones.
    Returns counters describing the run. Raises on the initial fetch failure.
    """
    headers = headers or {}
    stats = {"found": 0, "imported": 0, "filtered": 0, "skipped": 0, "failed": 0}

    # SSRF-safe: rejects internal/metadata targets and caps the body size.
    resp = safe_get(url, headers=headers, timeout=settings.SCRAPER_HTTP_TIMEOUT)

    content_type = resp.headers.get("Content-Type", "").lower()

    # Decide JSON vs HTML: explicit content-type, else opportunistic JSON parse.
    parsed_json = None
    if "json" in content_type:
        try:
            parsed_json = resp.json()
        except ValueError:
            parsed_json = None
    elif "html" not in content_type:
        try:
            parsed_json = json.loads(resp.text)
        except ValueError:
            parsed_json = None

    if parsed_json is not None:
        candidates = _extract_from_json(parsed_json, url)
    else:
        candidates = _extract_from_html(resp.text, url)

    candidates = _dedupe(candidates)
    stats["found"] = len(candidates)
    log.info("api_source_candidates", url=url, count=len(candidates))

    # Route every candidate through the crawler's pipeline so an API source and
    # the site crawl share ONE registry (canonicalized URL dedup), the same
    # model relevance gate, and the same reference-only importer — no duplicate
    # ingestion across the two paths.
    from app.services.imports.discovery import is_known, process_new_pdf  # noqa: PLC0415

    for pdf_url, link_text in candidates:
        try:
            if await is_known(pdf_url):
                stats["skipped"] += 1
                continue
            outcome = await process_new_pdf(
                pdf_url, link_text, "", url, kind="pdf", trusted=False,
            )
            if outcome == "chure":
                stats["imported"] += 1
            elif outcome == "duplicate":
                stats["skipped"] += 1
            else:  # "recorded" — registered but not Chure-relevant
                stats["filtered"] += 1
        except Exception as exc:  # noqa: BLE001
            log.warning("api_source_item_failed", url=pdf_url, error=str(exc))
            stats["failed"] += 1

    return stats
