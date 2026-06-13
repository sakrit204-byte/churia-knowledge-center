# BRCRN Interactive Knowledge Center — Backend API

**Government of Nepal · Ministry of Forests and Environment**  
Building a Resilient Churia Region in Nepal (BRCRN)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Technology Stack](#2-technology-stack)
3. [Project Structure](#3-project-structure)
4. [Prerequisites](#4-prerequisites)
5. [Quick Start (Development)](#5-quick-start-development)
6. [Environment Variables](#6-environment-variables)
7. [Running the API](#7-running-the-api)
8. [Running Tests](#8-running-tests)
9. [API Reference](#9-api-reference)
10. [Security Architecture](#10-security-architecture)
11. [Role & Permission Model](#11-role--permission-model)
12. [Review Workflow](#12-review-workflow)
13. [Bypass Toggle](#13-bypass-toggle)
14. [AI Features](#14-ai-features)
15. [Deployment (Production)](#15-deployment-production)
16. [Seeding Initial Users](#16-seeding-initial-users)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. Project Overview

This is the FastAPI backend for the **BRCRN Interactive Knowledge Center** — a secure, government-grade web platform for publishing, reviewing, and discovering research papers, journals, and brochures related to Nepal's Churia region.

### Key Features

| Feature | Description |
|---|---|
| **3-Reviewer Consensus** | All 3 reviewers must approve before content publishes (enforced by DB trigger) |
| **Emergency Bypass** | Operators can bypass review with 3-step confirmation, rate-limited to 3/day |
| **Row-Level Security** | PostgreSQL RLS enforced at the DB level — independent of application code |
| **Immutable Audit Log** | Every action logged; audit_logs has no UPDATE/DELETE policy, ever |
| **File Security** | Magic bytes MIME detection + ClamAV antivirus scan on every upload |
| **AI Integration** | Summarisation, semantic search (pgvector), auto-tagging via OpenAI |
| **OWASP Hardened** | All Top 10 risks mitigated (see Security section) |

---

## 2. Technology Stack

| Layer | Technology | Version |
|---|---|---|
| Framework | FastAPI | 0.111.1 |
| Language | Python | 3.11+ |
| Database | PostgreSQL 15 (Supabase) | — |
| Auth | Supabase Auth (GoTrue) | — |
| Storage | Supabase Storage (S3) | — |
| Cache / Queue | Redis | 7 |
| Task Queue | Celery | 5.4 |
| AI | OpenAI API (gpt-4o-mini) | — |
| Email | Resend.com | — |
| Antivirus | ClamAV | stable |
| Containerisation | Docker + Docker Compose | — |

---

## 3. Project Structure

```
brcrn_backend/
├── app/
│   ├── main.py                    # FastAPI app factory & lifespan
│   ├── api/
│   │   ├── deps.py                # Shared dependencies (auth, role guards)
│   │   └── v1/
│   │       ├── router.py          # Mounts all endpoint routers
│   │       └── endpoints/
│   │           ├── auth.py        # Login, register, refresh, me
│   │           ├── content.py     # Public browse + admin content management
│   │           ├── review.py      # Review queue + decision submission
│   │           ├── files.py       # Secure file upload pipeline
│   │           └── admin.py       # Audit logs, analytics, notifications, users
│   ├── core/
│   │   ├── config.py              # Pydantic settings (loads from .env)
│   │   ├── security.py            # JWT, bcrypt, bypass confirmation
│   │   └── logging.py             # Structured JSON logging (structlog)
│   ├── db/
│   │   └── database.py            # Supabase clients + asyncpg pool + RLS context
│   ├── middleware/
│   │   └── security.py            # Security headers, request logging, brute-force protection
│   ├── schemas/
│   │   └── schemas.py             # All Pydantic request/response models
│   ├── services/
│   │   ├── audit_service.py       # Centralised audit log writer
│   │   ├── email_service.py       # Transactional email via Resend
│   │   ├── file_service.py        # Magic bytes, ClamAV, thumbnails, PDF text extract
│   │   └── ai_service.py          # Summarisation, embeddings, auto-tagging
│   └── worker/
│       └── celery_app.py          # Background task queue
├── tests/
│   ├── conftest.py                # Fixtures, mock factories, test helpers
│   ├── unit/
│   │   └── test_security_and_schemas.py
│   └── integration/
│       └── test_api_endpoints.py
├── scripts/
│   ├── bootstrap.py               # One-time dev setup script
│   └── seed_users.py              # Create initial admin/reviewer accounts
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── pyproject.toml                 # pytest configuration
├── .env.example                   # Environment variable template
└── .gitignore
```

---

## 4. Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.11+ | Use pyenv for version management |
| Redis | 7+ | Via Docker or local install |
| ClamAV | stable | Via Docker (recommended) |
| Docker | 24+ | Optional but recommended |
| Supabase project | — | Free tier works for development |

---

## 5. Quick Start (Development)

### Step 1 — Clone and bootstrap

```bash
git clone https://github.com/brcrn/knowledge-center-backend.git
cd brcrn_backend

# Run the bootstrap script (creates .env, installs deps, checks services)
python scripts/bootstrap.py
```

### Step 2 — Configure environment

```bash
# Edit .env with your Supabase credentials
nano .env
```

Required values to fill in:
```
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_ROLE_KEY=eyJ...
SUPABASE_JWT_SECRET=your-jwt-secret
DATABASE_URL=postgresql+asyncpg://postgres:password@db.your-project-ref.supabase.co:5432/postgres
```

### Step 3 — Run the database migration

Copy the contents of `database/schema.sql` (the full SQL file you have) into your **Supabase SQL Editor** and run it. This creates all tables, RLS policies, triggers, and indexes.

### Step 4 — Start services

```bash
# Option A: Docker Compose (recommended)
docker compose up -d

# Option B: Manual
redis-server &                                    # Redis
docker run -d -p 3310:3310 clamav/clamav:stable  # ClamAV
uvicorn app.main:app --reload                     # FastAPI
celery -A app.worker.celery_app worker -l info    # Celery worker
```

### Step 5 — Verify

```bash
curl http://localhost:8000/api/v1/health
# {"status":"healthy","version":"1.0.0","database":true,...}
```

API documentation: http://localhost:8000/docs

---

## 6. Environment Variables

See `.env.example` for the full list. Critical variables:

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | ✅ | JWT signing key — min 32 chars, use `openssl rand -hex 64` |
| `SUPABASE_URL` | ✅ | Your Supabase project URL |
| `SUPABASE_ANON_KEY` | ✅ | Supabase public anon key |
| `SUPABASE_SERVICE_ROLE_KEY` | ✅ | Service role key — **NEVER expose to client** |
| `SUPABASE_JWT_SECRET` | ✅ | JWT secret from Supabase dashboard |
| `DATABASE_URL` | ✅ | Direct PostgreSQL connection string |
| `REDIS_URL` | ✅ | Redis connection string |
| `OPENAI_API_KEY` | Optional | Required for AI features; set `AI_ENABLED=false` to skip |
| `RESEND_API_KEY` | Optional | Required for email; emails silently skipped if not set |
| `CLAMAV_ENABLED` | Optional | Set `false` in dev if ClamAV not running |

---

## 7. Running the API

```bash
# Development (auto-reload)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Production (4 workers)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4

# Celery worker (AI + email tasks)
celery -A app.worker.celery_app worker --loglevel=info --queues=ai,email

# Celery Flower dashboard (monitor tasks)
celery -A app.worker.celery_app flower --port=5555
```

> **Note:** In production, Swagger UI (`/docs`) is automatically disabled. Set `APP_ENV=development` to enable it.

---

## 8. Running Tests

```bash
# All tests
pytest

# With coverage report
pytest --cov=app --cov-report=html

# Unit tests only (fast, no mocking needed)
pytest tests/unit/

# Integration tests
pytest tests/integration/

# Specific test
pytest tests/unit/test_security_and_schemas.py::TestBypassToggle
```

---

## 9. API Reference

Base URL: `http://localhost:8000/api/v1`

### Authentication

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/auth/register` | None | Register publisher account |
| `POST` | `/auth/login` | None | Get JWT tokens |
| `POST` | `/auth/refresh` | None | Refresh access token |
| `GET` | `/auth/me` | Any | Current user profile |
| `PATCH` | `/auth/me` | Any | Update own profile |
| `PATCH` | `/auth/users/{id}/role` | SuperAdmin | Change user role |

### Content (Public)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/content` | None | Browse published content |
| `GET` | `/content/{id}` | None | Get single item |
| `POST` | `/content/{id}/view` | None | Increment view count |
| `POST` | `/content/{id}/download` | None | Get signed download URL |
| `POST` | `/content` | Publisher+ | Create draft |
| `POST` | `/content/{id}/submit` | Publisher+ | Submit draft for review |
| `GET` | `/content/my` | Publisher+ | Own submissions |
| `PATCH` | `/content/{id}` | Publisher+ | Update own draft |

### Content (Admin)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/admin/content` | Operator+ | All content (any status) |
| `GET` | `/admin/content/{id}` | Operator+ | Get any item |
| `PATCH` | `/admin/content/{id}` | Operator+ | Update any item |
| `POST` | `/admin/content/{id}/bypass` | **Operator only** | Emergency bypass |
| `POST` | `/admin/content/{id}/archive` | Operator+ | Archive content |
| `GET` | `/admin/content/{id}/signed-url` | Operator+ | Private download URL |
| `DELETE` | `/admin/content/{id}` | SuperAdmin | Hard delete |

### Review

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/review/queue` | Reviewer+ | Pending review items |
| `GET` | `/review/{id}/panel` | Operator+ | Panel status |
| `POST` | `/review/{id}/decide` | **Reviewer only** | Submit decision |
| `GET` | `/review/{id}/comments` | Publisher+ | View reviewer comments |

### Files

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/files/upload` | Publisher+ | Upload document |
| `POST` | `/files/upload/thumbnail` | Operator+ | Upload thumbnail |
| `DELETE` | `/files/{id}/file` | Operator+ | Remove file |

### Admin

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/admin/audit-logs` | Operator+ | Immutable audit trail |
| `GET` | `/admin/analytics` | Operator+ | Content statistics |
| `GET` | `/admin/users` | Operator+ | All users |
| `POST` | `/admin/users/{id}/deactivate` | SuperAdmin | Deactivate account |
| `GET` | `/notifications` | Any | Own notifications |
| `PATCH` | `/notifications/{id}/read` | Any | Mark as read |
| `GET` | `/health` | None | Health check |

---

## 10. Security Architecture

### Defence in Depth

```
Internet → Cloudflare WAF → TLS 1.3 → Nginx → Rate Limiter → JWT Auth
                                                              ↓
                                              RBAC Middleware (role check)
                                                              ↓
                                              PostgreSQL RLS (row-level)
                                                              ↓
                                              Audit Log (immutable trigger)
```

### Key Controls

| Control | Implementation |
|---|---|
| Authentication | Supabase Auth (GoTrue) + short-lived JWTs (15 min) in Authorization header |
| Password hashing | bcrypt, cost factor 12 |
| MFA | TOTP mandatory for Operator, Reviewer, SuperAdmin |
| SQL injection | SQLAlchemy ORM + parameterised queries only; no raw SQL in application |
| XSS | CSP header; Pydantic strips HTML from string fields |
| CSRF | SameSite cookies + CORS allowlist |
| File uploads | Magic bytes MIME check + ClamAV scan + UUID rename + 50MB limit |
| Rate limiting | slowapi + Redis: 100 req/min public, 300 authenticated |
| Brute force | Progressive lockout: 5 attempts → 15 min block |
| Audit trail | Append-only `audit_logs` table; DB triggers for critical events |
| Secrets | Environment variables only; never in code or Git |

---

## 11. Role & Permission Model

```
public  <  publisher  <  operator  <  reviewer  =  superadmin
```

| Permission | Public | Publisher | Operator | Reviewer | SuperAdmin |
|---|---|---|---|---|---|
| Browse published content | ✓ | ✓ | ✓ | ✓ | ✓ |
| Submit content | — | ✓ | ✓ | ✓ | ✓ |
| View ALL submissions | — | — | ✓ | ✓ | ✓ |
| **Use bypass toggle** | — | — | ✓ | **✗** | ✓ |
| **Submit review decision** | — | — | — | ✓ | ✓ |
| View audit logs | — | — | ✓ | ✓ | ✓ |
| Manage users | — | — | — | — | ✓ |

> **Critical:** Reviewers cannot use the bypass toggle. This is enforced at both the API layer (explicit role check) and the schema level (Reviewer role excluded from bypass endpoint).

---

## 12. Review Workflow

```
Draft → Submit → Under Review → [All 3 Approve] → Published (automatic)
                              → [Any 1 Rejects]  → Rejected
                              → [Revision Req.]  → Publisher notified → Resubmit
```

1. Publisher creates a draft and uploads a file
2. Publisher clicks "Submit for Review"
3. Database trigger creates 3 `review_decisions` rows (one per reviewer) and notifies all reviewers
4. Each reviewer independently reviews and submits their decision
5. Database trigger `check_review_consensus` fires after each decision:
   - **All 3 approved** → content auto-publishes immediately
   - **Any 1 rejected** → content rejected immediately; publisher notified
   - **Revision requested** → publisher notified; must resubmit
6. Published content is immediately visible on the public portal

---

## 13. Bypass Toggle

The bypass allows an Operator to publish content without waiting for all 3 reviewers.

### Safeguards

1. **Role restriction** — Only `operator` role (not `reviewer`) can activate
2. **3-step UI** — Toggle → enter reason (≥20 chars) → type "CONFIRM"
3. **Server-side confirmation** — "CONFIRM" validated server-side, not just frontend
4. **Rate limit** — Maximum **3 bypasses per operator per day** (DB trigger enforced)
5. **Audit log** — Immutable record written by PostgreSQL trigger; cannot be deleted
6. **Instant notification** — All 3 reviewers + all SuperAdmins notified by email + in-app
7. **Visual flag** — Bypassed content shows "BYPASSED" badge in admin panel

### Bypass API

```bash
POST /api/v1/admin/content/{content_id}/bypass
Authorization: Bearer <operator_token>
Content-Type: application/json

{
  "reason": "Emergency publication needed for ministerial briefing document",
  "confirmation": "CONFIRM"
}
```

---

## 14. AI Features

All AI features are **optional** (`AI_ENABLED=false` disables all of them).

| Feature | Trigger | Model | Cost |
|---|---|---|---|
| Abstract summarisation | On file upload | gpt-4o-mini | ~$0.001/doc |
| Semantic search | On publish (index) | text-embedding-3-small | ~$0.002/1K docs |
| Auto-tagging | On submission | gpt-4o-mini | ~$0.001/doc |

**Self-hosted alternative:** Replace OpenAI with Ollama + `llama3` / `nomic-embed-text` for zero API cost. Set `OPENAI_API_KEY` to your Ollama endpoint.

Estimated total AI cost: **$3–8 USD/month** at typical BRCRN volume.

---

## 15. Deployment (Production)

### Docker Compose

```bash
# Build and start all services
docker compose -f docker-compose.yml up -d --build

# View logs
docker compose logs -f api

# Scale workers
docker compose up -d --scale worker=2
```

### Recommended Infrastructure

| Service | Option | Cost |
|---|---|---|
| VPS (API + Worker) | NepCloud / DigitalOcean 2GB | ~$15–25/month |
| Database | Supabase Pro | $25/month |
| Frontend | Vercel | Free |
| CDN / WAF | Cloudflare | Free |
| Email | Resend.com | Free (3K/month) |

### Pre-Launch Checklist

- [ ] `APP_ENV=production` in .env
- [ ] `DEBUG=false`
- [ ] `/docs` and `/redoc` disabled (automatic in production)
- [ ] SSL certificate installed (Let's Encrypt / Certbot)
- [ ] Cloudflare proxy enabled
- [ ] Redis password set
- [ ] All default passwords changed after seeding
- [ ] MFA enabled on all admin accounts
- [ ] Penetration test completed
- [ ] Backup restore tested

---

## 16. Seeding Initial Users

```bash
# Create SuperAdmin, 3 Reviewers, and 1 Operator
python scripts/seed_users.py
```

> ⚠️ **Change all default passwords immediately** after first login.  
> Default passwords are visible in `scripts/seed_users.py`.

---

## 17. Troubleshooting

| Problem | Solution |
|---|---|
| `SECRET_KEY must be changed from default` | Set `SECRET_KEY` in `.env` to output of `openssl rand -hex 64` |
| `Supabase client not initialized` | Ensure `SUPABASE_URL` and keys are set; check startup logs |
| `Bypass rate limit exceeded` | Wait until next calendar day; limit resets daily |
| `File rejected: malicious content` | ClamAV detected a threat; use a different file |
| `ClamAV unavailable` | Set `CLAMAV_ENABLED=false` in `.env` for development |
| `422 Validation failed` on bypass | Must include exactly `"CONFIRM"` in `confirmation` field |
| `403 Insufficient permissions` | Check role; Reviewers cannot use bypass toggle |
| Celery tasks not running | Ensure Redis is running; check `CELERY_BROKER_URL` |
| AI features not working | Set `OPENAI_API_KEY` or set `AI_ENABLED=false` |

---

## License

This software is developed for and owned by the **Government of Nepal, Ministry of Forests and Environment**. All rights reserved.

GCF Project FP118 — Building a Resilient Churia Region in Nepal (BRCRN)

---

*For technical support: [it@brcrn.gov.np](mailto:it@brcrn.gov.np)*  
*For content inquiries: [info@brcrn.gov.np](mailto:info@brcrn.gov.np)*
