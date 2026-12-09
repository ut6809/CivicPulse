# CivicPulse

**Explainable Autonomous Civic Intelligence & Municipal Response Planning**

> **Live Demo:** [https://civicpulse-frontend-one.vercel.app](https://civicpulse-frontend-one.vercel.app)  
> **Backend Health:** [https://civicpulse-bjxo.onrender.com/api/health](https://civicpulse-bjxo.onrender.com/api/health)

CivicPulse is an autonomous systems MVP built for the **Autonomous Systems** track (secondary: **Intelligence & Prediction**). Instead of acting as a passive complaint CRUD list, it ingests citizen reports, consolidates duplicate or related issues using ML, semantic, geospatial, and temporal signals, scores incident priority transparently, and generates rule-based municipal response plans gated behind human approval.

Every processed report executes and logs a seven-stage autonomous loop:

**OBSERVE → ANALYZE → REASON → PLAN → VALIDATE → ACT → ADAPT**

---

## Key Capabilities

- **Zero-Friction Citizen Intake (`/report`):** Submit complaints with description, optional category, area preset, keyboard-accessible coordinates or interactive Leaflet map pin, and optional photo evidence (metadata-stripped via Pillow). Returns a 128-bit tracking ID (`CP-...`).
- **Privacy-Preserving Tracking (`/track`):** Citizens view status, assigned department, service area, and planned response steps without exposing internal agent logs or raw coordinates.
- **ML Classification & Explainability:** Scikit-learn TF-IDF + Logistic Regression across 7 civic categories (`Road damage`, `Drainage`, `Waterlogging`, `Waste`, `Streetlight`, `Water supply`, `Other`), complete with confidence scores, low-confidence handling, and top evidence terms.
- **Multi-Factor Incident Correlation & NetworkX Graph:** Combines semantic cosine similarity (`all-MiniLM-L6-v2` locally, or 384-d n-gram projection in lightweight cloud mode), Haversine distance (`150m` threshold), temporal windows (`72h`), and category compatibility using:
  `S = 0.45 × Semantic + 0.30 × Geographic + 0.25 × Temporal`
- **Transparent Priority Engine (0–100):** Weighted scoring across Impact (`30%`), Urgency (`25%`), Report Frequency (`20%`), Critical Location (`15%`), and Evidence Quality (`10%`) — allowing single high-impact reports to receive `HIGH`/`CRITICAL` priority.
- **Human-in-the-Loop Governance & Sandbox Dispatch:** Consequential plans require administrator approval (`/admin/approvals`). Only after approval can operators trigger **Simulate Municipal Dispatch (Sandbox Only)**, which explicitly records simulated execution without claiming real crew dispatch.
- **Geospatial Intelligence Map (`/admin/map`):** Leaflet + OpenStreetMap with marker clustering, DBSCAN hotspot detection, synchronized selection, and an interactive keyboard-accessible coordinates table.
- **On-Demand AI Insights (`/admin/insights`):** Google Gemini integration (`x-goog-api-key` header, SQL-aggregated summary, TTL caching) with automatic deterministic local fallback if unconfigured or quota-exhausted.

---

## Architecture

```mermaid
flowchart LR
    C["Citizen Portal (React + Vite + Leaflet)"] -->|POST /api/reports| API["FastAPI Backend"]
    API --> OBS["1. OBSERVE (128-bit ID + SQLite)"]
    OBS --> ANA["2. ANALYZE (TF-IDF + Embeddings + SQL Pre-filter)"]
    ANA --> REA["3. REASON (S-Score + NetworkX + Priority 0-100)"]
    REA --> PLN["4. PLAN (Rule-Based Dept Plan)"]
    PLN --> VAL["5. VALIDATE (Schema + Safety Checks)"]
    VAL --> ACT["6. ACT (Tasks + Human Approval Gate)"]
    ACT -->|New Corroborating Evidence| ADP["7. ADAPT (Re-score + Revise Plan v2+)"]
    ACT -->|Approved| SIM["Sandbox Dispatch Simulation"]
```

### Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, Vite, Tailwind CSS, React Router, Leaflet, `leaflet.markercluster`, ESLint, Vitest |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, SQLite (`WAL`), Ruff, Pytest |
| **AI / ML** | Scikit-learn (`TF-IDF` + `LogisticRegression`, `DBSCAN`), `sentence-transformers/all-MiniLM-L6-v2` (with 384-d lightweight fallback), NetworkX, NumPy |
| **External AI** | Google Gemini REST API (optional, on-demand executive insights only) |

### Key Project Structure

```text
├── backend/
│   ├── agent/orchestrator.py           # 7-stage autonomous agent & dispatch simulation
│   ├── api/                            # Public, auth, and paginated admin endpoints
│   ├── data/seed_bhilai.py             # 13 synthetic Bhilai demo records
│   ├── models/tables.py                # 7 SQLite tables + composite indexes
│   ├── schemas/api_schemas.py          # Strict Pydantic request/response schemas
│   ├── services/                       # Classifier, similarity, geo, temporal, incident, priority, auth, rate limiter, insights
│   ├── tests/                          # 22 Pytest unit & integration tests
│   ├── requirements.txt                # Full local ML dependencies
│   └── requirements-render.txt         # Lightweight Render 512MB dependencies
├── frontend/
│   ├── src/components/                 # Map (XSS-safe DOM popups), Navbar, PaginationControls, StatusBadge
│   ├── src/layouts/                    # PublicLayout & AdminLayout (with demo sandbox banner)
│   ├── src/pages/                      # Citizen portal & 7 admin views
│   └── src/App.test.jsx                # Vitest component & accessibility tests
├── docs/EVALUATION_EVIDENCE.md         # Evaluation criteria mapping & test evidence
├── render.yaml                         # Render deployment blueprint
└── frontend/vercel.json                # Vercel SPA rewrite configuration
```

---

## Five-Minute Evaluator Walkthrough

1. **Launch Isolated Demo Sandbox:** Open [https://civicpulse-frontend-one.vercel.app](https://civicpulse-frontend-one.vercel.app) (or `http://localhost:5173`) and click **Explore Demo**. This issues a least-privilege `demo_evaluator` session scoped strictly to `civicpulse_demo.db` (13 synthetic Bhilai reports consolidated into 9 incidents). Live data in `civicpulse.db` is untouched.
2. **Audit Consolidation & Reasoning:** Open **Incidents** and select the Supela drainage incident (`INC-1001`). Inspect its priority factors, NetworkX graph metrics, `plan_history`, tasks, and 7-stage `agent_actions` trail.
3. **Trigger Live Intake → Adaptation:** Open **Report Issue** (`/report` — shows **Demo Sandbox Active**). Choose **Supela, Bhilai** (or enter `21.2095, 81.3441` via keyboard and click **Apply Coordinates to Map Pin**) and submit:
   > `Choked roadside drain overflowing with foul black sewage at Supela Sabzi Market`
   Return to **Incidents** to see the consolidated report count, recalculated priority, incremented `plan_version`, and new `ADAPT` audit event.
4. **Human Approval & Sandbox Dispatch:** Open **Approvals**, approve the updated plan, return to **Incidents**, and click **Simulate Municipal Dispatch (Sandbox Only)**.
5. **Map & Insights:** Explore **Incident Map** (marker clustering, DBSCAN hotspots, and keyboard-selectable coordinates table) and **AI Insights** (deterministic local analytics fallback in demo mode).

---

## API Overview

| Scope | Endpoint | Purpose |
| --- | --- | --- |
| **Public** | `GET /api/health` | Service health check |
| **Public** | `GET /api/public/overview` | Aggregated counts, Bhilai area presets, categories |
| **Public** | `POST /api/reports` | Submit citizen complaint (rate-limited, image metadata stripped) |
| **Public** | `POST /api/demo/reports` | Submit complaint into isolated demo DB |
| **Public** | `GET /api/reports/{tracking_id}` | Minimal citizen tracking view (no internal logs or raw coords) |
| **Auth** | `POST /api/auth/login` | Admin / evaluator JWT login (bcrypt-verified, rate-limited) |
| **Auth** | `POST /api/auth/demo-login` | One-click isolated demo sandbox JWT |
| **Admin** | `GET /api/admin/dashboard` | SQL-aggregated metrics & DBSCAN hotspots |
| **Admin** | `GET /api/admin/incidents` | Paginated, filterable, sortable incidents |
| **Admin** | `GET /api/admin/incidents/{id}` | Full explainability, relationships, tasks, & 7-stage audit log |
| **Admin** | `POST /api/admin/incidents/{id}/simulate-dispatch` | Approval-gated sandbox dispatch simulation |
| **Admin** | `GET /api/admin/reports` | Paginated newest-first citizen submissions |
| **Admin** | `GET /api/admin/map` | Paginated geospatial incidents, reports, & hotspots |
| **Admin** | `GET /api/admin/approvals` & `POST .../decision` | Paginated approval queue & `APPROVED`/`REJECTED` workflow |
| **Admin** | `GET /api/admin/activity` | Paginated immutable agent audit log |
| **Admin** | `POST /api/admin/insights/generate` | On-demand Gemini insights with TTL cache & local fallback |

---

## Local Setup

### Prerequisites
- Python 3.12+
- Node.js 20+ and npm

### Install & Configure

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt ruff
npm --prefix frontend ci
```

Update `ADMIN_PASSWORD` and `JWT_SECRET_KEY` in `.env` for local admin access. (`GEMINI_API_KEY` is optional.)

### Run Locally

```bash
# Terminal 1 — Backend
backend/.venv/bin/python -m uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Frontend
npm --prefix frontend run dev
```

Open [http://localhost:5173](http://localhost:5173).

---

## Linting, Testing, & Build

```bash
backend/.venv/bin/ruff check backend
backend/.venv/bin/python -m pytest backend/tests -v
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
```

---

## Deployment (Render + Vercel)

- **Backend (Render):** Uses `render.yaml` (`pip install -r backend/requirements-render.txt`, `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, `USE_LIGHTWEIGHT_EMBEDDINGS=true`, `ENVIRONMENT=production`). Production startup fails fast if `JWT_SECRET_KEY` is weak/default, `ADMIN_PASSWORD` is weak/default, or `SEED_DEMO_DATA=true`.
- **Frontend (Vercel):** Set **Root Directory** to `frontend`, **VITE_API_BASE_URL** to your Render URL, and use `frontend/vercel.json` for SPA routing.

---

## Current Limitations

- Rate limiting (`backend/services/rate_limiter.py`) is in-memory per process; multi-replica deployments should use a shared store such as Redis.
- SQLite is intended for single-node MVP scale; high-concurrency production workloads should migrate to PostgreSQL.
- The configured Render free service uses an ephemeral filesystem. Its local SQLite databases and uploaded images can be lost when the service restarts, redeploys, or spins down. The demo sandbox reseeds synthetic records when needed, but user-submitted demo data is temporary.
- Dispatch is a sandbox simulation, and adaptation is rule-driven replanning rather than online model retraining.
