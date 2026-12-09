"""Synthetic Bhilai, Chhattisgarh civic dataset seeded through the real autonomous pipeline."""

from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy.orm import Session

from backend.agent.orchestrator import get_autonomous_agent
from backend.models.tables import Report


BHILAI_AREAS: List[Dict[str, object]] = [
    {"name": "Civic Centre, Bhilai", "lat": 21.1865, "lng": 81.3488},
    {"name": "Sector 6, Bhilai", "lat": 21.1938, "lng": 81.3340},
    {"name": "Supela, Bhilai", "lat": 21.2094, "lng": 81.3440},
    {"name": "Power House, Bhilai", "lat": 21.2135, "lng": 81.3785},
    {"name": "Nehru Nagar, Bhilai", "lat": 21.2035, "lng": 81.3195},
    {"name": "Risali, Bhilai", "lat": 21.1745, "lng": 81.3375},
    {"name": "Junwani, Bhilai", "lat": 21.2195, "lng": 81.3265},
]


def build_synthetic_bhilai_reports(now: datetime | None = None) -> List[Dict[str, object]]:
    """Return 13 synthetic Bhilai reports with realistic coordinates and timestamps."""
    base = now or datetime.now(timezone.utc)
    return [
        # 1-3: Three semantically similar drainage reports near Supela Market (<70m apart)
        {
            "description": "Blocked roadside drain overflowing with foul black sewage water near Supela Sabzi Market lane.",
            "citizen_category": "Drainage",
            "location_label": "Supela Sabzi Market, Bhilai",
            "latitude": 21.2094,
            "longitude": 81.3440,
            "submitted_at": base - timedelta(hours=26),
        },
        {
            "description": "Choked stormwater drain spilling dirty black sewage onto Supela main market road.",
            "citizen_category": "Drainage",
            "location_label": "Supela Market Road, Bhilai",
            "latitude": 21.2097,
            "longitude": 81.3444,
            "submitted_at": base - timedelta(hours=23),
        },
        {
            "description": "Clogged drain chamber overflowing continuously with foul black sewage near Supela Chowk.",
            "citizen_category": "Drainage",
            "location_label": "Supela Chowk, Bhilai",
            "latitude": 21.2091,
            "longitude": 81.3437,
            "submitted_at": base - timedelta(hours=21),
        },
        # 4: Nearby (~80m) but unrelated Waste complaint in Supela (must NOT merge)
        {
            "description": "Uncollected garbage pile and rotting household trash beside municipal dustbin at Supela Bus Stand.",
            "citizen_category": "Waste",
            "location_label": "Supela Bus Stand, Bhilai",
            "latitude": 21.2099,
            "longitude": 81.3446,
            "submitted_at": base - timedelta(hours=20),
        },
        # 5: High-impact single complaint near Sector 6 Hospital & School
        {
            "description": "Major drinking water pipeline burst gushing water and flooding street outside Sector 6 Hospital and school gate creating urgent hazard.",
            "citizen_category": "Water supply",
            "location_label": "Sector 6 Hospital Road, Bhilai",
            "latitude": 21.1938,
            "longitude": 81.3340,
            "submitted_at": base - timedelta(hours=14),
        },
        # 6-7: Consolidated road damage near Civic Centre (~68m apart)
        {
            "description": "Deep pothole and broken asphalt surface near Civic Centre Jayanti Stadium gate causing two-wheelers to skid.",
            "citizen_category": "Road damage",
            "location_label": "Civic Centre, Bhilai",
            "latitude": 21.1865,
            "longitude": 81.3488,
            "submitted_at": base - timedelta(hours=40),
        },
        {
            "description": "Large road pothole and cracked broken asphalt near Civic Centre parking plaza posing skid risk.",
            "citizen_category": "Road damage",
            "location_label": "Civic Centre Plaza, Bhilai",
            "latitude": 21.1869,
            "longitude": 81.3492,
            "submitted_at": base - timedelta(hours=36),
        },
        # 8: Separate road damage in Nehru Nagar (>3km away)
        {
            "description": "Damaged speed breaker and exposed concrete rebar along Nehru Nagar Chowk service lane.",
            "citizen_category": "Road damage",
            "location_label": "Nehru Nagar Chowk, Bhilai",
            "latitude": 21.2035,
            "longitude": 81.3195,
            "submitted_at": base - timedelta(hours=30),
        },
        # 9: Separate Streetlight issue in Risali
        {
            "description": "Multiple LED street lamps not glowing for four nights leaving Risali Sector main road pitch dark after sunset.",
            "citizen_category": "Streetlight",
            "location_label": "Risali Sector, Bhilai",
            "latitude": 21.1745,
            "longitude": 81.3375,
            "submitted_at": base - timedelta(hours=18),
        },
        # 10-11: Nearby (~70m) but unrelated Waste & Streetlight in Power House
        {
            "description": "Overflowing municipal waste container spilling garbage onto footpath outside Power House Market.",
            "citizen_category": "Waste",
            "location_label": "Power House Market, Bhilai",
            "latitude": 21.2135,
            "longitude": 81.3785,
            "submitted_at": base - timedelta(hours=12),
        },
        {
            "description": "High mast streetlight pole completely off with sparking feeder box at Power House Railway Station approach road.",
            "citizen_category": "Streetlight",
            "location_label": "Power House Railway Approach, Bhilai",
            "latitude": 21.2139,
            "longitude": 81.3790,
            "submitted_at": base - timedelta(hours=10),
        },
        # 12-13: Waterlogging cluster in Junwani (~85m apart)
        {
            "description": "Knee deep rainwater logging outside Junwani College road intersection blocking traffic and stalling scooters.",
            "citizen_category": "Waterlogging",
            "location_label": "Junwani College Road, Bhilai",
            "latitude": 21.2195,
            "longitude": 81.3265,
            "submitted_at": base - timedelta(hours=8),
        },
        {
            "description": "Heavy stagnant rainwater waterlogging blocking traffic outside Junwani College intersection for two days.",
            "citizen_category": "Waterlogging",
            "location_label": "Junwani Smriti Nagar, Bhilai",
            "latitude": 21.2201,
            "longitude": 81.3270,
            "submitted_at": base - timedelta(hours=5),
        },
    ]


def seed_bhilai_demo_data(db: Session) -> int:
    """Idempotently seed Bhilai synthetic demo records through the real autonomous pipeline."""
    existing_count = db.query(Report).count()
    if existing_count > 0:
        return 0

    agent = get_autonomous_agent()
    records = build_synthetic_bhilai_reports()
    created = 0
    for rec in records:
        agent.process_report(
            db=db,
            description=str(rec["description"]),
            location_label=str(rec["location_label"]),
            latitude=float(rec["latitude"]),
            longitude=float(rec["longitude"]),
            citizen_category=str(rec["citizen_category"]),
            submitted_at=rec["submitted_at"],  # type: ignore[arg-type]
            is_demo_data=True,
        )
        created += 1
    db.commit()
    return created
