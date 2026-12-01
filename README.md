# SaaSquatch Leads · SmartVerify & Lead Intelligence

> **Caprae Capital / SaaSquatch Leads Pre-Work Submission**  
> Built to extend [SaaSquatch Leads](https://www.saasquatchleads.com/) with live business discovery, fuzzy deduplication, HTTP/SSL/DNS `MX` verification, and explainable ICP prioritization.

---

## 1. Problem Analysis & Business Rationale

Reviewing the SaaSquatch Leads platform and product demos highlighted four high-impact opportunities to elevate conversion efficiency for sales teams and search-fund / ETA operators:

1. **Duplicate Lead Waste:** Multi-source scrapes (e.g., `Growjo + Apollo`) produce repeated company rows (e.g., the same domain appearing multiple times with slightly different legal suffixes), wasting outreach time and enrichment credits.
2. **Unverified & Placeholder Data:** Raw scraped lists frequently contain placeholder strings (`"Email information missing."`, `"Phone number unavailable."`, `"Financial data is currently unavailable."`) without confirming whether the company website is alive or its domain has valid mail servers (DNS `MX` records).
3. **Lack of Caprae-Aligned Prioritization:** A flat 20+ column horizontal table treats dead domains, low-fit companies, and high-upside acquisition targets equally. Searchers need to know *why* a target fits and whether it has post-acquisition digital/AI transformation upside.
4. **Generic Outreach:** Reps still spend manual time researching each website before writing a first-touch email.

### What SmartVerify Adds (2 Core Features)

1. **Live Business Scraper, Smart Deduplication & DNS/MX Verification Engine**
   - **Live Business Discovery (`discovery.py`):** Scrapes real businesses by industry & city using the free public **OpenStreetMap Overpass + Nominatim** APIs (zero paid API keys required), or ingests any CSV/single domain.
   - **Deduplication & Cleanup (`dedup.py`):** Sanitizes scraper placeholder text (`"Email information missing."`, `"N/A"`, etc.) into structured nulls and collapses duplicates via **canonical domain extraction** + **fuzzy corporate name matching** (`SequenceMatcher`), tracking `merged_count` and `merged_aliases`.
   - **Live Website & Email Verification (`enrichment.py`):** Audits each unique domain live using **async HTTP/SSL probing**, **DNS `MX` record lookup** (identifying Google Workspace, Microsoft 365, Proofpoint, Mimecast, Zoho), and **HTML signal scraping** (live emails, phones, LinkedIn links, tech stack, copyright year, analytics presence, and hiring signals).
   - **Ethical Multi-Page Crawl:** Reads each site's `robots.txt` first and only follows the internal `/contact` and `/about` pages it allows (max 2 subpages, bounded concurrency, identified bot User-Agent). Contact details usually live on those pages, so this finds real emails/phones that homepage-only scrapers miss. Each lead shows a `robots.txt Respected` badge and the number of pages crawled.
   - **Email Deliverability Intelligence:** Beyond `MX`, queries DNS `TXT` records for **SPF** and **DMARC** (including the DMARC policy, e.g. `quarantine`/`reject`), and classifies the best contact as a **Direct Person** inbox (`jason@basecamp.com`) vs. a shared **Role Inbox** (`info@`, `sales@`). When the crawl finds a direct address, it replaces a role inbox automatically.
   - **Mobile Readiness Check:** Flags sites without a responsive `viewport` meta tag as `Not Mobile-Optimized`, a concrete modernization signal for post-acquisition upside.

2. **Explainable ICP / Acquisition Scoring + Signal-Driven Outreach & CRM Sync**
   - Ranks leads `0–100` (`Tier A / B / C`) across 4 user-adjustable weight sliders: **Live Verification & Deliverability** (MX + SPF/DMARC), **ICP Firmographic Fit**, **AI/Digital Transformation Upside** (e.g., established business + legacy web stack + missing analytics), and **Growth & Contactability**.
   - Generates tailored cold emails, LinkedIn connection notes, call openers, and HubSpot/CRM-ready JSON webhook payloads grounded in each lead's live scraped signals, with clean filtered CSV export.

---

## 2. Full-Stack Architecture & Engineering Decisions

```mermaid
flowchart LR
    U["User Browser (Next.js 15 + Tailwind)"] -->|"/api/* proxy"| API["FastAPI REST API (Python 3.13)"]
    API --> DEDUP["Deduplication & Sanitization Engine"]
    API --> ENRICH["Async Verification Worker (Semaphore-bounded httpx + dnspython + BS4)"]
    ENRICH --> CACHE["TTL Domain Cache (In-Memory TTLCache / Redis)"]
    ENRICH --> EXT["Public Websites & DNS MX"]
    API --> SCORE["Explainable ICP Scoring & Outreach Engine"]
    API --> DB["SQLAlchemy ORM (SQLite Local / PostgreSQL Prod)"]
```

### Exact Tech Stack
* **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, React Icons (`react-icons`)
* **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Uvicorn
* **Scraping & Validation:** `httpx` (async HTTP + TLS checks), `BeautifulSoup4` (HTML parsing), `dnspython` (DNS `MX` / SPF / DMARC lookups), `urllib.robotparser` (robots.txt compliance), `difflib` (fuzzy deduplication)
* **Testing:** `pytest` + FastAPI `TestClient`

### UX Design Choices
* **Light ClickUp-Style Workspace + Slide-Over Drawer:** Clean white/light-gray left sidebar navigation (**Leads Pipeline**, **Live Scraper**, **Scoring Rules**) and a 6-column scannable table replacing wide 25-column horizontal scrolling; full audit telemetry, score breakdown, outreach drafts, and CRM push open in a clean slide-over drawer.
* **Transparent Scoring Sliders:** Users adjust ICP weights in real time and immediately re-rank leads with explicit rationale bullets.

### Data Storage, Caching & Performance
* **Database Strategy:** Uses **SQLAlchemy 2.0** so the exact same schema runs zero-config on **SQLite** locally (`dealscout.db`) and switches to **PostgreSQL** (e.g., AWS RDS or Neon/Supabase) in production via `DATABASE_URL`.
* **Caching:** `DomainCache` (`cachetools.TTLCache`, 1-hour TTL) caches domain HTTP/SSL/MX/signal audits so repeated verification requests return immediately without re-scraping (`cache_hits` tracked in KPIs). In multi-worker production, swap the cache backend via `REDIS_URL` to **Redis (Upstash / AWS ElastiCache)**.
* **Concurrency & Rate Limiting:** Batch domain verification uses `asyncio.gather` bounded by `asyncio.Semaphore(5)` and explicit `8s` timeouts to scrape fast without overwhelming targets or hitting ephemeral port limits.
* **Schema Evolution:** On startup the API adds any newly introduced `Lead` columns to an existing database (additive migration), so upgrading never requires deleting local data. In production this would move to Alembic migrations.

### Ethical Data Collection
* Only public company websites and public DNS records are used; no login walls, no personal social profiles, no paid data brokers.
* `robots.txt` is checked before any subpage is fetched; disallowed pages are skipped and the lead is labeled accordingly.
* At most 3 pages per domain, 5 domains in parallel, 1-hour caching to avoid repeat requests, and a clearly identified bot User-Agent.

### Hosting, Deployment & Cloud Provider Plan
* **Frontend Hosting (Static/Edge SSR):** **Vercel** (zero-config Next.js deployment with global CDN and `/api/*` rewrite to backend).
* **Backend Hosting (Containerized API):** **GCP Cloud Run** or **AWS ECS Fargate** (serverless containers scaling to zero when idle, running `uvicorn app.main:app`).
* **Managed Data Services:** **AWS RDS / Supabase (PostgreSQL)** + **Upstash / AWS ElastiCache (Redis)**.
* **CI/CD:** GitHub Actions running `pytest` + `next build` on pull requests before deploying containers.

---

## 3. Repository Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, CORS, lifespan DB init
│   │   ├── config.py              # Pydantic settings (SQLite/Postgres/Redis)
│   │   ├── database.py            # SQLAlchemy engine & session lifecycle
│   │   ├── models.py              # Lead ORM model
│   │   ├── schemas.py             # Pydantic v2 request/response contracts
│   │   ├── routers/leads.py       # REST API (import, upload, enrich, rescore, outreach, export)
│   │   └── services/
│   │       ├── dedup.py           # Sanitization, domain normalization, fuzzy merge
│   │       ├── enrichment.py      # Async HTTP/SSL, robots.txt crawl, MX/SPF/DMARC, HTML signals + TTL cache
│   │       ├── scoring.py         # Weighted 4-pillar ICP & M&A upside scoring
│   │       └── outreach.py        # Signal-driven email/LinkedIn/CRM generator
│   ├── tests/test_pipeline.py     # Unit & API integration tests
│   └── requirements.txt
├── data/
│   └── sample_leads.csv           # 16 realistic B2B rows with intentional duplicates & messy fields
└── frontend/
    └── src/
        ├── app/page.tsx           # Main intelligence dashboard
        ├── components/            # KpiCards, ScoringPanel, LeadDrawer
        └── lib/                   # TypeScript types & typed API client
```

---

## 4. Quick Local Setup (2 Terminals)

### 1. Start the Backend API (`http://127.0.0.1:8000`)
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Interactive Swagger API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Start the Frontend (`http://localhost:3000`)
```bash
cd frontend
npm install
npm run dev
```

### 3. Run Automated Tests
```bash
cd backend
pytest -v
```

---

## 5. Quick Walkthrough Steps (For Evaluators)
1. Open `http://localhost:3000` and click **Load Sample Dataset** — watch 16 raw rows collapse into 12 unique companies (merging `Locus Technologies` x3, `Ualett` x2, `Bookminders` x2).
2. Click **Verify All Live** — the backend runs concurrent live HTTP, SSL, DNS `MX`/SPF/DMARC, robots.txt-compliant `/contact` + `/about` crawling, mobile-readiness, tech-stack, and transformation-signal checks. Leads with a **Direct** person email get a green badge in the Contact column.
3. Try **Scrape & Verify** with any live domain (e.g., `capraecapital.com` or `stripe.com`).
4. Adjust the **ICP Scoring Weights** sliders and click **Apply Weights & Re-Rank**.
5. Click any row to inspect the **Live Audit**, **Score Breakdown**, **Cold Email Draft**, and **Push to CRM**, or click **Export Clean CSV**.
