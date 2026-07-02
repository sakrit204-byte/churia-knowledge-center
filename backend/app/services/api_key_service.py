"""
API key generation + verification for external data-API access.

Keys look like ``ckc_live_<random>``. Only the SHA-256 hash is stored; the full
key is shown to the admin exactly once at creation. The short prefix (e.g.
``ckc_live_ab12``) is kept for display so a key can be identified in the UI.
"""

from __future__ import annotations

import hashlib
import secrets


KEY_PREFIX = "ckc_live_"


def generate_api_key() -> tuple[str, str, str]:
    """Return ``(full_key, display_prefix, sha256_hash)``. Store only the hash."""
    full = f"{KEY_PREFIX}{secrets.token_urlsafe(32)}"
    display_prefix = full[: len(KEY_PREFIX) + 4]  # ckc_live_ + 4 chars
    return full, display_prefix, hash_key(full)


def hash_key(full_key: str) -> str:
    return hashlib.sha256(full_key.strip().encode("utf-8")).hexdigest()
