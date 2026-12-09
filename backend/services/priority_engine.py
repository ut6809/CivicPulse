"""Explainable Priority Engine (0-100) using Impact, Urgency, Frequency, Critical Location, Evidence."""

from typing import Any, Dict, List


WEIGHTS = {
    "impact": 0.30,
    "urgency": 0.25,
    "frequency": 0.20,
    "critical_location": 0.15,
    "evidence": 0.10,
}

HIGH_IMPACT_KEYWORDS = {
    "burst": 25,
    "collapsed": 25,
    "sinkhole": 28,
    "cave-in": 28,
    "manhole": 24,
    "exposed wire": 26,
    "live wire": 30,
    "sparking": 24,
    "flood": 22,
    "knee deep": 22,
    "submerged": 22,
    "sewage": 18,
    "contaminated": 24,
    "muddy": 16,
    "blocking traffic": 18,
    "vehicles stalled": 18,
    "hospital": 15,
    "school": 15,
    "major": 14,
    "severe": 16,
    "dangerous": 16,
    "biomedical": 24,
}

URGENCY_KEYWORDS = {
    "immediately": 22,
    "urgent": 22,
    "emergency": 28,
    "accident": 24,
    "skid": 18,
    "gushing": 20,
    "overflowing": 18,
    "continuously": 14,
    "no water": 20,
    "pitch dark": 16,
    "entering": 18,
    "days": 12,
    "risk": 15,
    "hazard": 18,
}

CRITICAL_LOCATION_KEYWORDS = {
    "hospital": 35,
    "clinic": 28,
    "school": 32,
    "college": 25,
    "railway": 26,
    "underpass": 25,
    "highway": 28,
    "junction": 22,
    "chowk": 22,
    "bus stand": 24,
    "market": 22,
    "civic centre": 20,
    "power house": 22,
    "supela": 20,
    "main road": 20,
    "intersection": 20,
}

CATEGORY_BASE_IMPACT = {
    "Water supply": 58,
    "Drainage": 55,
    "Waterlogging": 56,
    "Road damage": 52,
    "Streetlight": 44,
    "Waste": 42,
    "Other": 34,
}

CATEGORY_BASE_URGENCY = {
    "Water supply": 58,
    "Waterlogging": 55,
    "Drainage": 52,
    "Road damage": 48,
    "Streetlight": 42,
    "Waste": 38,
    "Other": 30,
}


def _keyword_boost(text: str, lex: Dict[str, int], max_boost: float = 45.0) -> tuple[float, List[str]]:
    lower = text.lower()
    total = 0.0
    matched: List[str] = []
    for kw, pts in lex.items():
        if kw in lower:
            total += pts
            matched.append(kw)
    return min(max_boost, total), matched


def calculate_priority(
    category: str,
    descriptions: List[str],
    location_labels: List[str],
    has_images: List[bool],
    avg_classification_confidence: float,
) -> Dict[str, Any]:
    """
    Compute transparent 0-100 priority score and detailed breakdown.

    Weights: Impact 30%, Urgency 25%, Report Frequency 20%, Critical Location 15%, Evidence 10%.
    A single credible high-impact report can score HIGH/CRITICAL without needing many duplicates.
    """
    combined_text = " ".join(descriptions)
    combined_loc = " ".join(location_labels) + " " + combined_text
    report_count = max(1, len(descriptions))

    # 1. Impact (0-100)
    base_impact = CATEGORY_BASE_IMPACT.get(category, 40)
    impact_boost, impact_hits = _keyword_boost(combined_text, HIGH_IMPACT_KEYWORDS, max_boost=45.0)
    impact_score = min(100.0, base_impact + impact_boost)

    # 2. Urgency (0-100)
    base_urgency = CATEGORY_BASE_URGENCY.get(category, 38)
    urgency_boost, urgency_hits = _keyword_boost(combined_text, URGENCY_KEYWORDS, max_boost=45.0)
    urgency_score = min(100.0, base_urgency + urgency_boost)

    # 3. Report frequency (0-100) — capped so count never dominates alone
    # 1 report = 25, 2 = 48, 3 = 68, 4 = 82, 5+ = 95
    freq_map = {1: 25.0, 2: 48.0, 3: 68.0, 4: 82.0}
    frequency_score = freq_map.get(report_count, min(100.0, 82.0 + (report_count - 4) * 6.0))

    # 4. Critical location (0-100)
    loc_boost, loc_hits = _keyword_boost(combined_loc, CRITICAL_LOCATION_KEYWORDS, max_boost=60.0)
    critical_location_score = min(100.0, 30.0 + loc_boost)

    # 5. Evidence quality (0-100)
    any_image = any(has_images)
    avg_len = sum(len(d.strip()) for d in descriptions) / report_count
    detail_pts = 35.0 if avg_len >= 90 else (22.0 if avg_len >= 45 else 10.0)
    conf_pts = min(35.0, avg_classification_confidence * 40.0)
    image_pts = 30.0 if any_image else 0.0
    evidence_score = min(100.0, detail_pts + conf_pts + image_pts)

    total_score = round(
        WEIGHTS["impact"] * impact_score
        + WEIGHTS["urgency"] * urgency_score
        + WEIGHTS["frequency"] * frequency_score
        + WEIGHTS["critical_location"] * critical_location_score
        + WEIGHTS["evidence"] * evidence_score,
        2,
    )

    if total_score >= 75.0:
        severity = "CRITICAL"
    elif total_score >= 58.0:
        severity = "HIGH"
    elif total_score >= 40.0:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    breakdown = {
        "total_score": total_score,
        "severity_level": severity,
        "report_count": report_count,
        "factors": {
            "impact": {
                "score": round(impact_score, 1),
                "weight": WEIGHTS["impact"],
                "weighted": round(WEIGHTS["impact"] * impact_score, 2),
                "signals": impact_hits or ["category baseline"],
            },
            "urgency": {
                "score": round(urgency_score, 1),
                "weight": WEIGHTS["urgency"],
                "weighted": round(WEIGHTS["urgency"] * urgency_score, 2),
                "signals": urgency_hits or ["category baseline"],
            },
            "frequency": {
                "score": round(frequency_score, 1),
                "weight": WEIGHTS["frequency"],
                "weighted": round(WEIGHTS["frequency"] * frequency_score, 2),
                "signals": [f"{report_count} corroborating report(s)"],
            },
            "critical_location": {
                "score": round(critical_location_score, 1),
                "weight": WEIGHTS["critical_location"],
                "weighted": round(WEIGHTS["critical_location"] * critical_location_score, 2),
                "signals": loc_hits or ["standard urban zone"],
            },
            "evidence_quality": {
                "score": round(evidence_score, 1),
                "weight": WEIGHTS["evidence"],
                "weighted": round(WEIGHTS["evidence"] * evidence_score, 2),
                "signals": [
                    "photo attached" if any_image else "text report only",
                    f"avg length {int(avg_len)} chars",
                    f"classifier confidence {avg_classification_confidence:.2f}",
                ],
            },
        },
    }
    return breakdown
