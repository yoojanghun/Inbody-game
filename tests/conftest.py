from datetime import UTC, date, datetime

import pytest

from app.config import get_rules
from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
)
from app.domain.models import Boss, Character, Measurement
from app.domain.rules_config import RulesConfig


@pytest.fixture
def fixed_now() -> datetime:
    """Fixed UTC datetime for deterministic tests."""
    return datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def rules() -> RulesConfig:
    """Validated RulesConfig loaded from rules.yaml."""
    return get_rules()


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


def make_test_boss(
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


def ms(
    measured_on: date,
    value: float,
    std_min: float = 15.0,
    std_max: float = 25.0,
) -> Measurement:
    return Measurement(
        measured_on=measured_on,
        value=value,
        std_min=std_min,
        std_max=std_max,
    )
