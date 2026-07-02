"""
Multi-site PDF discovery + incremental ingestion.

Crawls the configured government sources (MoFE, BRCRN, FRTC by default),
extracts every PDF link, and records each in the ``discovered_files`` registry.

Only NEW files are processed (existing ones are never reprocessed):
  - every new PDF is recorded with its URL + classification — the master list;
  - Chure-related ones are additionally imported into ``content_items`` with a
    first-page thumbnail (via the reference-only importer — PDFs are not stored).

This makes the periodic 30-second check cheap: it just diffs the current links
against the registry and acts on the delta.
"""

from __future__ import annotations

import ipaddress
import re
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import requests
import structlog
from bs4 import BeautifulSoup

from app.core.config import settings
from app.db.database import execute, fetchrow, fetchval
from app.services.file_service import extract_pdf_text
from app.services.imports.classifier import classify_document_type
from app.services.imports.local_model import classify_document
from app.services.imports.importer import import_content
from app.services.imports.page_fetcher import fetch_requests, get_html
from app.services.imports.safe_fetch import is_public_url, safe_get
from app.services.imports.sitemaps import discover_sitemap_urls
from app.services.imports.url_tools import canonicalize_url

log = structlog.get_logger(__name__)

PDF_RE = re.compile(r"https?://[^\s\"'<>\\)\]}]+\.pdf", re.IGNORECASE)


# ── Extraction helpers ────────────────────────────────────────────────────────

def _host(url: str) -> str:
    return urlparse(url).netloc.lower()


def _is_pdf(url: str) -> bool:
    return urlparse(url).path.lower().endswith(".pdf")


def _is_public_url(url: str) -> bool:
    """
    Reject URLs that no external client could reach (e.g. FRTC's internal
    'http://srv5:8888/...') AND any URL that resolves to a private/loopback/
    link-local address. Delegates to the SSRF-hardened resolver so decimal/hex
    IP literals and rebinding-style domains are caught, not just IP literals.
    """
    return is_public_url(url)


def _page_context(html: str) -> str:
    """Page title + headings — used to relevance-check PDFs by their context."""
    soup = BeautifulSoup(html, "html.parser")
    parts: list[str] = []
    if soup.title and soup.title.get_text(strip=True):
        parts.append(soup.title.get_text(strip=True))
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if text:
            parts.append(text)
    return " ".join(parts)[:1200]


# Image files may be genuine downloadable documents (maps, charts, posters,
# scanned pages). We only treat an image as a candidate when it is the TARGET
# of a link (<a href="...jpg">) — i.e. offered as a downloadable file — never
# an embedded <img> (which is decoration: logos, banners, inline photos). SVG
# is excluded (almost always icons/logos).
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff", ".bmp")


def _ext_kind(url: str) -> str | None:
    """Return 'pdf' or 'image' based on the URL's file extension, else None."""
    path = urlparse(url).path.lower()
    if path.endswith(".pdf"):
        return "pdf"
    if path.endswith(IMAGE_EXTS):
        return "image"
    return None


# Link text that is not a real title — fall back to the filename instead.
_GENERIC_LINK_TEXT = {
    "download", "download pdf", "download pdf file", "download file", "pdf",
    "click here", "view", "open", "read more", "file", "attachment",
    "डाउनलोड", "डाउनलोड गर्नुहोस्", "हेर्नुहोस्",
}


def _clean_title(link_text: str, filename: str) -> str:
    """Prefer meaningful link text; otherwise derive a readable title from the
    filename (strip extension, timestamps like -1669721167, (1), separators)."""
    from urllib.parse import unquote  # noqa: PLC0415

    lt = (link_text or "").strip()
    if lt and lt.lower() not in _GENERIC_LINK_TEXT and len(lt) > 3:
        return lt[:512]

    name = unquote(filename).rsplit(".", 1)[0]
    name = re.sub(r"[-_]\d{6,}", " ", name)   # trailing epoch-style timestamps
    name = re.sub(r"\(\d+\)", " ", name)       # (1), (2)
    name = re.sub(r"[-_]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return (name or "Untitled")[:512]


def _extract_files(html: str, base_url: str) -> list[tuple[str, str, str]]:
    """
    Return ``(url, link_text, kind)`` for downloadable files on the page.
    ``kind`` is 'pdf' or 'image'. Internal/unreachable URLs are skipped.

    PDFs are collected from anchors, iframes/embeds and raw script text.
    Images are collected ONLY from anchor targets (downloadable links) — never
    from embedded <img> tags — so decorative graphics are not picked up.
    """
    out: list[tuple[str, str, str]] = []
    soup = BeautifulSoup(html, "html.parser")

    def add(url: str, text: str, kind: str | None) -> None:
        if kind and _is_public_url(url):
            out.append((url, text, kind))

    for anchor in soup.find_all("a"):
        href = anchor.get("href")
        if not href:
            continue
        full = urljoin(base_url, href.strip())
        add(full, anchor.get_text(strip=True), _ext_kind(full))

    for tag in soup.find_all(["iframe", "embed"]):
        src = tag.get("src")
        if src:
            full = urljoin(base_url, src.strip())
            if _ext_kind(full) == "pdf":
                add(full, "", "pdf")

    # Raw regex catches script-embedded PDFs (e.g. dflip `var pdf = '...'`).
    for match in PDF_RE.findall(html):
        add(match, "", "pdf")

    return out


def _internal_links(html: str, base_url: str, host: str) -> set[str]:
    """Same-domain page links (not file downloads) for a bounded crawl."""
    links: set[str] = set()
    soup = BeautifulSoup(html, "html.parser")
    for anchor in soup.find_all("a"):
        href = anchor.get("href")
        if not href:
            continue
        full, _ = urldefrag(urljoin(base_url, href.strip()))
        if not full.startswith(("http://", "https://")):
            continue
        # Skip file downloads (PDFs/images) — only follow HTML pages.
        if _host(full) == host and _ext_kind(full) is None:
            links.add(full)
    return links


def _fetch(url: str, use_selenium: bool) -> str:
    return get_html(url) if use_selenium else fetch_requests(url)


def discover_pdfs(site: str, full: bool) -> list[tuple[str, str, str, str]]:
    """
    Return de-duplicated ``[(url, link_text, page_context, kind)]`` for a site.
    ``kind`` is 'pdf' or 'image'. ``page_context`` is the title/headings of the
    page the file was linked from, letting the model judge generic/Nepali names.

    ``full=True``  → bounded same-domain crawl (Selenium-rendered by default).
    ``full=False`` → just the entry page, fast (HTTP), for the 30s check.
    """
    use_selenium = (
        settings.DISCOVERY_FULL_USE_SELENIUM
        if full
        else settings.DISCOVERY_INCREMENTAL_USE_SELENIUM
    )
    host = _host(site)
    found: dict[str, tuple[str, str, str]] = {}  # url -> (link_text, context, kind)

    def collect(html: str, url: str) -> None:
        context = _page_context(html)
        for file_url, text, kind in _extract_files(html, url):
            existing = found.get(file_url)
            if existing is None or (text and not existing[0]):
                found[file_url] = (text or (existing[0] if existing else ""), context, kind)

    if not full:
        html = _fetch(site, use_selenium)
        if html:
            collect(html, site)
        return [(u, lt, ctx, k) for u, (lt, ctx, k) in found.items()]

    # Sitemap-driven discovery first: harvest PDFs directly and seed the crawl
    # with the site's own published page list (far more complete than following
    # links). Failures are non-fatal — we still crawl from the entry page.
    max_pages = settings.DISCOVERY_MAX_PAGES_PER_SITE
    to_visit = [site]
    try:
        sm_pdfs, sm_pages = discover_sitemap_urls(site)
        for pu in sm_pdfs:
            if _ext_kind(pu) == "pdf" and _is_public_url(pu):
                found.setdefault(pu, ("", f"{host} sitemap", "pdf"))
        # Prioritise same-host HTML pages as crawl seeds (bounded by max_pages).
        to_visit.extend(p for p in sm_pages if _host(p) == host and _ext_kind(p) is None)
    except Exception as exc:  # noqa: BLE001
        log.info("sitemap_discovery_failed", site=site, error=str(exc))

    visited: set[str] = set()

    while to_visit and len(visited) < max_pages:
        url = to_visit.pop(0)
        if url in visited:
            continue
        visited.add(url)

        html = _fetch(url, use_selenium)
        if not html:
            continue

        collect(html, url)

        for link in _internal_links(html, url, host):
            if link not in visited and len(to_visit) + len(visited) < max_pages * 3:
                to_visit.append(link)

    return [(u, lt, ctx, k) for u, (lt, ctx, k) in found.items()]


def discover_brcrn() -> list[tuple[str, str, str, str]]:
    """
    Dedicated BRCRN discovery: uses the category→content→dflip parser, which
    surfaces the flipbook PDFs on deep content pages (missed by a generic crawl)
    and yields rich title/abstract context for accurate relevance/classification.
    """
    from app.services.imports.parser import parse_publications  # noqa: PLC0415

    out: list[tuple[str, str, str, str]] = []
    seen: set[str] = set()
    for item in parse_publications():
        pdf_url = item.get("pdf_url")
        if not pdf_url or pdf_url in seen or not _is_public_url(pdf_url):
            continue
        seen.add(pdf_url)
        title = item.get("title") or ""
        context = f"{title} {item.get('abstract', '') or ''} {item.get('category', '') or ''}"
        out.append((pdf_url, title, context[:1200], "pdf"))
    return out


# ── Registry + processing ─────────────────────────────────────────────────────

def _transient_fetch(url: str) -> bytes | None:
    try:
        resp = safe_get(url, timeout=settings.IMPORT_THUMBNAIL_FETCH_TIMEOUT)
        return resp.content
    except Exception as exc:  # noqa: BLE001
        log.warning("discovery_pdf_fetch_failed", url=url, error=str(exc))
        return None


async def is_known(url: str) -> bool:
    return (await fetchrow("SELECT 1 FROM discovered_files WHERE url = $1", canonicalize_url(url))) is not None


async def process_new_pdf(
    pdf_url: str,
    link_text: str,
    page_context: str,
    source_site: str,
    kind: str = "pdf",
    trusted: bool = False,
) -> str:
    """
    Classify and record a NEW downloadable file (PDF or image). Chure-related
    ones are imported; all are recorded in the registry. Returns 'chure',
    'recorded', or 'duplicate'.

    ``trusted`` marks a Chure-specific source (e.g. BRCRN): every document is
    accepted as Chure with NO model compute — only a cheap heuristic type guess.

    Otherwise relevance uses the link text + filename + page context via the
    model. For images the model also judges document vs decoration.
    """
    is_image = kind == "image"
    # Canonicalize so trivially-different URLs (tracking params, fragments, host
    # case) collapse to one registry row and one content_item.
    pdf_url = canonicalize_url(pdf_url)
    # Atomically CLAIM this URL first. The UNIQUE(url) constraint + DO NOTHING
    # means only one run wins; concurrent/overlapping crawls that lose the race
    # get None and skip — preventing duplicate content_items.
    claimed = await fetchval(
        """
        INSERT INTO discovered_files (url, source_site)
        VALUES ($1, $2)
        ON CONFLICT (url) DO NOTHING
        RETURNING id
        """,
        pdf_url,
        source_site,
    )
    if claimed is None:
        return "duplicate"

    filename = Path(urlparse(pdf_url).path).name
    base_text = f"{link_text} {filename} {page_context}".strip()
    pdf_bytes: bytes | None = None

    if trusted:
        # Chure-specific source (BRCRN): every file is a Chure doc. Skip the
        # model entirely; only a free heuristic guesses the document type.
        relevant = True
        content_type = classify_document_type(base_text)
        terms = ["brcrn"]
    else:
        # Local model (with heuristic fallback) decides relevance + type. For
        # images it also gates decoration (logos/photos) vs real documents.
        relevant, content_type, terms = classify_document(base_text, is_image=is_image)

        # Only PDFs can be text-extracted for a second opinion; images rely on
        # the link text + page context + the model's judgment.
        if not relevant and not is_image:
            pdf_bytes = _transient_fetch(pdf_url)
            if pdf_bytes:
                first_text = await extract_pdf_text(pdf_bytes)
                if first_text:
                    doc_text = f"{base_text} {first_text}".strip()
                    relevant, content_type, terms = classify_document(doc_text)

    title = _clean_title(link_text, filename)

    content_id = None
    if relevant:
        item = {
            "title": title,
            "abstract": "",
            "content_type": content_type,
            "file_path": pdf_url,
            "tags": ["Government", "Chure", _host(source_site)],
            "scrape_metadata": {"source": source_site},
        }
        content_id = await import_content(item, prefetched_bytes=pdf_bytes)

    # Fill in the row we claimed above with the classification result.
    await execute(
        """
        UPDATE discovered_files
        SET title = $1, is_chure = $2, content_type = $3,
            matched_terms = $4, content_id = $5, last_seen_at = NOW()
        WHERE url = $6
        """,
        title,
        relevant,
        content_type,
        terms,
        content_id,
        pdf_url,
    )

    return "chure" if relevant else "recorded"
