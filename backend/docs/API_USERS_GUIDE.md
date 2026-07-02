# Churia Knowledge Center — API Users Guide

**Government of Nepal · Ministry of Forests and Environment**

This guide explains how a partner website or application can pull the Churia
Knowledge Center's published documents **directly** through our data API — the
same records shown on the portal, delivered as clean JSON, with no scraping and
no AI/RAG tooling required on your side.

---

## 1. Getting an API key

API keys are issued by a Churia Knowledge Center **superadmin**; you do not
self-register. To obtain one:

1. Email the CKC administrator (**shramish4@gmail.com** / your assigned contact)
   with your organisation name and website, and the intended use.
2. The superadmin creates a key for you from **Admin Dashboard → API Extraction →
   API Keys → Issue key**.
3. You receive a key of the form `ckc_live_xxxxxxxxxxxx`. **It is shown only
   once** — store it securely (a secrets manager or server environment variable).
   If lost, it cannot be recovered; a new one must be issued and the old one
   revoked.

**How keys work internally (for transparency):** only a SHA‑256 hash of your key
is stored on our side — we cannot read your key back. Every request updates the
key's "last used" timestamp so usage can be audited. A superadmin can revoke a
key at any time, which immediately blocks further access.

> Issuing/sharing a key to *another* site works the same way: a superadmin
> creates a separate named key per partner, so access can be tracked and revoked
> per partner.

---

## 2. Authentication

Send your key in the **`X-API-Key`** HTTP header on every request:

```
X-API-Key: ckc_live_xxxxxxxxxxxx
```

Requests without a valid, active key return `401 Unauthorized`.

Base URL:

```
http://localhost:8000/api/v1      # local / development
https://<your-server-domain>/api/v1   # production
```

---

## 3. Endpoints

### List documents — `GET /data/documents`

| Query param    | Type   | Description                                            |
|----------------|--------|--------------------------------------------------------|
| `content_type` | string | `journal` \| `research_paper` \| `brochure` \| `notice` |
| `q`            | string | full-text match on title/abstract                      |
| `limit`        | int    | page size (1–200, default 50)                          |
| `offset`       | int    | pagination offset                                      |

**Response**

```json
{
  "total": 128,
  "limit": 50,
  "offset": 0,
  "documents": [
    {
      "id": "…",
      "title": "Churia watershed restoration…",
      "abstract": "…",
      "content_type": "research_paper",
      "tags": ["Government", "Chure"],
      "language": "en",
      "publication_year": 2024,
      "published_at": "2026-07-01T…Z",
      "file_url": "https://…/document.pdf",
      "thumbnail_url": "https://…/thumb.jpg",
      "metadata": { "page_count": 24 }
    }
  ]
}
```

`file_url` is a direct link to the document (often the original government-hosted
PDF — we reference, not re-host). Fetch it to download the file itself.

### Get one document — `GET /data/documents/{id}`

Returns a single document object (same shape as above).

---

## 4. Examples

**curl**

```bash
curl -H "X-API-Key: ckc_live_xxxx" \
     "http://localhost:8000/api/v1/data/documents?content_type=journal&limit=10"
```

**Python (requests)**

```python
import requests
BASE = "http://localhost:8000/api/v1"
HEAD = {"X-API-Key": "ckc_live_xxxx"}

docs = requests.get(f"{BASE}/data/documents", headers=HEAD,
                    params={"q": "chure", "limit": 20}).json()
for d in docs["documents"]:
    print(d["title"], d["file_url"])
```

**JavaScript (fetch)**

```js
const res = await fetch(
  "http://localhost:8000/api/v1/data/documents?limit=20",
  { headers: { "X-API-Key": "ckc_live_xxxx" } }
);
const { documents } = await res.json();
```

---

## 5. Command-line tool (`ckc`)

We ship a dependency-free CLI (`cli/ckc.py`, Python 3.8+) so you can browse and
bulk-download without writing any code.

```bash
export CKC_API_URL="http://localhost:8000/api/v1"
export CKC_API_KEY="ckc_live_xxxx"

python ckc.py list                                   # list documents
python ckc.py list --type research_paper --search chure
python ckc.py get <document-id>                      # full metadata as JSON
python ckc.py download <document-id> --out ./docs    # one file
python ckc.py download-all --type journal --out ./docs --max 100   # bulk
```

`download-all` paginates through everything matching your filters and saves each
file into the output folder.

> Many government-hosted PDFs have **expired TLS certificates**. If a download
> fails with `CERTIFICATE_VERIFY_FAILED`, add `--insecure` **before** the
> command to skip verification:
>
> ```bash
> python ckc.py --insecure download-all --type journal --out ./docs
> ```

---

## 6. Notes & terms

- The API serves **published** documents only.
- Please cache responses and avoid excessive polling; a global rate limit applies.
- Content is Government of Nepal material — attribute the Ministry of Forests and
  Environment / Churia Knowledge Center when you republish.
- Report issues or request scope changes to the CKC administrator.
