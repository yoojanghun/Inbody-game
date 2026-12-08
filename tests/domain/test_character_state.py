import pytest

from app.domain.character_state import apply_quest, take_damage, update_phase
from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus
from app.domain.events import (
    CharacterExhausted,
    CharacterRecovered,
    SealBroken,
    SealEstablished,
)
from app.domain.rules_config import RecoveryQuestDef, RulesConfig
from tests.conftest import has_event, make_boss, make_character


def test_take_damage_absorbs_shield_first_then_exhausts() -> None:
    c = make_character(hp=20, shield=10)
    c1, ev1 = take_damage(c, 15)
    assert (c1.shield, c1.hp, c1.status) == (0, 15, CharacterStatus.ACTIVE)
    assert ev1 == []

    c2, ev2 = take_damage(c1, 20)
    assert (c2.shield, c2.hp, c2.status) == (0, 0, CharacterStatus.EXHAUSTED)
    assert has_event(ev2, CharacterExhausted)


@pytest.mark.parametrize(
    ("start_hp", "quest_hp", "recovered"),
    [
        (15, 15, True),
        (14, 15, False),
    ],
)
def test_recovery_threshold(
    start_hp: int,
    quest_hp: int,
    recovered: bool,
    rules: RulesConfig,
) -> None:
    c = make_character(hp=start_hp, shield=0, status=CharacterStatus.EXHAUSTED)
    q = RecoveryQuestDef(code="custom", name="테스트", heal_hp=quest_hp)
    c2, ev = apply_quest(c, q, rules)
    expected_status = CharacterStatus.ACTIVE if recovered else CharacterStatus.EXHAUSTED
    assert c2.status is expected_status
    assert has_event(ev, CharacterRecovered) is recovered


def test_three_quests_bring_character_back(rules: RulesConfig) -> None:
    water = rules.recovery_quests.quests["drink_water"]
    walk = rules.recovery_quests.quests["walk_15m"]
    sleep = rules.recovery_quests.quests["sleep_7h"]

    c = make_character(hp=0, shield=0, status=CharacterStatus.EXHAUSTED)
    c, _ = apply_quest(c, water, rules)
    assert (c.hp, c.status) == (10, CharacterStatus.EXHAUSTED)
    c, _ = apply_quest(c, walk, rules)
    assert (c.hp, c.status) == (25, CharacterStatus.EXHAUSTED)
    c, ev = apply_quest(c, sleep, rules)
    assert (c.hp, c.status) == (45, CharacterStatus.ACTIVE)
    assert has_event(ev, CharacterRecovered)


def test_update_phase_transitions() -> None:
    c_battle = make_character(phase=CharacterPhase.BATTLE)
    defeated = make_boss(current_hp=0, status=BossStatus.DEFEATED)
    c_sealed, ev1 = update_phase(c_battle, [defeated])
    assert c_sealed.phase is CharacterPhase.SEALED
    assert has_event(ev1, SealEstablished)

    # CRACKED는 ACTIVE가 아니므로 SEALED 유지
    cracked = make_boss(current_hp=0, status=BossStatus.CRACKED, crack_weeks=1)
    c_still_sealed, ev2 = update_phase(c_sealed, [cracked])
    assert c_still_sealed.phase is CharacterPhase.SEALED and ev2 == []

    # 부활해 ACTIVE가 되면 BATTLE 복귀
    active = make_boss(status=BossStatus.ACTIVE, revive_count=1)
    c_back, ev3 = update_phase(c_sealed, [active])
    assert c_back.phase is CharacterPhase.BATTLE
    assert has_event(ev3, SealBroken)
