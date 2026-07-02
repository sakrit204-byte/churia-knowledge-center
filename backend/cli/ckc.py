#!/usr/bin/env python3
"""
ckc — Churia Knowledge Center CLI

Retrieve published documents from the Churia Knowledge Center data API. Uses only
the Python standard library, so it runs anywhere with Python 3.8+ (no install).

Setup (get an API key from the CKC administrator):
    export CKC_API_URL="http://localhost:8000/api/v1"   # or your server URL
    export CKC_API_KEY="ckc_live_xxxxxxxx"

Examples:
    ckc.py list
    ckc.py list --type research_paper --search chure --limit 20
    ckc.py get <document-id>
    ckc.py download <document-id> --out ./docs
    ckc.py download-all --type journal --out ./docs --max 50
"""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

_SSL_CTX = None  # set to an unverified context when --insecure is passed


def _cfg(args) -> tuple[str, str]:
    base = args.api_url or os.environ.get("CKC_API_URL")
    key = args.api_key or os.environ.get("CKC_API_KEY")
    if not base:
        sys.exit("error: set --api-url or the CKC_API_URL environment variable")
    if not key:
        sys.exit("error: set --api-key or the CKC_API_KEY environment variable")
    return base.rstrip("/"), key


def _get(base: str, key: str, path: str, params: dict | None = None) -> dict:
    url = base + path
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        if clean:
            url += "?" + urllib.parse.urlencode(clean)
    req = urllib.request.Request(url, headers={"X-API-Key": key, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60, context=_SSL_CTX) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.exit(f"error: HTTP {e.code} — {e.read().decode('utf-8', 'replace')[:200]}")
    except Exception as e:  # noqa: BLE001
        sys.exit(f"error: request failed — {e}")


def _download(url: str, out_dir: str, fallback: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.basename(urllib.parse.urlparse(url).path) or fallback
    dest = os.path.join(out_dir, name)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ckc-cli"})
        with urllib.request.urlopen(req, timeout=120, context=_SSL_CTX) as resp, open(dest, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
        return dest
    except Exception as e:  # noqa: BLE001
        return f"FAILED ({e})"


def cmd_list(base, key, a):
    d = _get(base, key, "/data/documents", {"content_type": a.type, "q": a.search, "limit": a.limit})
    print(f"{d['total']} document(s) total (showing {len(d['documents'])}):\n")
    for doc in d["documents"]:
        print(f"  {doc['id']}  [{doc['content_type']:<14}] {doc['title'][:72]}")


def cmd_get(base, key, a):
    print(json.dumps(_get(base, key, f"/data/documents/{a.id}"), indent=2, ensure_ascii=False))


def cmd_download(base, key, a):
    doc = _get(base, key, f"/data/documents/{a.id}")
    if not doc.get("file_url"):
        sys.exit("error: this document has no downloadable file")
    print("Saved:", _download(doc["file_url"], a.out, f"{a.id}.pdf"))


def cmd_download_all(base, key, a):
    offset, n = 0, 0
    while True:
        d = _get(base, key, "/data/documents",
                 {"content_type": a.type, "q": a.search, "limit": 100, "offset": offset})
        docs = d["documents"]
        if not docs:
            break
        for doc in docs:
            if a.max and n >= a.max:
                break
            if doc.get("file_url"):
                dest = _download(doc["file_url"], a.out, f"{doc['id']}.pdf")
                n += 1
                print(f"  [{n}] {doc['title'][:52]:<52} -> {dest}")
        offset += len(docs)
        if (a.max and n >= a.max) or offset >= d["total"]:
            break
    print(f"\nDone — {n} file(s) into {a.out}/")


def main():
    p = argparse.ArgumentParser(prog="ckc", description="Churia Knowledge Center CLI")
    p.add_argument("--api-url", help="API base, e.g. http://localhost:8000/api/v1 (or CKC_API_URL)")
    p.add_argument("--api-key", help="Your API key (or CKC_API_KEY)")
    p.add_argument("--insecure", action="store_true", help="skip TLS verification (for sources with expired certificates)")
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list", help="List documents")
    pl.add_argument("--type"); pl.add_argument("--search"); pl.add_argument("--limit", type=int, default=50)
    pg = sub.add_parser("get", help="Show one document's metadata"); pg.add_argument("id")
    pd = sub.add_parser("download", help="Download one document"); pd.add_argument("id"); pd.add_argument("--out", default="downloads")
    pa = sub.add_parser("download-all", help="Download many documents")
    pa.add_argument("--type"); pa.add_argument("--search"); pa.add_argument("--out", default="downloads"); pa.add_argument("--max", type=int)

    # Make output safe on consoles that aren't UTF-8 (e.g. Windows cp1252).
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    a = p.parse_args()
    if a.insecure:
        global _SSL_CTX
        _SSL_CTX = ssl.create_default_context()
        _SSL_CTX.check_hostname = False
        _SSL_CTX.verify_mode = ssl.CERT_NONE
    base, key = _cfg(a)
    {"list": cmd_list, "get": cmd_get, "download": cmd_download, "download-all": cmd_download_all}[a.cmd](base, key, a)


if __name__ == "__main__":
    main()
