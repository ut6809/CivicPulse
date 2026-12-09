"""Temporal correlation analysis across report submission timestamps."""

from datetime import datetime, timezone


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or aware datetime to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_time_delta_hours(ts_a: datetime, ts_b: datetime) -> float:
    """Absolute difference in hours between two timestamps."""
    a = ensure_utc(ts_a)
    b = ensure_utc(ts_b)
    return abs((a - b).total_seconds()) / 3600.0


def temporal_similarity_score(
    time_delta_hours: float, window_hours: float = 72.0
) -> float:
    """
    Compute bounded [0.0, 1.0] temporal proximity score within the configured window.

    Reports within 2 hours receive ~0.97-1.0; decays linearly to 0.0 at `window_hours`.
    """
    if window_hours <= 0:
        return 0.0
    if time_delta_hours >= window_hours:
        return 0.0
    return round(max(0.0, 1.0 - (time_delta_hours / window_hours)), 4)
