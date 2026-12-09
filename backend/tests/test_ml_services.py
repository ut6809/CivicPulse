"""Unit tests for Classification, Semantic Similarity, Geospatial, Temporal, Priority, and NetworkX."""

from datetime import datetime, timedelta, timezone

from backend.services.classification_service import get_classifier, map_department
from backend.services.geospatial_service import (
    detect_hotspots_dbscan,
    geographic_similarity_score,
    haversine_distance_meters,
)
from backend.services.priority_engine import calculate_priority
from backend.services.similarity_service import get_embedding_service
from backend.services.temporal_service import compute_time_delta_hours, temporal_similarity_score


def test_classifier_predicts_core_categories():
    clf = get_classifier()
    res_drain = clf.classify("Blocked roadside drain overflowing with black sewage water")
    assert res_drain["predicted_category"] == "Drainage"
    assert res_drain["confidence"] > 0.45

    res_road = clf.classify("Deep pothole and broken asphalt surface on main road")
    assert res_road["predicted_category"] == "Road damage"

    res_light = clf.classify("Multiple LED street lamps not glowing leaving road pitch dark")
    assert res_light["predicted_category"] == "Streetlight"


def test_classifier_low_confidence_handling():
    clf = get_classifier()
    # Ambiguous / gibberish-like short text with high threshold forces low-confidence path
    res = clf.classify(
        "Issue observed outside building entrance since morning",
        citizen_category="Waste",
        low_confidence_threshold=0.95,
    )
    assert res["is_low_confidence"] is True
    assert res["predicted_category"] == "Waste"
    assert "adopted citizen-selected category" in res["resolution_note"]


def test_department_mapping():
    assert map_department("Road damage") == "Public Works"
    assert map_department("Drainage") == "Drainage Department"
    assert map_department("Waste") == "Sanitation"
    assert map_department("Streetlight") == "Electrical"
    assert map_department("Water leakage") == "Water Supply"
    assert map_department("Water supply") == "Water Supply"
    assert map_department("Waterlogging") == "Drainage / Public Works"


def test_semantic_embeddings_and_similarity():
    embedder = get_embedding_service()
    vec1, mode1 = embedder.embed("Blocked drain overflowing with sewage near Supela market")
    vec2, mode2 = embedder.embed("Choked stormwater drain spilling foul sewage at Supela market")
    vec_diff, _ = embedder.embed("Streetlight pole bulb fused near Risali park")

    assert len(vec1) == 384
    assert mode1 == mode2
    sim_same = embedder.cosine_similarity(vec1, vec2)
    sim_diff = embedder.cosine_similarity(vec1, vec_diff)
    assert sim_same > sim_diff
    assert sim_same > 0.60


def test_lightweight_embedding_mode_similarity():
    from backend.services.similarity_service import EmbeddingService

    v1 = EmbeddingService._fallback_embed("Blocked drain overflowing with sewage near Supela market")
    v2 = EmbeddingService._fallback_embed("Choked stormwater drain spilling sewage at Supela market")
    v_diff = EmbeddingService._fallback_embed("Streetlight pole bulb fused near Risali park")
    assert len(v1) == 384
    assert EmbeddingService.cosine_similarity(v1, v2) > EmbeddingService.cosine_similarity(v1, v_diff)


def test_haversine_distance_and_dbscan_hotspots():
    # Supela to Sector 6 (~2.0 km)
    dist_far = haversine_distance_meters(21.2094, 81.3440, 21.1938, 81.3340)
    assert 1800.0 < dist_far < 2300.0

    # Two close points (~52m)
    dist_near = haversine_distance_meters(21.2094, 81.3440, 21.2097, 81.3444)
    assert dist_near < 80.0
    assert geographic_similarity_score(dist_near, 150.0) > 0.80
    assert geographic_similarity_score(500.0, 150.0) == 0.0

    hotspots = detect_hotspots_dbscan(
        [
            {"id": 1, "lat": 21.2094, "lng": 81.3440, "category": "Drainage", "priority_score": 72, "area_name": "Supela"},
            {"id": 2, "lat": 21.2098, "lng": 81.3445, "category": "Drainage", "priority_score": 68, "area_name": "Supela"},
            {"id": 3, "lat": 21.1745, "lng": 81.3375, "category": "Streetlight", "priority_score": 45, "area_name": "Risali"},
        ],
        eps_meters=300.0,
        min_samples=2,
    )
    assert len(hotspots) == 1
    assert hotspots[0]["incident_count"] == 2
    assert hotspots[0]["area_name"] == "Supela"


def test_temporal_similarity():
    t1 = datetime.now(timezone.utc)
    t2 = t1 - timedelta(hours=6)
    delta = compute_time_delta_hours(t1, t2)
    assert abs(delta - 6.0) < 0.01
    assert temporal_similarity_score(delta, 72.0) > 0.90
    assert temporal_similarity_score(80.0, 72.0) == 0.0


def test_priority_single_high_impact_report_scores_high():
    high_single = calculate_priority(
        category="Water supply",
        descriptions=[
            "Major drinking water pipeline burst flooding street outside Sector 6 Hospital and school gate creating urgent hazard."
        ],
        location_labels=["Sector 6 Hospital Road, Bhilai"],
        has_images=[True],
        avg_classification_confidence=0.88,
    )
    assert high_single["report_count"] == 1
    assert high_single["total_score"] >= 70.0
    assert high_single["severity_level"] in {"HIGH", "CRITICAL"}

    low_single = calculate_priority(
        category="Other",
        descriptions=["Park bench paint faded near corner"],
        location_labels=["Quiet residential lane"],
        has_images=[False],
        avg_classification_confidence=0.42,
    )
    assert low_single["total_score"] < 45.0
    assert low_single["severity_level"] in {"LOW", "MEDIUM"}
