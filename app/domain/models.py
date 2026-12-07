from dataclasses import dataclass
from datetime import date

from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
)


@dataclass(frozen=True)
class Measurement:
    """Domain representation of a single InBody metric measurement."""

    measured_on: date
    value: float
    std_min: float
    std_max: float


@dataclass(frozen=True)
class TrendPoint:
    """Evaluated moving-average trend for a single metric."""

    metric: Metric
    value: float
    std_min: float
    std_max: float
    deviation: float
    sample_count: int
    window_start: date
    window_end: date


@dataclass
class Boss:
    """Domain entity representing an active, defeated, or cracked boss."""

    boss_type: str
    metric: Metric
    direction: Direction
    tier: int
    max_hp: int
    current_hp: int
    attack: int
    best_d: float
    regress_streak: int
    status: BossStatus
    revive_count: int = 0
    crack_weeks: int = 0


@dataclass
class Character:
    """Domain entity representing the player's RPG character state."""

    hp: int
    max_hp: int
    shield: int
    max_shield: int
    status: CharacterStatus
    phase: CharacterPhase
