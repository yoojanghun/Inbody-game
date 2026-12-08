from dataclasses import dataclass
from datetime import date

from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
    Position,
)


@dataclass(frozen=True)
class Measurement:
    """Domain representation of a single InBody metric measurement."""

    measured_on: date
    value: float
    std_min: float
    std_max: float


@dataclass(frozen=True)
class Deviation:
    """Evaluated deviation from a standard range."""

    position: Position
    d: float


@dataclass(frozen=True)
class TrendPoint:
    """Evaluated moving-average trend for a single metric."""

    value: float
    std_min: float
    std_max: float
    sample_count: int
    as_of: date


@dataclass(frozen=True)
class Boss:
    """Immutable domain entity representing an active, defeated, or cracked boss."""

    boss_type: str
    metric: Metric
    direction: Direction
    tier: int
    max_hp: int
    current_hp: int
    attack: int
    initial_d: float
    best_d: float
    regress_streak: int
    status: BossStatus
    revive_count: int = 0
    crack_weeks: int = 0


@dataclass(frozen=True)
class Character:
    """Immutable domain entity representing the player's RPG character state."""

    hp: int
    max_hp: int
    shield: int
    max_shield: int
    status: CharacterStatus
    phase: CharacterPhase


@dataclass(frozen=True)
class GameState:
    """Aggregate immutable game state passed into and returned from engine functions."""

    character: Character
    bosses: tuple[Boss, ...]
    seal_weeks: int = 0
