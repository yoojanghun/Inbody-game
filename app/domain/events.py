from dataclasses import dataclass

from app.domain.enums import Metric


class DomainEvent:
    """Marker base class for pure domain events."""


@dataclass(frozen=True)
class BossSpawned(DomainEvent):
    boss_type: str
    metric: Metric
    tier: int
    max_hp: int


@dataclass(frozen=True)
class BossDamaged(DomainEvent):
    boss_type: str
    damage: int
    remaining_hp: int


@dataclass(frozen=True)
class BossDefeated(DomainEvent):
    boss_type: str


@dataclass(frozen=True)
class RegressionWarning(DomainEvent):
    boss_type: str


@dataclass(frozen=True)
class BossCountered(DomainEvent):
    boss_type: str
    damage: int


@dataclass(frozen=True)
class CharacterExhausted(DomainEvent):
    pass


@dataclass(frozen=True)
class CharacterRecovered(DomainEvent):
    hp: int


@dataclass(frozen=True)
class SealEstablished(DomainEvent):
    pass


@dataclass(frozen=True)
class SealBroken(DomainEvent):
    pass


@dataclass(frozen=True)
class WeekSkipped(DomainEvent):
    pass


@dataclass(frozen=True)
class SealMaintained(DomainEvent):
    seal_weeks: int


@dataclass(frozen=True)
class CrackWarning(DomainEvent):
    boss_type: str
    crack_weeks: int


@dataclass(frozen=True)
class BossRevived(DomainEvent):
    boss_type: str
    revive_count: int
    max_hp: int


@dataclass(frozen=True)
class TitleEarned(DomainEvent):
    title: str


@dataclass(frozen=True)
class ShieldBonus(DomainEvent):
    days: int
    amount: int
    streak_start: str
