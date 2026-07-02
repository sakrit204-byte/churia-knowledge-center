"""
Sitemap-driven discovery.

Government CMSs publish a ``sitemap.xml`` (often linked from ``robots.txt``, and
frequently a nested *sitemap index*). Reading it surfaces the site's full set of
published URLs — including deep publication pages and direct PDF links that a
shallow link-following crawl never reaches. This is the single biggest coverage
win for these sources.

Returns two sets: direct PDF URLs (ingest candidates) and HTML page URLs (crawl
seeds). All fetches go through the SSRF-hardened ``safe_get`` and the whole walk
is bounded so a pathological sitemap can't run away.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

import structlog

from app.services.imports.safe_fetch import safe_get

log = structlog.get_logger(__name__)

MAX_SITEMAPS = 60          # hard cap on sitemap documents fetched per site
_SITEMAP_MAX_BYTES = 15 * 1024 * 1024


def _localname(tag: str) -> str:
    """Strip the XML namespace: '{ns}loc' -> 'loc'."""
    return tag.rsplit("}", 1)[-1].lower()


def _robots_sitemaps(base: str) -> list[str]:
    """Sitemap URLs advertised in robots.txt (if any)."""
    out: list[str] = []
    try:
        r = safe_get(urljoin(base, "/robots.txt"), max_bytes=512 * 1024)
        for line in r.text.splitlines():
            if line.lower().startswith("sitemap:"):
                out.append(line.split(":", 1)[1].strip())
    except Exception as exc:  # noqa: BLE001
        log.info("robots_fetch_skipped", base=base, error=str(exc))
    return out


def discover_sitemap_urls(site: str) -> tuple[set[str], set[str]]:
    """
    Walk the site's sitemap(s) and return ``(pdf_urls, page_urls)``.
    Follows nested sitemap indexes; bounded by ``MAX_SITEMAPS``.
    """
    parsed = urlparse(site)
    base = f"{parsed.scheme}://{parsed.netloc}"

    seeds = _robots_sitemaps(base) or [
        urljoin(base, "/sitemap.xml"),
        urljoin(base, "/sitemap_index.xml"),
        urljoin(base, "/sitemap-index.xml"),
    ]

    pdfs: set[str] = set()
    pages: set[str] = set()
    seen: set[str] = set()
    queue: list[str] = list(dict.fromkeys(seeds))
    fetched = 0

    while queue and fetched < MAX_SITEMAPS:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        fetched += 1
        try:
            r = safe_get(sm, max_bytes=_SITEMAP_MAX_BYTES)
            root = ET.fromstring(r.content)
        except Exception as exc:  # noqa: BLE001
            log.info("sitemap_skip", url=sm, error=str(exc))
            continue

        is_index = _localname(root.tag) == "sitemapindex"
        for node in root.iter():
            if _localname(node.tag) != "loc" or not (node.text and node.text.strip()):
                continue
            loc = node.text.strip()
            if is_index:
                if loc not in seen:
                    queue.append(loc)
            elif urlparse(loc).path.lower().endswith(".pdf"):
                pdfs.add(loc)
            else:
                pages.add(loc)

    log.info("sitemap_discovery", site=site, sitemaps=fetched, pdfs=len(pdfs), pages=len(pages))
    return pdfs, pages
