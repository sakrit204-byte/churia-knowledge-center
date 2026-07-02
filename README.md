# Churia Knowledge Center (CKC)

An interactive, secure knowledge-sharing platform for the **Government of Nepal,
Ministry of Forests and Environment (MoFE)** and the **Building a Resilient
Churia Region in Nepal (BRCRN)** project.

CKC is a digital repository for Chure (Churia / Siwalik) research papers,
journals, brochures and notices. It **auto-discovers** government documents from
official sources, classifies their relevance with a **locally-run language
model** (no external AI APIs), publishes researcher submissions through a
**three-reviewer consensus workflow**, hosts an **events gallery**, exposes a
**public data API** (with issuable keys + a CLI) for partner websites, and
renders an **interactive 3D map** of the Chure landscape.

> **Reference-don't-store:** discovered PDFs are referenced by their original
> government URL — only small JPEG thumbnails are stored — so the database scales
> to very large document volumes on modest disk.

---

## Table of Contents

1. [Key Features](#key-features)
2. [Tech Stack](#tech-stack)
3. [Architecture](#architecture)
4. [Project Structure](#project-structure)
5. [Roles & Accounts](#roles--accounts)
6. [Running Locally (native)](#running-locally-native)
7. [Core Subsystems](#core-subsystems)
8. [External Data API, Keys & CLI](#external-data-api-keys--cli)
9. [Security](#security)
10. [Configuration (.env)](#configuration-env)
11. [Deployment Notes](#deployment-notes)

---

## Key Features

- **3D GIS hero** — an interactive relief map (deck.gl) of Nepal's physiographic
  belts and all **26 Chure river systems**, with the Main Frontal Thrust fault
  line (toggleable) and a **live elevation readout** on hover.
- **Document discovery / scraping** — crawls government sources (MoFE, BRCRN,
  FRTC) plus their **sitemaps**, classifies Chure relevance + document type with
  a **local Ollama model** (heuristic fallback), and imports new documents.
  Triggered from an admin **"Start scraping"** control with a run-history table;
  the model loads only for the run and unloads when it finishes.
- **Researcher publication workflow** — submissions go through a **three-reviewer
  consensus** (accept / reject / request-revision); any rejection rejects, a full
  panel approval publishes. Superadmins can **bypass** with a daily limit and a
  recorded reason (reviewers are notified).
- **Manual upload** — operators/superadmins upload **PDF, image, or DOCX**
  (DOCX is **auto-converted to PDF**); always tagged **Government** with a chosen
  type (brochure / journal / research paper / notice).
- **Events gallery** — public photo/video **collections** browsed in a modal
  (media left, details right, thumbnail bubbles + prev/next), with single-item
  and whole-collection (ZIP) downloads.
- **Public Data API** — partner websites pull published documents directly with
  an **API key** (`X-API-Key`), no scraping/RAG needed. Ships an **onboarding
  guide**, a **users guide**, and a dependency-free **CLI** (`ckc`).
- **Forest Ecosystem Gateway** — dashboards for forest inventories, DFO/FUG
  operational plans, and NFIS sync logging.
- **Security-hardened** — SSRF-guarded importer, size/decompression caps,
  httpOnly refresh-cookie auth, atomic review/bypass transactions, spoof-proof
  login lockout.

---

## Tech Stack

| Layer      | Technology |
|------------|------------|
| Frontend   | Next.js 14 (App Router), React 18, TypeScript, deck.gl, axios |
| Backend    | FastAPI (Python 3.11), asyncpg (raw SQL, no ORM), Pydantic v2 |
| Database   | PostgreSQL 15/16 |
| Local model| Ollama (OpenAI-compatible), default `llama3.1:8b` — **no external AI APIs** |
| Scraping   | requests + BeautifulSoup, optional Selenium (headless Chrome), sitemaps |
| PDFs       | PyMuPDF (thumbnails, page counts), pypdf, optional Tesseract OCR |
| Auth       | JWT (python-jose), bcrypt; httpOnly refresh cookie + in-memory access token |
| Background | Optional Celery + Redis (the app runs fine without them) |

---

## Architecture

```mermaid
graph TD
    Client[Next.js Frontend] -->|REST + JWT / httpOnly cookie| API[FastAPI Backend]
    Partner[Partner website / CLI] -->|X-API-Key| API
    API -->|asyncpg| DB[(PostgreSQL)]
    API -->|thumbnails + uploads| Store[(storage/)]
    API -->|start run| Runner[Scrape runner subprocess]
    Runner -->|crawl + sitemaps| Gov[MoFE / BRCRN / FRTC]
    Runner -->|classify Chure relevance| Ollama[Local Ollama model]
    Runner -->|first-page render| PyMuPDF[PyMuPDF]
```

- **Reference-only:** `content_items.file_path` holds the external PDF URL; only
  the JPEG thumbnail is stored under `storage/thumbnails/`.
- **Model on demand:** the Ollama model is loaded only during a scrape/classify
  run and unloaded afterward, so it does not sit in RAM.
- **Redis-optional:** rate limiting and the login lockout fall back to in-memory
  when Redis isn't configured; background scraping runs as a detached subprocess.

---

## Project Structure

```
churia-knowledge-center/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/     # auth, content, review, events, apikeys,
│   │   │                         # scraping, gateway, imports, files, admin
│   │   ├── core/                 # config, security, request_ip, logging
│   │   ├── db/                   # database.py (asyncpg), schema.sql
│   │   ├── middleware/           # security headers, login lockout
│   │   ├── services/
│   │   │   ├── imports/          # discovery, sitemaps, classifier, local_model,
│   │   │   │                     # importer, safe_fetch, url_tools, scrape_runner
│   │   │   ├── converters.py     # DOCX -> PDF
│   │   │   └── api_key_service.py
│   │   └── schemas/              # Pydantic models
│   ├── cli/ckc.py                # external data-API CLI
│   ├── docs/                     # API_USERS_GUIDE.md, API_ACCESS_ONBOARDING.md
│   └── requirements.txt
└── frontend/
    ├── app/(main)/               # home, knowledge, events, research, gateway, dashboard
    ├── src/components/           # home (GisHero), dashboard, layout
    ├── src/context/AuthContext   # httpOnly-cookie auth
    └── public/gis/*.geojson      # Chure GIS layers
```

---

## Roles & Accounts

| Role         | Capabilities |
|--------------|--------------|
| **viewer**   | Registered reader — browse published content only |
| **publisher** (researcher) | Submit documents for review (requires an institutional email + ID) |
| **reviewer** | Vote on assigned submissions |
| **operator** | Oversee content, manage events, manual upload |
| **superadmin** | All of the above + API keys, scraping, users/reviewers, bypass |

Admin/reviewer accounts are created via the seed scripts (they generate strong
random passwords and print them **once** — nothing is hardcoded). Viewers and
researchers self-register.

---

## Running Locally (native)

No Docker required. You need **PostgreSQL**, **Python 3.11**, **Node 18+**, and
**Ollama**.

### 1. PostgreSQL

Create a database `brcrn_knowledge_center`. The schema auto-applies on backend
startup. (Portable binaries work too: `initdb` a data dir, `pg_ctl start`,
`createdb brcrn_knowledge_center`.)

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# configure .env (see below), then:
.venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# seed one account per role (prints passwords once):
.venv/Scripts/python -m app._seed_accounts
```

### 3. Ollama (local model)

```bash
ollama pull llama3.1:8b      # ~5 GB; used only during classification
```

Set `LOCAL_MODEL_BASE_URL=http://localhost:11434/v1` and `LOCAL_MODEL=llama3.1:8b`
in `.env`. On low-RAM machines use a smaller model (`qwen2.5:3b`) or set
`LOCAL_MODEL_ENABLED=false` for keyword-only classification.

### 4. Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000 (or PORT=3002 npm run dev)
```

Set `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` in `frontend/.env.local`,
and ensure the backend `ALLOWED_ORIGINS` includes the frontend origin.

---

## Core Subsystems

- **Discovery pipeline** (`services/imports/`): sitemap + crawl link extraction
  -> `safe_fetch` (SSRF-guarded, size-capped) -> local-model relevance/type gate
  -> reference-only import + thumbnail. URL canonicalization + an atomic
  `discovered_files` registry prevent duplicates across the crawler and API
  sources.
- **Review workflow** (`endpoints/review.py`): per-content advisory-locked
  transaction; requires a full minimum panel (`REVIEW_MIN_PANEL`, default 3),
  excludes the submitter (no self-review), and is idempotent under concurrency.
- **Manual upload** (`endpoints/content.py` -> `/admin/content/manual`):
  PDF/image/DOCX with automatic DOCX->PDF (LibreOffice -> Word -> PyMuPDF fallback).
- **Events** (`endpoints/events.py`): public list/detail + single & ZIP
  downloads; admin create/upload/delete.

---

## External Data API, Keys & CLI

Partner websites read published documents directly (no scraping/RAG):

```
GET /api/v1/data/documents         # list (X-API-Key header): content_type, q, limit, offset
GET /api/v1/data/documents/{id}    # one document
GET /api/v1/data/guide             # API users guide (public)
GET /api/v1/data/onboarding        # access prerequisites (public)
```

Superadmins issue/revoke keys in **Dashboard -> API Extraction -> Data API & Keys**
(the full key is shown once). The CLI is dependency-free (stdlib only):

```bash
export CKC_API_URL="http://localhost:8000/api/v1"
export CKC_API_KEY="ckc_live_xxxx"
python backend/cli/ckc.py list --type research_paper --search chure
python backend/cli/ckc.py --insecure download-all --out ./docs   # gov certs often expired
```

See `backend/docs/API_USERS_GUIDE.md` and `backend/docs/API_ACCESS_ONBOARDING.md`.

---

## Security

- **SSRF-hardened importer** — every fetched URL is resolved and rejected if it
  maps to a private/loopback/link-local/metadata address; redirects re-validated;
  responses streamed with a hard byte cap.
- **Auth** — access token in memory only; refresh token in an **httpOnly, Secure,
  SameSite cookie** (XSS can't read it); DB-backed role checks (stale tokens
  can't retain privileges); `HS256` pinned; `SECRET_KEY` required + validated.
- **Login lockout** — Redis-backed (in-memory fallback), keyed on a
  trusted-proxy-aware client IP so forwarded headers can't be spoofed.
- **Consensus & bypass** — advisory-locked, atomic; bypass has an enforced daily
  limit counted on immutable timestamps.
- **No hardcoded secrets** — seed scripts generate random passwords; `.env` is
  git-ignored.

---

## Configuration (.env)

Key settings (see `backend/env.example`):

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres@localhost:5432/brcrn_knowledge_center` |
| `SECRET_KEY` | JWT signing key (>=32 chars, required) |
| `REDIS_URL` | `memory://` to run without Redis, or a `redis://` URL |
| `LOCAL_MODEL_ENABLED` / `LOCAL_MODEL` / `LOCAL_MODEL_BASE_URL` | local classifier |
| `ALLOWED_ORIGINS` | CORS allowlist (must include the frontend origin) |
| `COOKIE_SECURE` | `true` (fine on localhost); `false` only for plain-http non-localhost dev |
| `TRUSTED_PROXIES` | reverse-proxy IPs/CIDRs whose forwarded headers are trusted (empty = none) |
| `IMPORT_SOURCE_SITES` | comma-separated crawl sources (MoFE, BRCRN, FRTC) |
| `REVIEW_MIN_PANEL` | minimum reviewer panel before publish (default 3) |

---

## Deployment Notes

- On a server, install **LibreOffice** (high-fidelity DOCX->PDF) and **Tesseract**
  (OCR for scanned PDFs); re-enable **Selenium** (`SELENIUM_ENABLED=true`) for
  sources that block plain HTTP (e.g. mofe.gov.np).
- The local model runs comfortably on a machine with **>=16 GB RAM**; on a 32 GB
  server `llama3.1:8b` classifies fast.
- Run PostgreSQL, the Ollama service, and (optionally) Redis as system services;
  serve the API behind a reverse proxy and set `TRUSTED_PROXIES` accordingly.
