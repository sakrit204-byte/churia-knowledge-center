# Churia Knowledge Center (CKC)

An integrated scientific knowledge repository, digital forest inventory ecosystem gateway, and administrative review portal for the **President Churia-Terai Madhesh Conservation Development Board** (Government of Nepal).

---

## Project Architecture

The project is structured as a decoupled monorepo:
* **`backend/`**: A high-performance FastAPI Python application backed by a direct connection pool to a local PostgreSQL database (`asyncpg`). It includes native bcrypt user cryptography, secure Magic Bytes signature upload checks, PyMuPDF-based automatic thumbnail generation, and a continuously running background crawler.
* **`frontend/`**: A modern Next.js client application written in TypeScript and styled with Vanilla CSS and backdrop blurs (Glassmorphism). It embeds direct JWT authentication handles and interactive data plotting widgets via Recharts.

```
Churia_Knowledge_Center/
├── backend/
│   ├── app/
│   │   ├── api/             # Routes (Auth, Files, Library, Reviews, Gateway)
│   │   ├── core/            # Config settings & BCrypt Security
│   │   ├── db/              # asyncpg helpers & SQL migrations
│   │   ├── schemas/         # Pydantic validation types
│   │   ├── services/        # Auto-thumbnailer, audits, crawler loops
│   │   └── main.py          # FastAPI lifespan & Background Scraper
│   ├── scripts/             # Database creation & Seeding scripts
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/             # App Router pages (Knowledge, Review, Gateway, Submit)
│   │   ├── components/      # Common Header Layout
│   │   └── context/         # AuthContext & Axios token interceptors
│   ├── Dockerfile
│   └── package.json
└── docker-compose.yml       # Master Compose orchestrator
```

---

## Core System Features

### 1. Fixed Spacing Navbar Layout
The frontend layout resolves overlap bugs by wrapping pages in a custom `page-offset` wrapper:
* Height values are split between a Nepalese Government Banner (`84px`) and the Main Navigation Link bar (`64px`), locking layout offsets to a clean `148px` padding height.
* The header z-index sits at `1000` with `pointer-events: none` on the container to prevent click-blocking on page content underneath.

### 2. Glassmorphic Hero & Stat Dashboards
The library portal features a premium dark gradient banner decorated with three glowing glassmorphic status rings displaying:
* Total crawled/approved publications
* Active review decisions pending reviewer consensus
* Database synchronizations logged with the central NFIS node

### 3. Continuous Background Scraper
* The BS4 scraper runs continuously in an asyncio background task while the FastAPI server is active (configured for 1-hour intervals).
* Overrides stdout writes with a `safe_print` unicode handler to prevent Windows terminal character mapping crashes when processing Nepali Devanagari strings.
* Real-time duplicate tracking skips previously processed documents.
* Offline Fallback: If the live BRCRN servers are offline, the pipeline automatically loads mock seed research papers.

### 4. 3-Reviewer Consensus Pipeline
* When a draft is submitted, it initializes three blank reviewer voting slots.
* **Consensus rules:** A majority vote of the assigned slots (e.g. 2 out of 3 votes) decides publishing or rejection.
* **Operator Bypass Window:** System Operators can override consensus and force-publish a document, but this bypass button is locked outside the daily local window of **12:00 to 13:00**. The review panel displays an active ticking countdown to unlock or expiration.

### 5. Forest Gateway & NFIS Sync
* **Ecosystem Inventories:** Logs species counts, tree populations, and carbon stocks. Plotted on responsive Recharts charts.
* **Operational Plans:** Upload and review FUG/DFO forestry management plans.
* **NFIS Replication:** Triggers simulated database replication events, generating audit records.

---

## Seeded Officer Credentials

Use the following accounts on the Login Portal to access restricted actions:

| Role | Username / Email | Password |
| :--- | :--- | :--- |
| **SuperAdmin** | `superadmin@brcrn.gov.np` | `BRCRNAdmin@2025!` |
| **System Operator** | `operator@brcrn.gov.np` | `BRCRNOps@2025!` |
| **Reviewer 1** | `reviewer1@brcrn.gov.np` | `BRCRNReview@2025!` |
| **Reviewer 2** | `reviewer2@brcrn.gov.np` | `BRCRNReview@2025!` |
| **Reviewer 3** | `reviewer3@brcrn.gov.np` | `BRCRNReview@2025!` |
| **FUG Publisher** | `publisher1@brcrn.gov.np` | `BRCRNPublish@2025!` |

---

## Quick Start (Native Execution)

### Prerequisites
1. Python 3.11+
2. Node.js 18+
3. PostgreSQL server active (Default port 5432)

### Setup Steps
1. **Initialize Database:**
   Ensure PostgreSQL is running, then execute the database creation and seeding:
   ```bash
   cd backend
   python scripts/create_db.py
   python scripts/seed_users.py
   ```
2. **Start FastAPI Backend:**
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   *Interactive API Docs will be served at http://localhost:8000/docs*
3. **Start Next.js Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   *The Portal interface will be served at http://localhost:3000*

---

## Docker Compose Setup

Run the entire stack (including standalone postgres and redis containers) with a single command:
```bash
docker-compose up --build
```
This binds:
* Frontend Client: `http://localhost:3000`
* Backend API: `http://localhost:8000`
* PostgreSQL Database: `localhost:5432`
* Redis Store: `localhost:6379`
