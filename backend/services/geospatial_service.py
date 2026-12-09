"""Geospatial analysis: Haversine distance, geographic filtering, and DBSCAN hotspot detection."""

import math
from typing import Any, Dict, List

import numpy as np
from sklearn.cluster import DBSCAN


EARTH_RADIUS_METERS = 6_371_000.0


def haversine_distance_meters(
    lat1: float, lng1: float, lat2: float, lng2: float
) -> float:
    """Calculate great-circle Haversine distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_METERS * c


def geographic_similarity_score(
    distance_meters: float, threshold_meters: float = 150.0
) -> float:
    """
    Convert Haversine distance to a bounded [0.0, 1.0] proximity score.

    - Within threshold (0..150m): 1.0 down to 0.65.
    - Between 1x and 2.5x threshold (150m..375m): decays smoothly from 0.65 to 0.0.
    - Beyond 2.5x threshold: 0.0.
    """
    if threshold_meters <= 0:
        return 0.0
    if distance_meters <= threshold_meters:
        return round(1.0 - 0.35 * (distance_meters / threshold_meters), 4)
    max_distance = threshold_meters * 2.5
    if distance_meters >= max_distance:
        return 0.0
    remaining = 1.0 - (distance_meters - threshold_meters) / (max_distance - threshold_meters)
    return round(max(0.0, 0.65 * remaining), 4)


def within_geo_candidate_radius(
    distance_meters: float, threshold_meters: float = 150.0, multiplier: float = 2.5
) -> bool:
    """Fast geographic candidate filter before expensive multi-factor evaluation."""
    return distance_meters <= (threshold_meters * multiplier)


def detect_hotspots_dbscan(
    points: List[Dict[str, Any]],
    eps_meters: float = 350.0,
    min_samples: int = 2,
) -> List[Dict[str, Any]]:
    """
    Run DBSCAN with Haversine metric to identify spatial civic incident hotspots.

    Each item in `points` should have: id, lat, lng, category, priority_score, area_name.
    """
    if len(points) < min_samples:
        return []

    coords_rad = np.radians([[p["lat"], p["lng"]] for p in points])
    eps_rad = eps_meters / EARTH_RADIUS_METERS

    clustering = DBSCAN(
        eps=eps_rad, min_samples=min_samples, metric="haversine"
    ).fit(coords_rad)
    labels = clustering.labels_

    hotspots: List[Dict[str, Any]] = []
    for cluster_id in sorted(set(labels)):
        if cluster_id == -1:
            continue
        members = [points[i] for i, lbl in enumerate(labels) if lbl == cluster_id]
        center_lat = float(np.mean([m["lat"] for m in members]))
        center_lng = float(np.mean([m["lng"] for m in members]))
        max_dist = max(
            haversine_distance_meters(center_lat, center_lng, m["lat"], m["lng"])
            for m in members
        )
        avg_priority = float(np.mean([m.get("priority_score", 0.0) for m in members]))
        categories: Dict[str, int] = {}
        for m in members:
            cat = m.get("category", "Other")
            categories[cat] = categories.get(cat, 0) + 1
        dominant_category = max(categories.items(), key=lambda x: x[1])[0]
        area_names = [m.get("area_name", "Bhilai") for m in members]
        primary_area = max(set(area_names), key=area_names.count)

        hotspots.append(
            {
                "cluster_id": int(cluster_id),
                "center_lat": round(center_lat, 6),
                "center_lng": round(center_lng, 6),
                "radius_meters": round(max(120.0, max_dist + 60.0), 1),
                "incident_count": len(members),
                "average_priority": round(avg_priority, 1),
                "dominant_category": dominant_category,
                "area_name": primary_area,
                "incident_ids": [m["id"] for m in members],
            }
        )

    hotspots.sort(key=lambda h: (h["incident_count"], h["average_priority"]), reverse=True)
    return hotspots
