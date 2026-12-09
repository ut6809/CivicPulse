# CivicPulse — Autonomous Civic Intelligence Platform

**CivicPulse** is an explainable autonomous civic operations MVP built for the **Autonomous Systems** (primary) and **Intelligence & Prediction** (secondary) hackathon tracks. It executes a 7-stage autonomous pipeline (**OBSERVE → ANALYZE → REASON → PLAN → VALIDATE → ACT → ADAPT**) that transforms citizen complaints into consolidated municipal incidents, computes transparent multi-factor severity scores, recommends departments, gates consequential plans behind human approval, and provides an explicitly labeled sandbox dispatch simulation.

---

## Evaluator Live-Demo Walkthrough (5 Minutes)

1. **Launch Isolated Demo Sandbox:**
   - Open `http://localhost:5173/` and click **Explore Demo** (or visit `/admin/login` and click **Explore Demo**).
   - This signs in with the least-privilege `demo_evaluator` account (`POST /api/auth/demo-login`) bound strictly to `backend/data/civicpulse_demo.db` (seeded with 13 Bhilai reports consolidated into 9 incidents). Live/production data in `civicpulse.db` is untouched.
2. **Inspect Seeded Consolidation & Reasoning (`/admin/incidents`):**
   - Open **Incidents** and select the Supela drainage incident (`INC-1001`, 3 consolidated reports).
   - Audit its **AI Decision Explanation**, **30/25/20/15/10% Priority Breakdown**, **NetworkX Graph Metrics**, **Adaptive Replanning History**, **Internal Tasks**, and **7-Stage Autonomous Agent Audit Trail** (`OBSERVE` through `ADAPT`).
3. **Trigger Live Intake → Consolidation → Adaptation (`/report`):**
   - Navigate to **Report Issue** (`/report`). Because the **Demo Sandbox Active** banner is shown, submitting routes to `POST /api/demo/reports`.
   - Select **Supela, Bhilai** (or enter `21.2095, 81.3441` using the keyboard coordinate fields + **Apply Coordinates to Map Pin**) and submit:
     `Choked roadside drain overflowing with foul black sewage at Supela Sabzi Market`
   - Observe the returned 128-bit tracking ID, ML category/confidence, and `DUPLICATE_OF`/`RELATED_TO` consolidation. Return to `/admin/incidents` to see the updated report count, recalculated priority score, incremented `plan_version`, and new `ADAPT` audit entry.
4. **Human Approval & Isolated Dispatch Simulation (`/admin/approvals` → `/admin/incidents`):**
   - Go to **Approvals** (`/admin/approvals`), enter optional notes, and click **Approve Plan**.
   - Return to **Incidents** (`/admin/incidents`) and click **Simulate Municipal Dispatch (Sandbox Only)** (`POST /api/admin/incidents/{id}/simulate-dispatch`), which marks tasks `SIMULATED_DISPATCHED` and logs an explicit `SIMULATION ONLY` notice without claiming real crew dispatch.
5. **Geospatial Map & Google Gemini Insights (`/admin/map` → `/admin/insights`):**
   - Open **Incident Map** (`/admin/map`) to view clustered markers, DBSCAN hotspots, synchronized selection, and the keyboard-interactive **Incident Coordinates Table**.
   - Open **AI Insights** (`/admin/insights`) and click **Generate AI Insights** (demo sandbox serves deterministic local analytics fallback; live admin accounts call Gemini via the `x-goog-api-key` header when `GEMINI_API_KEY` is configured and fall back seamlessly if quota is exhausted).

---

## Demo Isolation & Production Safeguards

- **Isolated Demo DB:** `backend/data/civicpulse_demo.db` is separated from `backend/data/civicpulse.db`.
- **Evaluator Demo Credentials (Isolated Demo Scope Only):**
  - `DEMO_EVALUATOR_USERNAME=demo-evaluator@civicpulse.local`
  - `DEMO_EVALUATOR_PASSWORD=EvaluatorDemo!2026`
- **Production Fail-Fast (`ENVIRONMENT=production`):** Startup aborts if `JWT_SECRET_KEY` is a default/short secret (`< 32` chars), `ADMIN_PASSWORD` is a default/weak password (`< 12` chars), or `SEED_DEMO_DATA=true`.

---

## Core Architecture & Stack

- **Frontend:** React 18, Vite, Tailwind CSS, React Router, Leaflet + OpenStreetMap + `leaflet.markercluster`, ESLint, Vitest.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, SQLite (`users`, `incidents`, `reports`, `relationships`, `tasks`, `approvals`, `agent_actions`), Ruff.
- **AI / ML Services:**
  - `backend/services/classification_service.py`: Scikit-learn TF-IDF + Logistic Regression across 7 civic categories with low-confidence fallback & keyword evidence extraction.
  - `backend/services/similarity_service.py`: `sentence-transformers/all-MiniLM-L6-v2` (384-d normalized embeddings) with memory + SQLite caching and cosine similarity.
  - `backend/services/geospatial_service.py`: Haversine distance (150m default threshold) and DBSCAN spatial hotspot clustering.
  - `backend/services/temporal_service.py`: Configurable temporal window analysis (72h default).
  - `backend/services/incident_engine.py`: SQL bounding-box + temporal + category pre-filtering (bounded to 200 recent candidates) followed by `S = 0.45*Semantic + 0.30*Geographic + 0.25*Temporal` + NetworkX relationship graph metrics.
  - `backend/services/priority_engine.py`: Transparent 0–100 priority scoring (Impact 30%, Urgency 25%, Report Frequency 20%, Critical Location 15%, Evidence Quality 10%).
  - `backend/agent/orchestrator.py`: Autonomous agent orchestrator (`OBSERVE -> ANALYZE -> REASON -> PLAN -> VALIDATE -> ACT -> ADAPT`) generating 128-bit tracking IDs (`CP-<32 hex>`), rule-based plans, human approval gating, and sandbox dispatch simulation.
  - `backend/services/insights_service.py`: On-demand **CivicPulse AI Insights** via Google Gemini REST API (`x-goog-api-key` header, no key in URL), SQL-aggregated operational summary, TTL response caching, and deterministic local fallback.

---

## Local Setup, Linting, & Testing

```bash
cp .env.example .env
python3 -m venv --system-site-packages backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# Run Backend
backend/.venv/bin/python -m uvicorn backend.main:app --reload --port 8000

# Run Frontend (new terminal)
cd frontend && npm install && npm run dev
```

### Verification Commands
```bash
# Backend lint & tests
backend/.venv/bin/ruff check backend
backend/.venv/bin/python -m pytest backend/tests -v

# Frontend lint, unit tests, & production build
cd frontend && npm run lint && npm test && npm run build
```

---

## Deployment Notes
1. Set `ENVIRONMENT=production`, a strong random 32+ char `JWT_SECRET_KEY`, a strong `ADMIN_PASSWORD` (`>= 12` chars), `SEED_DEMO_DATA=false`, exact `CORS_ORIGINS`, and `TRUSTED_PROXIES` (only if behind a reverse proxy).
2. Note: Rate limiting uses a single-instance in-memory sliding window (`backend/services/rate_limiter.py`); multi-replica deployments should substitute a shared store such as Redis.
