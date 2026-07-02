"""
URL canonicalization for de-duplication.

Collapses trivially-different URLs that point at the same document to a single
stable key, so the same PDF discovered via different links / tracking params /
host casing is only ingested once. The result stays fetchable (we do NOT rewrite
the scheme or path), so it is safe to both dedup on AND store as the reference.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

# Query params that never identify the document — pure tracking noise.
_TRACKING_KEYS = {
    "fbclid", "gclid", "gclsrc", "dclid", "msclkid", "mc_cid", "mc_eid",
    "igshid", "ref", "referer", "referrer", "_ga", "_gl", "yclid",
}
_TRACKING_PREFIXES = ("utm_",)


def canonicalize_url(url: str) -> str:
    """
    Normalize a URL for dedup while keeping it fetchable:
      - lowercase host, strip the default port;
      - drop the fragment;
      - remove tracking query params (utm_*, fbclid, gclid, …), keep the rest
        sorted for stability;
      - collapse duplicated slashes in the path.
    Scheme and the meaningful path/query are preserved, so the canonical form
    still resolves at the origin.
    """
    raw = (url or "").strip()
    try:
        p = urlparse(raw)
    except Exception:  # noqa: BLE001
        return raw
    if not p.scheme or not p.netloc:
        return raw

    scheme = p.scheme.lower()
    host = (p.hostname or "").lower()
    port = p.port
    netloc = host
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"

    path = re.sub(r"/{2,}", "/", p.path) or "/"

    kept = [
        (k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not (k.lower() in _TRACKING_KEYS or k.lower().startswith(_TRACKING_PREFIXES))
    ]
    query = urlencode(sorted(kept))

    return urlunparse((scheme, netloc, path, "", query, ""))
