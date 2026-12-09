"""Shared pagination and hotspot helpers for admin API routes."""

import math
from typing import Any, List, Tuple

from backend.schemas.api_schemas import PaginationMeta
from backend.services.geospatial_service import detect_hotspots_dbscan


def compute_hotspots_from_rows(rows: List[Any]) -> List[dict]:
    """Compute DBSCAN spatial hotspots from lightweight incident coordinate rows."""
    points = [
        {
            "id": row.id,
            "lat": row.centroid_lat,
            "lng": row.centroid_lng,
            "category": row.category,
            "priority_score": row.priority_score,
            "area_name": row.area_name,
        }
        for row in rows
    ]
    return detect_hotspots_dbscan(points, eps_meters=450.0, min_samples=2)


def paginate_query(query: Any, page: int, page_size: int) -> Tuple[List[Any], PaginationMeta]:
    """Apply bounded page/page_size slicing to a SQLAlchemy query."""
    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size
    rows = query.offset(offset).limit(page_size).all()
    meta = PaginationMeta(
        page=safe_page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )
    return rows, meta
