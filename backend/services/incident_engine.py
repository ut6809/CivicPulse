"""Incident correlation & relationship engine combining semantic, geo, temporal, and category evidence with NetworkX."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
from sqlalchemy.orm import Session, joinedload

from backend.config import get_settings
from backend.models.tables import Incident, Relationship, Report
from backend.services.geospatial_service import (
    geographic_similarity_score,
    haversine_distance_meters,
    within_geo_candidate_radius,
)
from backend.services.similarity_service import EmbeddingService
from backend.services.temporal_service import (
    compute_time_delta_hours,
    temporal_similarity_score,
)


COMPATIBLE_CATEGORY_PAIRS = {
    frozenset({"Drainage", "Waterlogging"}),
}


@dataclass
class CorrelationCandidate:
    target_report: Report
    incident: Incident
    relationship_type: str  # DUPLICATE_OF, RELATED_TO, NEW_INCIDENT
    combined_score: float
    semantic_score: float
    geographic_score: float
    temporal_score: float
    distance_meters: float
    time_delta_hours: float
    category_match: bool
    explanation: str


def categories_compatible(cat_a: str, cat_b: str) -> Tuple[bool, bool]:
    """Return (exact_match, compatible_for_relation)."""
    if cat_a == cat_b:
        return True, True
    if frozenset({cat_a, cat_b}) in COMPATIBLE_CATEGORY_PAIRS:
        return False, True
    return False, False


def evaluate_report_correlations(
    db: Session,
    description: str,
    embedding: List[float],
    predicted_category: str,
    latitude: float,
    longitude: float,
    submitted_at: datetime,
    exclude_report_id: Optional[int] = None,
) -> Tuple[str, Optional[CorrelationCandidate], List[Dict[str, Any]]]:
    """
    Evaluate an incoming report against existing reports that belong to non-resolved incidents.

    Never merges solely on text similarity or solely on geographic proximity.
    Applies candidate scoring:
        S = 0.45 * Semantic + 0.30 * Geographic + 0.25 * Temporal
    """
    settings = get_settings()
    geo_radius = settings.geo_radius_meters
    temp_window = settings.temporal_window_hours

    # Narrow candidates in SQL before computing cosine similarity in Python:
    # 1) Bounding box corresponding to max candidate radius (geo_radius * 2.5)
    max_radius_m = geo_radius * 2.5
    lat_delta = max_radius_m / 111_000.0
    cos_lat = max(0.1, math.cos(math.radians(latitude)))
    lng_delta = max_radius_m / (111_000.0 * cos_lat)

    # 2) Temporal window bounds (normalize naive/aware UTC)
    ref_ts = (
        submitted_at.replace(tzinfo=timezone.utc)
        if submitted_at.tzinfo is None
        else submitted_at.astimezone(timezone.utc)
    )
    window_delta = timedelta(hours=temp_window)
    min_ts = ref_ts - window_delta
    max_ts = ref_ts + window_delta

    # 3) Compatible categories filter
    compatible_cats = {predicted_category}
    for pair in COMPATIBLE_CATEGORY_PAIRS:
        if predicted_category in pair:
            compatible_cats.update(pair)

    query = (
        db.query(Report)
        .options(joinedload(Report.incident))
        .join(Incident, Report.incident_id == Incident.id)
        .filter(
            Incident.status != "RESOLVED",
            Report.latitude >= latitude - lat_delta,
            Report.latitude <= latitude + lat_delta,
            Report.longitude >= longitude - lng_delta,
            Report.longitude <= longitude + lng_delta,
            Report.submitted_at >= min_ts,
            Report.submitted_at <= max_ts,
            Report.predicted_category.in_(list(compatible_cats)),
        )
    )
    if exclude_report_id is not None:
        query = query.filter(Report.id != exclude_report_id)

    existing_reports = query.order_by(Report.submitted_at.desc()).limit(200).all()

    candidates: List[CorrelationCandidate] = []
    rejected_diagnostics: List[Dict[str, Any]] = []

    for candidate in existing_reports:
        if exclude_report_id is not None and candidate.id == exclude_report_id:
            continue
        if candidate.incident is None:
            continue

        distance_m = haversine_distance_meters(
            latitude, longitude, candidate.latitude, candidate.longitude
        )
        # Fast geographic candidate filter
        if not within_geo_candidate_radius(distance_m, geo_radius, multiplier=2.5):
            continue

        time_delta_h = compute_time_delta_hours(submitted_at, candidate.submitted_at)
        if time_delta_h > temp_window:
            rejected_diagnostics.append(
                {
                    "candidate_report_id": candidate.id,
                    "reason": f"Outside temporal window ({time_delta_h:.1f}h > {temp_window:.1f}h)",
                }
            )
            continue

        exact_cat, compatible_cat = categories_compatible(
            predicted_category, candidate.predicted_category
        )
        if not compatible_cat:
            rejected_diagnostics.append(
                {
                    "candidate_report_id": candidate.id,
                    "distance_meters": round(distance_m, 1),
                    "reason": (
                        f"Category mismatch ('{predicted_category}' vs '{candidate.predicted_category}' "
                        f"at {distance_m:.1f}m): proximity alone cannot merge unrelated complaints."
                    ),
                }
            )
            continue

        semantic_score = EmbeddingService.cosine_similarity(
            embedding, candidate.embedding_vector
        )
        geo_score = geographic_similarity_score(distance_m, geo_radius)
        temp_score = temporal_similarity_score(time_delta_h, temp_window)

        combined = round(
            settings.weight_semantic * semantic_score
            + settings.weight_geographic * geo_score
            + settings.weight_temporal * temp_score,
            4,
        )

        # Require multi-factor alignment (never merge on text alone or geo alone)
        if (
            exact_cat
            and distance_m <= geo_radius
            and semantic_score >= 0.68
            and combined >= 0.72
        ):
            rel_type = "DUPLICATE_OF"
            explanation = (
                f"Consolidated as DUPLICATE_OF report {candidate.tracking_id} "
                f"(S={combined:.2f}: semantic={semantic_score:.2f}, geo={geo_score:.2f} at {distance_m:.1f}m, "
                f"temporal={temp_score:.2f} at {time_delta_h:.1f}h; category '{predicted_category}' matched)."
            )
        elif (
            compatible_cat
            and distance_m <= geo_radius * 2.0
            and semantic_score >= 0.45
            and combined >= 0.56
        ):
            rel_type = "RELATED_TO"
            explanation = (
                f"Linked as RELATED_TO report {candidate.tracking_id} "
                f"(S={combined:.2f}: semantic={semantic_score:.2f}, geo={geo_score:.2f} at {distance_m:.1f}m, "
                f"temporal={temp_score:.2f} at {time_delta_h:.1f}h)."
            )
        else:
            rejected_diagnostics.append(
                {
                    "candidate_report_id": candidate.id,
                    "combined_score": combined,
                    "semantic_score": round(semantic_score, 3),
                    "distance_meters": round(distance_m, 1),
                    "reason": "Below multi-factor consolidation threshold.",
                }
            )
            continue

        candidates.append(
            CorrelationCandidate(
                target_report=candidate,
                incident=candidate.incident,
                relationship_type=rel_type,
                combined_score=combined,
                semantic_score=round(semantic_score, 4),
                geographic_score=round(geo_score, 4),
                temporal_score=round(temp_score, 4),
                distance_meters=round(distance_m, 2),
                time_delta_hours=round(time_delta_h, 2),
                category_match=exact_cat,
                explanation=explanation,
            )
        )

    if not candidates:
        return "NEW_INCIDENT", None, rejected_diagnostics

    # Prefer DUPLICATE_OF over RELATED_TO, then highest combined score
    candidates.sort(
        key=lambda c: (1 if c.relationship_type == "DUPLICATE_OF" else 0, c.combined_score),
        reverse=True,
    )
    best = candidates[0]
    return best.relationship_type, best, rejected_diagnostics


def build_incident_relationship_graph(
    reports: List[Report], relationships: List[Relationship]
) -> Dict[str, Any]:
    """Use NetworkX to model report relationships and compute graph structure metrics."""
    graph = nx.Graph()
    for rep in reports:
        graph.add_node(
            rep.id,
            tracking_id=rep.tracking_id,
            category=rep.predicted_category,
            lat=rep.latitude,
            lng=rep.longitude,
        )
    for rel in relationships:
        graph.add_edge(
            rel.source_report_id,
            rel.target_report_id,
            relationship_type=rel.relationship_type,
            weight=rel.combined_score,
            distance_meters=rel.distance_meters,
        )

    components = [list(c) for c in nx.connected_components(graph)]
    avg_weight = (
        round(
            sum(d["weight"] for _, _, d in graph.edges(data=True)) / graph.number_of_edges(),
            3,
        )
        if graph.number_of_edges() > 0
        else 1.0
    )
    centrality = nx.degree_centrality(graph) if graph.number_of_nodes() > 1 else {}
    hub_node_id = max(centrality.items(), key=lambda x: x[1])[0] if centrality else None

    return {
        "node_count": graph.number_of_nodes(),
        "edge_count": graph.number_of_edges(),
        "connected_components": len(components),
        "average_edge_score": avg_weight,
        "hub_report_id": hub_node_id,
    }
