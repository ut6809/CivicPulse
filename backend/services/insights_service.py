"""CivicPulse AI Insights service using Gemini API securely via header auth and SQL aggregations."""

from datetime import datetime, timedelta, timezone
import json
import logging
import threading
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.tables import Approval, Incident, Report

logger = logging.getLogger(__name__)


class InsightsService:
    """Generates city-level executive insights with response caching and quota-safe fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cached_payload: Optional[Dict[str, Any]] = None
        self._cached_signature: Optional[str] = None
        self._cached_until: Optional[datetime] = None

    def clear_cache(self) -> None:
        with self._lock:
            self._cached_payload = None
            self._cached_signature = None
            self._cached_until = None

    def _build_compact_summary(self, db: Session) -> Dict[str, Any]:
        """Aggregate anonymized operational metrics via SQL queries (no unbounded full-table loads)."""
        total_reports = int(db.query(func.count(Report.id)).scalar() or 0)
        total_incidents = int(db.query(func.count(Incident.id)).scalar() or 0)
        pending_approvals = int(
            db.query(func.count(Approval.id))
            .filter(Approval.status == "PENDING")
            .scalar()
            or 0
        )

        by_category = {
            cat: int(cnt)
            for cat, cnt in db.query(Incident.category, func.count(Incident.id))
            .group_by(Incident.category)
            .all()
        }
        by_area = {
            area: int(cnt)
            for area, cnt in db.query(Incident.area_name, func.count(Incident.id))
            .group_by(Incident.area_name)
            .all()
        }
        by_severity = {
            sev: int(cnt)
            for sev, cnt in db.query(Incident.severity_level, func.count(Incident.id))
            .group_by(Incident.severity_level)
            .all()
        }

        top_rows = (
            db.query(
                Incident.incident_code,
                Incident.category,
                Incident.area_name,
                Incident.priority_score,
                Incident.severity_level,
                Incident.report_count,
            )
            .order_by(Incident.priority_score.desc(), Incident.id.desc())
            .limit(4)
            .all()
        )

        return {
            "city": "Bhilai, Chhattisgarh, India",
            "total_reports": total_reports,
            "total_incidents": total_incidents,
            "pending_approvals": pending_approvals,
            "by_category": by_category,
            "by_area": by_area,
            "by_severity": by_severity,
            "top_incidents": [
                {
                    "code": r.incident_code,
                    "category": r.category,
                    "area": r.area_name,
                    "priority": r.priority_score,
                    "severity": r.severity_level,
                    "reports": r.report_count,
                }
                for r in top_rows
            ],
        }

    def _local_fallback_insights(
        self, summary: Dict[str, Any], notice: Optional[str] = None
    ) -> Dict[str, Any]:
        """Deterministic analytics fallback when Gemini key is absent, errored, or quota-exhausted."""
        total_inc = summary["total_incidents"]
        total_rep = summary["total_reports"]
        pending = summary["pending_approvals"]
        by_cat = summary["by_category"]
        by_area = summary["by_area"]
        top = summary["top_incidents"]

        top_cat = max(by_cat.items(), key=lambda x: x[1])[0] if by_cat else "Civic Infrastructure"
        top_area = max(by_area.items(), key=lambda x: x[1])[0] if by_area else "Bhilai"
        highest = top[0] if top else None

        overview = (
            f"CivicPulse has consolidated {total_rep} citizen report(s) into "
            f"{total_inc} active incident cluster(s), with {pending} response plan(s) awaiting admin approval."
        )

        observations: List[str] = [
            f"'{top_cat}' is currently the most frequent incident category ({by_cat.get(top_cat, 0)} incident(s)).",
            f"{top_area} shows the highest localized concentration ({by_area.get(top_area, 0)} incident(s)).",
        ]
        if highest:
            observations.append(
                f"Highest-priority case is {highest['code']} ({highest['category']} in {highest['area']}) "
                f"at priority {highest['priority']}/100 ({highest['severity']})."
            )
        else:
            observations.append("No active incidents are currently queued in the system.")

        focus_areas = [
            f"Prioritize review of the {pending} pending response plan approval(s) to unblock departmental action.",
            f"Conduct proactive preventive inspection in {top_area} focusing on {top_cat} infrastructure.",
        ]

        return {
            "source": "local_fallback",
            "generated_at": datetime.now(timezone.utc),
            "cached": False,
            "situation_overview": overview,
            "key_observations": observations[:3],
            "suggested_focus_areas": focus_areas[:2],
            "notice": notice,
        }

    def _call_gemini(self, summary: Dict[str, Any], api_key: str, model: str) -> Dict[str, Any]:
        """Call Gemini REST API with API key sent strictly in the x-goog-api-key header."""
        prompt = (
            "You are an urban civic operations analyst for municipal administration. "
            "Given ONLY this aggregated operational JSON summary (no personal data), respond with valid JSON containing exactly:\n"
            "{\n"
            '  "situation_overview": "one concise 2-sentence overview",\n'
            '  "key_observations": ["obs 1", "obs 2", "obs 3"],\n'
            '  "suggested_focus_areas": ["focus 1", "focus 2"]\n'
            "}\n\n"
            f"Operational Summary:\n{json.dumps(summary)}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 450,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(url, headers=headers, json=body)
            if resp.status_code == 429:
                raise RuntimeError("Gemini API quota exhausted (HTTP 429).")
            if resp.status_code >= 400:
                raise RuntimeError(f"Gemini API returned HTTP {resp.status_code}.")
            data = resp.json()

        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini returned empty candidates list.")
        text = candidates[0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)

        overview = str(parsed.get("situation_overview", "")).strip()
        observations = [str(x).strip() for x in (parsed.get("key_observations") or []) if str(x).strip()]
        focus_areas = [str(x).strip() for x in (parsed.get("suggested_focus_areas") or []) if str(x).strip()]

        if not overview or len(observations) < 3 or len(focus_areas) < 2:
            raise ValueError("Gemini JSON output failed structure validation.")

        return {
            "source": "gemini",
            "generated_at": datetime.now(timezone.utc),
            "cached": False,
            "situation_overview": overview,
            "key_observations": observations[:3],
            "suggested_focus_areas": focus_areas[:2],
            "notice": None,
        }

    def generate_insights(self, db: Session, force_refresh: bool = False) -> Dict[str, Any]:
        """Generate or return cached CivicPulse AI Insights with graceful fallback."""
        settings = get_settings()
        summary = self._build_compact_summary(db)
        signature = json.dumps(summary, sort_keys=True)
        now = datetime.now(timezone.utc)

        with self._lock:
            if (
                not force_refresh
                and self._cached_payload is not None
                and self._cached_signature == signature
                and self._cached_until is not None
                and now < self._cached_until
            ):
                cached = dict(self._cached_payload)
                cached["cached"] = True
                return cached

        api_key = settings.gemini_api_key.strip()
        if not api_key:
            result = self._local_fallback_insights(
                summary,
                notice="GEMINI_API_KEY not configured; serving deterministic local analytics fallback.",
            )
        else:
            try:
                result = self._call_gemini(summary, api_key, settings.gemini_model)
            except Exception as exc:
                safe_reason = str(exc).replace(api_key, "[REDACTED]") if api_key else str(exc)
                logger.warning("Gemini API unavailable (%s); using local fallback.", safe_reason)
                result = self._local_fallback_insights(
                    summary,
                    notice=f"Gemini unavailable ({safe_reason}); serving deterministic local analytics fallback.",
                )

        with self._lock:
            self._cached_payload = dict(result)
            self._cached_signature = signature
            self._cached_until = now + timedelta(seconds=settings.gemini_cache_ttl_seconds)

        return result


_insights_service = InsightsService()


def get_insights_service() -> InsightsService:
    return _insights_service
