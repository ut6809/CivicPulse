"""Integration, auth, demo isolation, production safeguards, privacy, rate limit, and pagination tests."""

from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import re
from types import SimpleNamespace

from PIL import Image, PngImagePlugin
import pytest

from backend.config import Settings, UPLOADS_DIR, get_settings
from backend.data.seed_bhilai import seed_bhilai_demo_data
from backend.models.tables import AgentAction, Incident, Relationship, Report
from backend.services.insights_service import get_insights_service
from backend.services.rate_limiter import extract_client_ip, get_rate_limiter


def _login_admin(client) -> str:
    settings = get_settings()
    resp = client.post(
        "/api/auth/login",
        json={
            "username": settings.admin_username,
            "password": settings.admin_password,
        },
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_auth_protection_and_login(client):
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.get("/api/admin/incidents").status_code == 401
    assert client.get("/api/admin/approvals").status_code == 401

    bad = client.post(
        "/api/auth/login",
        json={"username": "admin@civicpulse.local", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    token = _login_admin(client)
    ok = client.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200


def test_tracking_id_128bit_and_privacy_minimal_response(client):
    resp = client.post(
        "/api/reports",
        data={
            "description": "Blocked roadside drain overflowing with foul black sewage near Supela Market",
            "location_label": "Supela Market, Bhilai",
            "latitude": "21.2094",
            "longitude": "81.3440",
            "citizen_category": "Drainage",
        },
    )
    assert resp.status_code == 201
    tracking_id = resp.json()["tracking_id"]

    # Must be CP- followed by 32 hex chars (128 bits of randomness)
    assert re.fullmatch(r"CP-[0-9A-F]{32}", tracking_id)

    track = client.get(f"/api/reports/{tracking_id}")
    assert track.status_code == 200
    body = track.json()
    assert body["tracking_id"] == tracking_id
    assert body["category"] == "Drainage"
    assert body["department"] == "Drainage Department"
    # Public response must NOT leak internal agent logs, approvals, or raw coordinates
    for sensitive_key in (
        "agent_actions",
        "approvals",
        "tasks",
        "latitude",
        "longitude",
        "embedding_vector",
        "classification_details",
        "decision_explanation",
    ):
        assert sensitive_key not in body


def test_end_to_end_report_incident_plan_approval_and_adaptation(client):
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    r1 = client.post(
        "/api/reports",
        data={
            "description": "Blocked roadside drain overflowing with foul black sewage near Supela Market",
            "location_label": "Supela Market, Bhilai",
            "latitude": "21.2094",
            "longitude": "81.3440",
            "citizen_category": "Drainage",
        },
    )
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["correlation_outcome"] == "NEW_INCIDENT"
    assert d1["department"] == "Drainage Department"

    r2 = client.post(
        "/api/reports",
        data={
            "description": "Choked stormwater drain spilling black sewage water on Supela Market lane",
            "location_label": "Supela Market Lane, Bhilai",
            "latitude": "21.2097",
            "longitude": "81.3443",
            "citizen_category": "Drainage",
        },
    )
    assert r2.status_code == 201
    d2 = r2.json()
    assert d2["incident_id"] == d1["incident_id"]
    assert d2["correlation_outcome"] in {"DUPLICATE_OF", "RELATED_TO"}

    inc_detail = client.get(f"/api/admin/incidents/{d1['incident_id']}", headers=headers).json()
    assert inc_detail["report_count"] == 2
    assert inc_detail["plan_version"] == 2
    assert len(inc_detail["plan_history"]) == 1
    assert any(a["phase"] == "ADAPT" for a in inc_detail["agent_actions"])
    assert len(inc_detail["relationships"]) == 1

    # Nearby unrelated streetlight report must NOT modify existing drainage incident
    r3 = client.post(
        "/api/reports",
        data={
            "description": "Multiple LED street lamps not glowing leaving Supela lane pitch dark at night",
            "location_label": "Supela Market Corner, Bhilai",
            "latitude": "21.2096",
            "longitude": "81.3442",
            "citizen_category": "Streetlight",
        },
    )
    assert r3.status_code == 201
    d3 = r3.json()
    assert d3["correlation_outcome"] == "NEW_INCIDENT"
    assert d3["incident_id"] != d1["incident_id"]

    inc_after = client.get(f"/api/admin/incidents/{d1['incident_id']}", headers=headers).json()
    assert inc_after["report_count"] == 2

    approvals = client.get("/api/admin/approvals?status=PENDING", headers=headers).json()["items"]
    target_ap = next(a for a in approvals if a["incident_id"] == d1["incident_id"])
    dec = client.post(
        f"/api/admin/approvals/{target_ap['id']}/decision",
        headers=headers,
        json={"decision": "APPROVED", "notes": "Verified sewage overflow; cleared for scheduling."},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "APPROVED"

    inc_approved = client.get(f"/api/admin/incidents/{d1['incident_id']}", headers=headers).json()
    assert inc_approved["status"] == "APPROVED"

    recent_reports = client.get("/api/admin/reports", headers=headers).json()["items"]
    assert len(recent_reports) == 3
    assert recent_reports[0]["tracking_id"] == d3["tracking_id"]


def test_demo_isolation_and_least_privilege(client, db_session, demo_db_session):
    # Primary DB starts completely clean (zero synthetic reports)
    assert db_session.query(Report).count() == 0

    demo_resp = client.post("/api/auth/demo-login")
    assert demo_resp.status_code == 200
    demo_data = demo_resp.json()
    assert demo_data["role"] == "demo_evaluator"
    assert demo_data["scope"] == "demo"

    demo_headers = {"Authorization": f"Bearer {demo_data['access_token']}"}
    dash = client.get("/api/admin/dashboard", headers=demo_headers)
    assert dash.status_code == 200
    assert dash.json()["total_reports"] == 13
    assert dash.json()["total_incidents"] <= 9

    # Demo sandbox insights stay on local fallback to protect live Gemini quota
    insights = client.post("/api/admin/insights/generate", headers=demo_headers).json()
    assert insights["source"] == "local_fallback"

    # Primary/live DB remains completely untouched by demo login & seeding!
    assert db_session.query(Report).count() == 0
    assert demo_db_session.query(Report).count() == 13


def test_production_startup_safeguards():
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="dev-only-change-in-production-civicpulse-secret-key-32bytes",
            ADMIN_PASSWORD="StrongUniqueProdPassword!2026",
            SEED_DEMO_DATA=False,
        ).validate_production_security()

    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-key-over-32-chars",
            ADMIN_PASSWORD="admin123",
            SEED_DEMO_DATA=False,
        ).validate_production_security()

    with pytest.raises(RuntimeError, match="SEED_DEMO_DATA"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET_KEY="a-very-strong-production-secret-key-over-32-chars",
            ADMIN_PASSWORD="StrongUniqueProdPassword!2026",
            SEED_DEMO_DATA=True,
        ).validate_production_security()

    # Valid production config succeeds
    Settings(
        ENVIRONMENT="production",
        JWT_SECRET_KEY="a-very-strong-production-secret-key-over-32-chars",
        ADMIN_PASSWORD="StrongUniqueProdPassword!2026",
        SEED_DEMO_DATA=False,
    ).validate_production_security()


def test_rate_limits_on_login_report_and_tracking(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "rate_limit_login_max", 2)
    monkeypatch.setattr(settings, "rate_limit_report_max", 2)
    monkeypatch.setattr(settings, "rate_limit_track_max", 2)
    get_rate_limiter().reset()

    # Login rate limit
    for _ in range(2):
        assert client.post("/api/auth/login", json={"username": "x@y", "password": "wrongpass"}).status_code == 401
    blocked_login = client.post("/api/auth/login", json={"username": "x@y", "password": "wrongpass"})
    assert blocked_login.status_code == 429
    assert "Retry-After" in blocked_login.headers

    # Report submission rate limit
    payload = {
        "description": "Deep pothole near Civic Centre main crossing road",
        "location_label": "Civic Centre, Bhilai",
        "latitude": "21.1865",
        "longitude": "81.3488",
    }
    r1 = client.post("/api/reports", data=payload)
    assert r1.status_code == 201
    tracking_id = r1.json()["tracking_id"]
    assert client.post("/api/reports", data=payload).status_code == 201
    assert client.post("/api/reports", data=payload).status_code == 429

    # Tracking lookup rate limit
    assert client.get(f"/api/reports/{tracking_id}").status_code == 200
    assert client.get(f"/api/reports/{tracking_id}").status_code == 200
    assert client.get(f"/api/reports/{tracking_id}").status_code == 429


def test_pagination_on_admin_lists_and_map(client, db_session):
    seed_bhilai_demo_data(db_session)
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    inc_p1 = client.get("/api/admin/incidents?page=1&page_size=4", headers=headers).json()
    inc_p2 = client.get("/api/admin/incidents?page=2&page_size=4", headers=headers).json()
    assert len(inc_p1["items"]) == 4
    assert len(inc_p2["items"]) == 4
    assert inc_p1["pagination"]["total"] == 9
    assert inc_p1["pagination"]["total_pages"] == 3
    assert inc_p1["items"][0]["id"] != inc_p2["items"][0]["id"]

    rep_p1 = client.get("/api/admin/reports?page=1&page_size=5", headers=headers).json()
    assert len(rep_p1["items"]) == 5
    assert rep_p1["pagination"]["total"] == 13
    assert rep_p1["pagination"]["total_pages"] == 3

    map_p1 = client.get("/api/admin/map?page=1&page_size=3", headers=headers).json()
    assert len(map_p1["incidents"]) == 3
    assert map_p1["pagination"]["total"] == 9
    assert map_p1["pagination"]["total_pages"] == 3

    ap_p1 = client.get("/api/admin/approvals?page=1&page_size=5", headers=headers).json()
    assert len(ap_p1["items"]) == 5
    assert ap_p1["pagination"]["total"] >= 9

    act_p1 = client.get("/api/admin/activity?page=1&page_size=6", headers=headers).json()
    assert len(act_p1["items"]) == 6
    assert act_p1["pagination"]["total"] > 20


def test_file_upload_validation(client):
    bad_upload = client.post(
        "/api/reports",
        data={
            "description": "Deep pothole near Civic Centre main crossing road",
            "location_label": "Civic Centre, Bhilai",
            "latitude": "21.1865",
            "longitude": "81.3488",
        },
        files={"image": ("payload.txt", io.BytesIO(b"not an image"), "text/plain")},
    )
    assert bad_upload.status_code == 400


def test_bhilai_seed_dataset_pipeline(db_session):
    count = seed_bhilai_demo_data(db_session)
    assert count == 13

    reports = db_session.query(Report).all()
    incidents = db_session.query(Incident).all()
    rels = db_session.query(Relationship).all()
    actions = db_session.query(AgentAction).all()

    assert len(reports) == 13
    assert all(r.is_demo_data for r in reports)
    assert len(incidents) <= 9
    assert len(rels) >= 4
    assert any(a.phase == "ADAPT" for a in actions)

    sec6 = db_session.query(Incident).filter(Incident.area_name == "Sector 6").first()
    assert sec6 is not None
    assert sec6.report_count == 1
    assert sec6.severity_level in {"HIGH", "CRITICAL"}
    assert sec6.priority_score >= 65.0

    supela_drain = (
        db_session.query(Incident)
        .filter(Incident.area_name == "Supela", Incident.category == "Drainage")
        .first()
    )
    supela_waste = (
        db_session.query(Incident)
        .filter(Incident.area_name == "Supela", Incident.category == "Waste")
        .first()
    )
    assert supela_drain is not None and supela_drain.report_count == 3
    assert supela_waste is not None and supela_waste.report_count == 1


def test_gemini_quota_exhaustion_graceful_fallback(client, db_session, monkeypatch):
    seed_bhilai_demo_data(db_session)
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-test-key")
    service = get_insights_service()
    service.clear_cache()

    def _raise_quota(*_args, **_kwargs):
        raise RuntimeError("Gemini API quota exhausted (HTTP 429).")

    monkeypatch.setattr(service, "_call_gemini", _raise_quota)

    resp = client.post("/api/admin/insights/generate?force_refresh=true", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["source"] == "local_fallback"
    assert len(data["key_observations"]) == 3
    assert len(data["suggested_focus_areas"]) == 2
    assert "quota exhausted" in (data["notice"] or "").lower()


def test_trusted_proxy_ip_resolution(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "trusted_proxies_raw", "10.0.0.0/8,127.0.0.1")

    untrusted_req = SimpleNamespace(
        client=SimpleNamespace(host="203.0.113.50"),
        headers={"x-forwarded-for": "198.51.100.77"},
    )
    assert extract_client_ip(untrusted_req) == "203.0.113.50"

    trusted_req = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={"x-forwarded-for": "198.51.100.77, 10.1.2.3"},
    )
    assert extract_client_ip(trusted_req) == "198.51.100.77"


def test_gemini_api_key_sent_in_header_not_url(client, db_session, monkeypatch):
    seed_bhilai_demo_data(db_session)
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    settings = get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "secret-header-only-key")
    service = get_insights_service()
    service.clear_cache()

    captured = {}

    class _FakeResponse:
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"situation_overview": "City clusters active.", "key_observations": ["Obs 1", "Obs 2", "Obs 3"], "suggested_focus_areas": ["Focus 1", "Focus 2"]}'
                                }
                            ]
                        }
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers or {}
            return _FakeResponse()

    import backend.services.insights_service as insights_mod

    monkeypatch.setattr(insights_mod.httpx, "Client", _FakeClient)

    r1 = client.post("/api/admin/insights/generate", headers=headers)
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["source"] == "gemini"
    assert d1["cached"] is False
    assert "secret-header-only-key" not in captured["url"]
    assert captured["headers"].get("x-goog-api-key") == "secret-header-only-key"

    # Second call uses TTL cache
    r2 = client.post("/api/admin/insights/generate", headers=headers)
    assert r2.status_code == 200
    assert r2.json()["cached"] is True


def test_security_headers_and_image_upload_strips_metadata(client):
    buf = io.BytesIO()
    img = Image.new("RGB", (24, 24), color=(20, 90, 180))
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Comment", "SENSITIVE_GPS_EXIF_PAYLOAD")
    img.save(buf, format="PNG", pnginfo=meta)
    buf.seek(0)

    resp = client.post(
        "/api/reports",
        data={
            "description": "Blocked drain with photo evidence near Civic Centre market",
            "location_label": "Civic Centre, Bhilai",
            "latitude": "21.1865",
            "longitude": "81.3488",
        },
        files={"image": ("evidence.png", buf, "image/png")},
    )
    assert resp.status_code == 201
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"

    # Verify uploaded file on disk was re-encoded without the text metadata chunk
    uploaded_files = sorted(
        (p for p in Path(UPLOADS_DIR).glob("*.png")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    assert uploaded_files
    saved_bytes = uploaded_files[0].read_bytes()
    assert b"SENSITIVE_GPS_EXIF_PAYLOAD" not in saved_bytes
    uploaded_files[0].unlink(missing_ok=True)


def test_end_to_end_demo_walkthrough_and_simulated_dispatch_gate(client, db_session):
    # 1. Start isolated demo session
    demo_login = client.post("/api/auth/demo-login")
    assert demo_login.status_code == 200
    demo_headers = {"Authorization": f"Bearer {demo_login.json()['access_token']}"}

    # 2. Submit new corroborating drainage report into isolated demo DB
    new_rep = client.post(
        "/api/demo/reports",
        data={
            "description": "Choked roadside drain overflowing with foul sewage at Supela Sabzi Market",
            "location_label": "Supela Sabzi Market, Bhilai",
            "latitude": "21.2095",
            "longitude": "81.3441",
            "citizen_category": "Drainage",
        },
    )
    assert new_rep.status_code == 201
    rep_data = new_rep.json()
    inc_id = rep_data["incident_id"]
    assert rep_data["correlation_outcome"] in {"DUPLICATE_OF", "RELATED_TO"}

    # 3. Verify ADAPT occurred and dispatch simulation is blocked before human approval
    detail_before = client.get(f"/api/admin/incidents/{inc_id}", headers=demo_headers).json()
    assert detail_before["plan_version"] >= 2
    assert any(a["phase"] == "ADAPT" for a in detail_before["agent_actions"])

    sim_blocked = client.post(
        f"/api/admin/incidents/{inc_id}/simulate-dispatch",
        headers=demo_headers,
    )
    assert sim_blocked.status_code == 409

    # 4. Approve pending plan in demo DB, then trigger clearly labeled sandbox dispatch simulation
    approvals = client.get("/api/admin/approvals?status=PENDING", headers=demo_headers).json()["items"]
    ap = next(a for a in approvals if a["incident_id"] == inc_id)
    dec = client.post(
        f"/api/admin/approvals/{ap['id']}/decision",
        headers=demo_headers,
        json={"decision": "APPROVED", "notes": "Approved for sandbox dispatch simulation."},
    )
    assert dec.status_code == 200

    sim_ok = client.post(
        f"/api/admin/incidents/{inc_id}/simulate-dispatch",
        headers=demo_headers,
    )
    assert sim_ok.status_code == 200
    sim_body = sim_ok.json()
    assert sim_body["simulation_only"] is True
    assert sim_body["status"] == "SIMULATED_DISPATCH"
    assert "No real municipal workers were dispatched" in sim_body["message"]

    # 5. Live/production DB remained untouched throughout demo walkthrough
    assert db_session.query(Report).count() == 0


def test_temporal_window_prevents_stale_merge(db_session):
    from backend.agent.orchestrator import get_autonomous_agent

    agent = get_autonomous_agent()
    now = datetime.now(timezone.utc)
    r1 = agent.process_report(
        db=db_session,
        description="Blocked roadside drain overflowing with sewage near Supela Market",
        location_label="Supela Market, Bhilai",
        latitude=21.2094,
        longitude=81.3440,
        citizen_category="Drainage",
        submitted_at=now - timedelta(hours=96),
    )
    r2 = agent.process_report(
        db=db_session,
        description="Blocked roadside drain overflowing with sewage near Supela Market",
        location_label="Supela Market, Bhilai",
        latitude=21.2094,
        longitude=81.3440,
        citizen_category="Drainage",
        submitted_at=now,
    )
    db_session.commit()
    assert r2["correlation_outcome"] == "NEW_INCIDENT"
    assert r2["incident_id"] != r1["incident_id"]


def test_admin_reject_approval_and_conflict_on_redecision(client):
    token = _login_admin(client)
    headers = {"Authorization": f"Bearer {token}"}

    rep = client.post(
        "/api/reports",
        data={
            "description": "Deep pothole near Civic Centre crossing causing traffic hazard",
            "location_label": "Civic Centre, Bhilai",
            "latitude": "21.1865",
            "longitude": "81.3488",
        },
    ).json()
    inc_id = rep["incident_id"]

    approvals = client.get("/api/admin/approvals?status=PENDING", headers=headers).json()["items"]
    ap = next(a for a in approvals if a["incident_id"] == inc_id)

    rej = client.post(
        f"/api/admin/approvals/{ap['id']}/decision",
        headers=headers,
        json={"decision": "REJECTED", "notes": "Needs field photo verification first."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    detail = client.get(f"/api/admin/incidents/{inc_id}", headers=headers).json()
    assert detail["status"] == "OPEN"
    assert all(t["status"] in {"CANCELLED", "READY"} for t in detail["tasks"])

    # Second decision on already-decided approval must return 409 Conflict
    dup = client.post(
        f"/api/admin/approvals/{ap['id']}/decision",
        headers=headers,
        json={"decision": "APPROVED"},
    )
    assert dup.status_code == 409


def test_auth_me_invalid_jwt_and_not_found_handlers(client):
    token = _login_admin(client)
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"

    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
    assert client.get("/api/reports/CP-DOESNOTEXIST").status_code == 404
    assert client.get("/api/admin/incidents/999999", headers={"Authorization": f"Bearer {token}"}).status_code == 404
    assert (
        client.post(
            "/api/admin/approvals/999999/decision",
            headers={"Authorization": f"Bearer {token}"},
            json={"decision": "APPROVED"},
        ).status_code
        == 404
    )
