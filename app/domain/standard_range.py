import bisect
from decimal import ROUND_HALF_UP, Decimal

from app.domain.enums import Direction, Position
from app.domain.models import Deviation, TrendPoint
from app.domain.rules_config import RulesConfig


def round_half_up(value: float) -> int:
    """Round a float to the nearest integer using half-up rounding."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def evaluate(value: float, std_min: float, std_max: float) -> Deviation:
    """Evaluate how far a value deviates from [std_min, std_max]."""
    if std_min <= 0 or std_max <= 0 or std_min >= std_max:
        raise ValueError(
            f"Invalid standard range: std_min={std_min}, std_max={std_max}"
        )
    if value > std_max:
        return Deviation(Position.ABOVE, round((value - std_max) / std_max, 6))
    if value < std_min:
        return Deviation(Position.BELOW, round((std_min - value) / std_min, 6))
    return Deviation(Position.IN_RANGE, 0.0)


def tier_of(
    d: float,
    thresholds: tuple[float, ...] = (0.05, 0.10, 0.20, 0.35),
) -> int:
    """Return boss intensity tier (1..5) for deviation d, or 0 if in range."""
    return 0 if d <= 0 else 1 + bisect.bisect_right(thresholds, d)


def directional_d(direction: Direction, tp: TrendPoint) -> float:
    """Return deviation only if it matches the boss's target direction; else 0.0."""
    dev = evaluate(tp.value, tp.std_min, tp.std_max)
    return dev.d if dev.position.value == direction.value else 0.0


def display_stat(d: float, rules: RulesConfig) -> int:
    """Compute a 0..100 display stat score (STR/CON/DEF) from deviation d."""
    max_score = rules.character.display_stats.max_score
    penalty = min(
        max_score,
        round_half_up(d * rules.character.display_stats.deviation_penalty_multiplier),
    )
    return max(0, max_score - penalty)


def needed_change_to_range(tp: TrendPoint, direction: Direction) -> float:
    """Return absolute change needed in metric units to reach standard range (0.0 if in range)."""
    if direction is Direction.ABOVE:
        return round(max(0.0, tp.value - tp.std_max), 2)
    return round(max(0.0, tp.std_min - tp.value), 2)
