"""
Trusted-proxy-aware client IP extraction.

``X-Forwarded-For`` / ``CF-Connecting-IP`` are set by whoever sends the request,
so they can only be believed when the *direct peer* is a reverse proxy we
control. We honor those headers only when ``request.client.host`` is in
``settings.TRUSTED_PROXIES``; otherwise we use the direct peer address. With the
default (empty) allowlist this always returns the real socket peer, so an
attacker cannot spoof their IP to evade the login lockout or forge audit logs.
"""

from __future__ import annotations

import ipaddress

from fastapi import Request

from app.core.config import settings


def _trusted_networks():
    nets = []
    for entry in settings.TRUSTED_PROXIES:
        try:
            nets.append(ipaddress.ip_network(str(entry), strict=False))
        except ValueError:
            continue
    return nets


def get_client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"

    nets = _trusted_networks()
    if nets and peer != "unknown":
        try:
            peer_ip = ipaddress.ip_address(peer)
        except ValueError:
            return peer
        if any(peer_ip in net for net in nets):
            # Direct peer is a trusted proxy — believe its forwarded headers.
            cf = request.headers.get("CF-Connecting-IP")
            if cf:
                return cf.strip()
            fwd = request.headers.get("X-Forwarded-For")
            if fwd:
                return fwd.split(",")[0].strip()

    return peer
