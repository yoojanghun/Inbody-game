from collections.abc import Sequence
from datetime import date, timedelta
from statistics import fmean

from app.domain.models import Measurement, TrendPoint


def compute_trend(
    measurements: Sequence[Measurement],
    as_of: date,
    window_days: int,
) -> TrendPoint | None:
    """Compute moving-average TrendPoint over [as_of - window_days + 1, as_of]."""
    start = as_of - timedelta(days=window_days - 1)
    inside = [m for m in measurements if start <= m.measured_on <= as_of]
    if not inside:
        return None
    latest = max(inside, key=lambda m: m.measured_on)
    return TrendPoint(
        value=fmean(m.value for m in inside),
        std_min=latest.std_min,
        std_max=latest.std_max,
        sample_count=len(inside),
        as_of=as_of,
    )


def trend_pair(
    measurements: Sequence[Measurement],
    new_date: date,
    window_days: int,
) -> tuple[TrendPoint | None, TrendPoint | None]:
    """Return (current_trend_at_new_date, previous_trend_before_new_date)."""
    cur = compute_trend(measurements, new_date, window_days)
    earlier = [m for m in measurements if m.measured_on < new_date]
    if not earlier:
        return cur, None
    prev_date = max(m.measured_on for m in earlier)
    prev = compute_trend(earlier, prev_date, window_days)
    return cur, prev
