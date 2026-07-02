# Churia Knowledge Center (CKC)

An interactive, secure, and modern knowledge-sharing platform developed for the **Government of Nepal, Ministry of Forests and Environment (MoFE)** and the **Building a Resilient Churia Region in Nepal (BRCRN)** project. 

The platform acts as a digital repository for Churia research papers, journals, and brochures. It automates content aggregation by scraping the official BRCRN website, processes researcher uploads through a multi-reviewer consensus workflow, automates PDF thumbnail generation, and incorporates a Forest Ecosystem Digital Gateway synced with the National Forest Information System (NFIS).

---

## Table of Contents

1. [Key Features](#key-features)
2. [Architecture Overview](#architecture-overview)
3. [Prerequisites](#prerequisites)
4. [Quick Start (Docker Compose)](#quick-start-docker-compose)
5. [Local Development Setup](#local-development-setup)
   - [Database Setup](#1-database-setup)
   - [Backend Setup](#2-backend-setup)
   - [Frontend Setup](#3-frontend-setup)
6. [Scraper & Importer Pipeline](#scraper--importer-pipeline)
7. [Consensus Review & Operator Bypass](#consensus-review--operator-bypass)
8. [PDF Thumbnail Generation](#pdf-thumbnail-generation)
9. [Forest Ecosystem Digital Gateway](#forest-ecosystem-digital-gateway)
10. [Troubleshooting & FAQ](#troubleshooting--faq)

---

## Key Features

* **3-Reviewer Consensus Workflow:** Researcher submissions must receive approval from all three designated reviewers to be published. A single rejection rejects the document.
* **Operator Bypass Window:** Content Operators can bypass the review process during a daily 1-hour emergency window (12:00 PM - 1:00 PM local time). An interactive visual timer is displayed during this window.
* **Web Scraping Pipeline:** Automated background crawler that scrapes BRCRN's official website, parses HTML, extracts links/PDFs from embedded `dearflip` script configurations, and deduplicates records.
* **Automatic PDF Thumbnails:** Generates high-quality JPEG thumbnails from the first page of uploaded PDFs.
* **Forest Ecosystem Digital Gateway:** Digital dashboards for Forest Inventories, DFO/FUG Operational Plans workflows, and NFIS sync logging.
* **Security & Antivirus Scanning:** Magic-bytes MIME type validation (to prevent extension spoofing) and automatic ClamAV antivirus scanning on all uploaded documents.
* **Local Architecture:** Configured for standalone onsite hosting. Removed Supabase cloud dependencies, replacing them with a local PostgreSQL server and local disk storage.

---

## Architecture Overview

```mermaid
graph TD
    Client[Next.js Frontend / Browser] -->|REST APIs / JWT| API[FastAPI Backend]
    API -->|Direct Queries / asyncpg| DB[(Local PostgreSQL)]
    API -->|Local File IO| Store[(Disk Storage: storage/)]
    API -->|Queue Jobs| Redis[Redis Broker]
    Redis -->|Tasks| Worker[Celery Background Worker]
    Worker -->|Scrape / Crawl| BRCRN[BRCRN Official Website]
    Worker -->|Render Page 1| PyMuPDF[PyMuPDF / Pillow]
    Worker -->|Antivirus Scan| ClamAV[ClamAV Daemon]
    Worker -->|AI Summaries| OpenAI[OpenAI API]
    Worker -->|Notifications| Resend[Resend API]
```

* **Frontend:** Next.js (React), Tailwind CSS, Axios, TypeScript, Vite.
* **Backend:** FastAPI (Python), asyncpg (high-performance async database client), Celery (task queuing), Redis (caching and Celery broker).
* **Database & Storage:** PostgreSQL 15+, Local Disk Storage (`storage/documents` and `storage/thumbnails`).
* **Antivirus Daemon:** ClamAV (scans uploaded files before saving).

---

## Prerequisites

Ensure the following tools are installed on your system:

| Tool | Version | Purpose |
|---|---|---|
| **Python** | 3.11+ | Backend runtime |
| **Node.js** | 18+ (LTS) | Frontend runtime |
| **PostgreSQL** | 15+ | Relational database |
| **Redis** | 7+ | Celery broker and rate-limiting store |
| **Docker** | 24+ / Compose | Containerized deployments |
| **Poppler** (Optional) | Latest | Required if PyMuPDF fallback is used for PDF rendering |

---

## Quick Start (Docker Compose)

The easiest way to run the entire system (Database, Redis, FastAPI, Celery, ClamAV) is using Docker Compose.

1. Navigate to the `backend` folder:
   ```bash
   cd backend
   ```
2. Copy the environment variables file and configure your settings:
   ```bash
   cp .env.example .env
   ```
3. Start the stack in detached mode:
   ```bash
   docker compose up --build -d
   ```
   *Note: ClamAV downloads virus signatures on first start, which can take up to 2 minutes. The API service healthcheck will wait until ClamAV is ready before starting.*
4. The backend API will be available at: `http://localhost:8000`
   * API Interactive Documentation (Swagger): `http://localhost:8000/docs`
5. To build/verify the standalone backend docker image separately:
   ```bash
   docker build -t churia-knowledge-center-backend .
   ```

---

## Local Development Setup

To run the frontend and backend manually for development:

### 1. Database Setup

1. Start your local PostgreSQL server.
2. Create a new database named `brcrn_knowledge_center`:
   ```sql
   CREATE DATABASE brcrn_knowledge_center;
   ```
3. The schema and initial seed data are located in `backend/app/db/schema.sql`. 
   > [!NOTE]
   > The FastAPI application automatically checks and applies the SQL schema file on startup. You do not need to import it manually unless you want to review the database structure.

---

### 2. Backend Setup

1. Navigate to the `backend` directory:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   ```bash
   # Windows
   python -m venv venv
   .\venv\Scripts\activate

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
5. Edit `.env` and update the configurations:
   * Generate a strong JWT Secret: `openssl rand -hex 64`
   * Configure your PostgreSQL DSN:
     ```env
     DATABASE_URL="postgresql+asyncpg://<username>:<password>@localhost:5432/brcrn_knowledge_center"
     ```
   * Configure Redis URL:
     ```env
     REDIS_URL="redis://localhost:6379/0"
     CELERY_BROKER_URL="redis://localhost:6379/1"
     ```
   * If you do not have ClamAV running locally, set: `CLAMAV_ENABLED=false`
6. Start the development server:
   ```bash
   uvicorn app.main:app --reload
   ```

---

### 3. Frontend Setup

1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```
2. Install npm packages:
   ```bash
   npm install
   ```
3. Create the local environment variables file:
   ```bash
   # Create a copy of the env variables template
   cp .env .env.local
   ```
   *Ensure `NEXT_PUBLIC_API_URL` points to your backend: `http://127.0.0.1:8000`*
4. Run the Next.js development server:
   ```bash
   npm run dev
   ```
5. Open your browser to `http://localhost:3000`.

---

## Scraper & Importer Pipeline

The scraping system regularly checks BRCRN's official website, downloads document links, extracts file attachments, and saves records directly to the local database.

* **HTML Parsing:** Uses `BeautifulSoup` to parse pages, trim whitespaces and format links properly.
* **DearFlip Config Extractor:** Contains customized regular expressions to parse Javascript scripts initializing DearFlip PDF viewer configurations and extract the underlying source PDF URLs.
* **Manual Execution:** Run the importer script from the `backend` folder:
  ```bash
  python -m app.services.imports.run_importer
  ```
* **API Trigger:** Authorized administrators can trigger import runs via:
  `POST /api/v1/imports/start`

---

## Consensus Review & Operator Bypass

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> UnderReview: Submit for Review
    UnderReview --> Approved: 3/3 Approvals
    UnderReview --> Rejected: 1/3 Rejection
    UnderReview --> Approved: Operator Bypass (12:00-13:00)
    Approved --> Published: DB System Importer
    Rejected --> Draft: Re-edit / Resubmit
```

### 1. Consensus Review
When a Researcher uploads a file, it enters the `under_review` queue. 
* Three registered reviewers must log in and submit an approval decision.
* **ALL** three reviewers must approve the document for it to transition to `approved`.
* A single `rejected` decision from any reviewer immediately rejects the document and returns it to `draft` status.

### 2. Operator Bypass Window
If reviews are delayed, Content Operators are granted a **Bypass Button** under these rules:
* Enforced daily **1-hour window** between **12:00 PM and 1:00 PM** (12:00 - 13:00) server local time.
* Outside this hour, the bypass action is completely locked and rejected at the API level.
* An interactive countdown timer is visible on the dashboard during this window, showing the remaining bypass time.

---

## PDF Thumbnail Generation

To provide interactive file cards on the dashboard, the system auto-generates thumbnails of uploaded documents.
* When a PDF is successfully uploaded via `POST /api/v1/files/upload`, the backend intercepts it.
* **PyMuPDF (`fitz`)** opens the file bytes in memory and renders the first page (index 0) into a raw JPEG byte stream.
* **Pillow (`PIL`)** resizes the JPEG byte stream to standard thumbnail dimensions ($300 \times 400$ px) using the Lanczos filter and saves it to local disk storage (`storage/thumbnails`).
* If thumbnail generation fails, a generic document card is displayed.

---

## Forest Ecosystem Digital Gateway

The digital gateway includes interfaces and APIs to monitor and record forest statistics:
1. **Forest Inventories Dashboard:** Tracks name, local FUG name, registry region, total hectares, species distribution, tree counts, and calculated carbon stock.
2. **DFO/FUG Operational Plans:** Multi-stage workflow monitoring operational plan submissions, renewals, and expiration warnings.
3. **NFIS Sync Logs:** Audit trail recording sync status (`success` or `failed`), records synced, and error reports for transmissions to the National Forest Information System.

---

## Troubleshooting & FAQ

### 1. Application throws `ValidationError` on start
Supabase has been fully removed; the app no longer reads any `SUPABASE_` variables. The only required secrets are `SECRET_KEY` (min 32 chars — `openssl rand -hex 64`) and `DATABASE_URL` pointing at your local PostgreSQL server, for example:
```env
SECRET_KEY="<openssl rand -hex 64 output>"
DATABASE_URL="postgresql+asyncpg://postgres:password@localhost:5432/brcrn_knowledge_center"
```

### 2. PDF Thumbnail rendering fails on Windows
Ensure the `pymupdf` library is successfully installed. If you encounter dependency issues, run:
```bash
pip install --upgrade pymupdf Pillow
```

### 3. Connection refused on `localhost:3310`
The backend attempts to connect to ClamAV. If you do not have ClamAV running, turn it off in `.env` by setting:
```env
CLAMAV_ENABLED=false
```

### 4. Git Push stalls or prompts for interactive login
Since remote repos can require credentials, run the push command manually in your desktop terminal:
```bash
git push -u origin main
```
