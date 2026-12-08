import os
from datetime import UTC, date, datetime, timedelta

os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only-32bytes!")

import pytest

from app.config import get_rules
from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
)
from app.domain.events import DomainEvent
from app.domain.models import Boss, Character, GameState, Measurement, TrendPoint
from app.domain.pipeline import Transition, process_inbody
from app.domain.rules_config import RulesConfig

D0 = date(2026, 1, 5)


def day(n: int) -> date:
    """Return date offset by n days from D0."""
    return D0 + timedelta(days=n)


def ms(*pairs: tuple[int, float], std: tuple[float, float] = (10.0, 25.0)) -> list[Measurement]:
    """Build Measurement list from (day_offset, value) pairs."""
    return [Measurement(day(n), v, std[0], std[1]) for n, v in pairs]


def trend(
    value: float,
    n: int = 2,
    std: tuple[float, float] = (10.0, 25.0),
    as_of: date = D0,
) -> TrendPoint:
    """Build a TrendPoint for unit tests."""
    return TrendPoint(
        value=value,
        std_min=std[0],
        std_max=std[1],
        sample_count=n,
        as_of=as_of,
    )


def make_character(
    hp: int = 100,
    max_hp: int = 100,
    shield: int = 30,
    max_shield: int = 30,
    status: CharacterStatus = CharacterStatus.ACTIVE,
    phase: CharacterPhase = CharacterPhase.BATTLE,
) -> Character:
    return Character(
        hp=hp,
        max_hp=max_hp,
        shield=shield,
        max_shield=max_shield,
        status=status,
        phase=phase,
    )


def make_boss(
    boss_type: str = "body_fat_excess",
    metric: Metric = Metric.FAT,
    direction: Direction = Direction.ABOVE,
    tier: int = 4,
    max_hp: int = 200,
    current_hp: int = 200,
    attack: int = 8,
    initial_d: float = 0.2,
    best_d: float = 0.2,
    regress_streak: int = 0,
    status: BossStatus = BossStatus.ACTIVE,
    revive_count: int = 0,
    crack_weeks: int = 0,
) -> Boss:
    return Boss(
        boss_type=boss_type,
        metric=metric,
        direction=direction,
        tier=tier,
        max_hp=max_hp,
        current_hp=current_hp,
        attack=attack,
        initial_d=initial_d,
        best_d=best_d,
        regress_streak=regress_streak,
        status=status,
        revive_count=revive_count,
        crack_weeks=crack_weeks,
    )


def initial_state() -> GameState:
    return GameState(character=make_character(), bosses=(), seal_weeks=0)


def has_event(events: list[DomainEvent] | tuple[DomainEvent, ...], cls: type[DomainEvent]) -> bool:
    return any(isinstance(e, cls) for e in events)


class Scenario:
    """인바디 입력을 누적하며 process_inbody를 한 스텝씩 실행하는 하네스."""

    def __init__(self, rules: RulesConfig, std: tuple[float, float] = (10.0, 25.0)) -> None:
        self.rules = rules
        self.std = std
        self.history: dict[Metric, list[Measurement]] = {Metric.FAT: []}
        self.state = initial_state()
        self.events: list[DomainEvent] = []

    @property
    def char(self) -> Character:
        return self.state.character

    def boss(self, boss_type: str = "body_fat_excess") -> Boss:
        for b in self.state.bosses:
            if b.boss_type == boss_type:
                return b
        raise KeyError(f"Boss not found: {boss_type}")

    def measure(self, n: int, fat: float) -> Transition:
        self.history[Metric.FAT].append(Measurement(day(n), fat, *self.std))
        t = process_inbody(self.state, self.history, day(n), self.rules)
        self.state = t.state
        self.events.extend(t.events)
        return t


@pytest.fixture
def fixed_now() -> datetime:
    """Fixed UTC datetime for deterministic tests."""
    return datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def rules() -> RulesConfig:
    """Validated RulesConfig loaded from rules.yaml."""
    return get_rules()
