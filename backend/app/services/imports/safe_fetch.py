"""
SSRF-hardened HTTP fetch for the import pipeline.

Every outbound fetch of an attacker-influenceable URL (crawled links, the
superadmin "Roam" sources, referenced PDFs) must go through here. It:

  - resolves the host and rejects any URL that maps to a private, loopback,
    link-local, reserved, or multicast address — blocking ``localhost``, the
    cloud metadata endpoint ``169.254.169.254``, ``10./172.16./192.168.`` /
    ``127.`` internals, and decimal/hex/integer IP literals that decode to them;
  - follows redirects manually, re-validating every hop (blocks redirect-based
    SSRF that bounces an allowed host to an internal one);
  - streams the body with a hard byte cap (blocks memory-exhaustion / PDF
    decompression bombs before the bytes ever reach fitz/pypdf).
"""

from __future__ import annotations

import ipaddress
import json
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import requests
import structlog

from app.core.config import settings

log = structlog.get_logger(__name__)


class UnsafeURLError(Exception):
    """Raised when a URL targets a non-public / disallowed address, or is oversize."""


def _host_is_public(host: str) -> bool:
    """True only if every DNS answer for *host* is a globally routable address."""
    if not host or host.lower() == "localhost":
        return False
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    addrs = {info[4][0] for info in infos}
    if not addrs:
        return False
    for addr in addrs:
        try:
            ip = ipaddress.ip_address(addr.split("%")[0])  # strip zone id
        except ValueError:
            return False
        if ip.is_multicast or ip.is_reserved or not ip.is_global:
            return False
    return True


def is_public_url(url: str) -> bool:
    """True only if *url* is http(s) and resolves entirely to public IPs."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    return _host_is_public(parsed.hostname or "")


@dataclass
class SafeResponse:
    """Minimal buffered response — content already read under the size cap."""

    content: bytes
    headers: dict
    url: str

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)


def safe_get(
    url: str,
    *,
    headers: dict | None = None,
    timeout: float | None = None,
    max_bytes: int | None = None,
    max_redirects: int = 4,
) -> SafeResponse:
    """
    SSRF-safe GET. Validates the target — and every redirect hop — against
    public IPs, then streams the body bounded to ``max_bytes``.

    Raises ``UnsafeURLError`` for a blocked/oversize URL and the usual
    ``requests`` exceptions for network/HTTP failures.
    """
    if timeout is None:
        timeout = float(settings.SCRAPER_HTTP_TIMEOUT)
    if max_bytes is None:
        max_bytes = settings.IMPORT_MAX_FETCH_MB * 1024 * 1024

    merged = {"User-Agent": "Mozilla/5.0", **(headers or {})}
    current = url

    for _ in range(max_redirects + 1):
        if not is_public_url(current):
            raise UnsafeURLError(f"blocked non-public URL: {current}")

        resp = requests.get(
            current,
            headers=merged,
            timeout=timeout,
            stream=True,
            allow_redirects=False,
            verify=settings.SCRAPER_VERIFY_SSL,
        )
        try:
            if resp.is_redirect or resp.is_permanent_redirect:
                location = resp.headers.get("Location")
                if not location:
                    raise UnsafeURLError("redirect without Location")
                current = urljoin(current, location)
                continue

            resp.raise_for_status()

            # Reject up-front when the server advertises an oversize body.
            clen = resp.headers.get("Content-Length")
            if clen and clen.isdigit() and int(clen) > max_bytes:
                raise UnsafeURLError(f"response too large: {clen} bytes")

            buf = bytearray()
            for chunk in resp.iter_content(chunk_size=65536):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise UnsafeURLError(f"response exceeded {max_bytes} bytes")
            return SafeResponse(content=bytes(buf), headers=dict(resp.headers), url=current)
        finally:
            resp.close()

    raise UnsafeURLError("too many redirects")
