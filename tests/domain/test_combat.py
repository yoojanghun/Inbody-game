from app.domain.combat import apply_attack, apply_counter, resolve_battle
from app.domain.enums import BossStatus, CharacterStatus, Metric
from app.domain.events import (
    BossCountered,
    BossDamaged,
    BossDefeated,
    CharacterExhausted,
    RegressionWarning,
)
from app.domain.rules_config import RulesConfig
from tests.conftest import Scenario, has_event, make_boss, make_character, trend


def test_apply_attack_ratchet_and_defeat() -> None:
    boss = make_boss(max_hp=200, current_hp=200, initial_d=0.2, best_d=0.2)
    b1, ev1 = apply_attack(boss, 0.1)
    assert (b1.current_hp, b1.best_d) == (100, 0.1)
    assert has_event(ev1, BossDamaged)

    # best_d보다 나쁜 값(0.15)이면 데미지 없음 (래칫 유지)
    b2, ev2 = apply_attack(b1, 0.15)
    assert b2 == b1 and ev2 == []

    # 범위 진입(d=0) 시 격파
    b3, ev3 = apply_attack(b2, 0.0)
    assert (b3.current_hp, b3.status) == (0, BossStatus.DEFEATED)
    assert has_event(ev3, BossDefeated)


def test_apply_counter_warning_then_escalating_damage() -> None:
    boss = make_boss(attack=8, regress_streak=0)
    b1, dmg1, ev1 = apply_counter(boss, 0.10, 0.12, can_counter=True)
    assert (b1.regress_streak, dmg1) == (1, 0)
    assert has_event(ev1, RegressionWarning)

    b2, dmg2, ev2 = apply_counter(b1, 0.12, 0.14, can_counter=True)
    assert (b2.regress_streak, dmg2) == (2, 8)
    assert has_event(ev2, BossCountered)

    # 개선 시 streak 초기화
    b3, dmg3, ev3 = apply_counter(b2, 0.14, 0.13, can_counter=True)
    assert (b3.regress_streak, dmg3, ev3) == (0, 0, [])


def test_single_sample_blocks_counter(rules: RulesConfig) -> None:
    s = Scenario(rules)
    s.measure(0, 30)   # 보스 생성 (HP 200, ATK 8)
    s.measure(40, 33)  # 21일 윈도우에는 이 값 1개뿐 -> 악화지만 반격 보류
    boss = s.boss("body_fat_excess")
    assert boss.regress_streak == 0
    assert (s.char.hp, s.char.shield) == (100, 30)


def test_regression_chain_exhausts_and_resets_streaks(rules: RulesConfig) -> None:
    boss = make_boss(tier=4, attack=8, regress_streak=5)
    char = make_character(hp=30, shield=10)
    prev, cur = {Metric.FAT: trend(28.5, n=2)}, {Metric.FAT: trend(29.0, n=2)}

    r = resolve_battle(char, [boss], cur, prev, rules)
    # streak 6 -> 피해 8*5=40 -> 보호막 10 소진, HP 30-30=0 -> 탈진 & streak 0 초기화
    assert (r.character.shield, r.character.hp) == (0, 0)
    assert r.character.status is CharacterStatus.EXHAUSTED
    assert r.bosses[0].regress_streak == 0
    assert has_event(r.events, CharacterExhausted)


def test_exhausted_character_takes_no_further_counter(rules: RulesConfig) -> None:
    boss = make_boss(tier=4, attack=8, regress_streak=0)
    char = make_character(hp=0, shield=0, status=CharacterStatus.EXHAUSTED)
    prev, cur = {Metric.FAT: trend(28.5, n=2)}, {Metric.FAT: trend(29.0, n=2)}

    r = resolve_battle(char, [boss], cur, prev, rules)
    assert (r.character.hp, r.character.shield) == (0, 0)
    assert r.bosses[0].regress_streak == 0
    assert not has_event(r.events, BossCountered)
    assert not has_event(r.events, RegressionWarning)
