from datetime import date

from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
)
from app.domain.models import Boss, Character, Measurement
from app.domain.rules_config import RulesConfig


def test_rules_config_loaded(rules: RulesConfig) -> None:
    assert rules.trend.default_window_days == 21
    assert rules.inbody.visceral_fat_normal_max == 9
    assert rules.bosses.min_hp == 50
    assert rules.bosses.hp_multiplier == 1000
    assert rules.character.max_hp == 100
    assert rules.character.initial_max_shield == 30
    assert "drink_water" in rules.recovery_quests.quests
    assert len(rules.seal.maintenance_titles) == 3


def test_domain_dataclasses_and_enums() -> None:
    m = Measurement(
        measured_on=date(2026, 12, 7),
        value=25.0,
        std_min=18.0,
        std_max=28.0,
    )
    boss = Boss(
        boss_type="body_fat_excess",
        metric=Metric.FAT,
        direction=Direction.ABOVE,
        tier=2,
        max_hp=80,
        current_hp=80,
        attack=4,
        initial_d=0.08,
        best_d=0.08,
        regress_streak=0,
        status=BossStatus.ACTIVE,
    )
    char = Character(
        hp=100,
        max_hp=100,
        shield=30,
        max_shield=30,
        status=CharacterStatus.ACTIVE,
        phase=CharacterPhase.BATTLE,
    )
    assert m.value == 25.0
    assert boss.status == BossStatus.ACTIVE
    assert char.phase == CharacterPhase.BATTLE
