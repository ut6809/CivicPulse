# CivicPulse — Evaluation Evidence Matrix

This document maps all six official evaluation criteria and Google services integration directly to implemented code and verified checks.

---

## 01. Code Quality

- **Modular Separation:**
  - `backend/agent/orchestrator.py` isolates each stage (`_observe_report`, `_analyze_report`, `_consolidate_existing_incident`, `_create_new_incident`, `_plan_validate_and_act`, `simulate_municipal_dispatch`).
  - Frontend components and pages separated across `frontend/src/components/`, `layouts/`, `pages/`, and `services/api.js`.
- **Automated Lint & Build Checks:**
  - `backend/.venv/bin/ruff check backend` (`pyproject.toml`): **All checks passed**.
  - `cd frontend && npm run lint` (`frontend/eslint.config.js`): **0 errors, 0 warnings**.
  - `cd frontend && npm run build`: **1603 modules transformed cleanly**.

## 02. Security

- **Leaflet Popup XSS Prevention:** `frontend/src/components/Map.jsx` builds all popup content via `document.createElement` + `.textContent` (`buildPopupContent`), eliminating HTML string interpolation. Verified by `frontend/src/MapPopup.test.jsx`.
- **Trusted Proxy Rate Limiting:** `backend/services/rate_limiter.py` (`extract_client_ip`) ignores `X-Forwarded-For` unless `request.client.host` matches `TRUSTED_PROXIES` (`backend/config.py`). Verified by `test_trusted_proxy_ip_resolution` and `test_rate_limits_on_login_report_and_tracking`.
- **Gemini Key Header Auth:** `backend/services/insights_service.py` sends `GEMINI_API_KEY` strictly in the `x-goog-api-key` HTTP header (never in URLs) and redacts keys from error/log messages. Verified by `test_gemini_api_key_sent_in_header_not_url`.
- **Demo Isolation & Production Safeguards:** Separate `civicpulse_demo.db` for `demo_evaluator` (`scope="demo"`), opt-in seeding (`SEED_DEMO_DATA=false`), and fail-fast `Settings.validate_production_security()`. Verified by `test_demo_isolation_and_least_privilege` and `test_production_startup_safeguards`.
- **Public Tracking Privacy & Image Re-encoding:** 128-bit `CP-<32 hex>` tracking IDs, minimal `PublicTrackOut` schema omitting internal logs/raw coordinates, Pillow image re-encoding stripping metadata chunks, and security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`). Verified by `test_tracking_id_128bit_and_privacy_minimal_response` and `test_security_headers_and_image_upload_strips_metadata`.

## 03. Efficiency

- **SQL Aggregations & Bounded Queries:** `get_dashboard_stats` (`backend/api/routes_admin.py`) and `InsightsService._build_compact_summary` (`backend/services/insights_service.py`) use SQL `COUNT`, `AVG`, and `GROUP BY` queries; hotspot clustering reads scalar columns bounded to `limit(500)`.
- **Correlation Pre-Filtering & Indexes:** `evaluate_report_correlations` (`backend/services/incident_engine.py`) filters by lat/lng bounding box, temporal window, and compatible categories in SQL (`limit(200)`) before Python cosine similarity, backed by composite indexes in `backend/models/tables.py`.
- **Pagination:** Implemented across `/api/admin/incidents`, `/api/admin/reports`, `/api/admin/approvals`, `/api/admin/activity`, and `/api/admin/map`. Verified by `test_pagination_on_admin_lists_and_map`.

## 04. Testing

- **Backend (`backend/.venv/bin/python -m pytest backend/tests -v`):** **22 passed** (`test_ml_services.py` + `test_agent_and_api.py`), verified 2026-12-09.
- **Frontend (`cd frontend && CI=true npm test`):** **8 passed** across `MapPopup.test.jsx` and `App.test.jsx`.

## 05. Accessibility

- **Keyboard-Operable Workflows & Map Alternative:** `ReportPage.jsx` provides Area Quick Select, street address, keyboard coordinate inputs with `Apply Coordinates to Map Pin`, `aria-describedby`, `aria-invalid`, and `aria-live="polite"`. `AdminMapPage.jsx` pairs the map with a keyboard-selectable coordinates table (`Select` button per row) and `aria-live="polite"` announcements.
- **Announcements, Contrast, & Landmarks:** Skip link, semantic landmarks, `h1 -> h2 -> h3` hierarchy, non-color badges (`StatusBadge.jsx`), and `aria-live="polite"` status regions on approvals, insights, tracking, and incident details.

## 06. Problem Alignment & Google Services

- **Full 7-Stage Audit & Simulation Gate:** `AdminIncidentsPage.jsx` renders the full `OBSERVE → ANALYZE → REASON → PLAN → VALIDATE → ACT → ADAPT` audit trail, priority factors, evidence tokens, plan revision history, and `Simulate Municipal Dispatch (Sandbox Only)` gated strictly on human `APPROVED` status (`409` before approval). Verified by `test_end_to_end_demo_walkthrough_and_simulated_dispatch_gate`.
- **Google Gemini Insights:** Uses `x-goog-api-key` header, compact SQL-aggregated city summary, TTL cache, JSON validation, and deterministic fallback on quota exhaustion/errors. Verified by `test_gemini_api_key_sent_in_header_not_url` and `test_gemini_quota_exhaustion_graceful_fallback`.
