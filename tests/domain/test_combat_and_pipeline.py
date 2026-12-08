from datetime import date

from app.domain.character_state import apply_quest
from app.domain.combat import resolve_battle
from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Metric,
)
from app.domain.events import (
    BossCountered,
    BossDamaged,
    BossDefeated,
    BossSpawned,
    CharacterExhausted,
    CharacterRecovered,
    RegressionWarning,
    SealEstablished,
)
from app.domain.models import GameState, TrendPoint
from app.domain.pipeline import process_inbody
from app.domain.rules_config import RulesConfig
from tests.conftest import make_character, make_test_boss, ms


def test_hand_calculated_combat_scenario(rules: RulesConfig) -> None:
    """상한 25, 측정 30(d=0.2, T4, HP 200, ATK 8) -> 개선 27.5(dmg 100) -> 3연속 후퇴."""
    d0 = date(2026, 12, 1)
    state = GameState(character=make_character(), bosses=())
    history = {Metric.FAT: [ms(d0, 30.0, std_min=15.0, std_max=25.0)]}

    t1 = process_inbody(state, history, d0, rules)
    assert len(t1.state.bosses) == 1
    boss = t1.state.bosses[0]
    assert boss.tier == 4
    assert boss.max_hp == 200
    assert boss.attack == 8
    assert isinstance(t1.events[0], BossSpawned)

    # 추세가 27.5로 개선 (d=0.1) -> 데미지 200 * (0.2 - 0.1) / 0.2 = 100
    cur_improve = {
        Metric.FAT: TrendPoint(27.5, 15.0, 25.0, sample_count=2, as_of=date(2026, 12, 8)),
    }
    prev_0 = {
        Metric.FAT: TrendPoint(30.0, 15.0, 25.0, sample_count=1, as_of=d0),
    }
    res1 = resolve_battle(t1.state.character, t1.state.bosses, cur_improve, prev_0, rules)
    assert res1.bosses[0].current_hp == 100
    assert res1.bosses[0].best_d == 0.1
    assert any(isinstance(e, BossDamaged) and e.damage == 100 for e in res1.events)

    # 후퇴 1회차 (d=0.12 -> 28.0): 경고만, 피해 없음
    tp_r1 = {Metric.FAT: TrendPoint(28.0, 15.0, 25.0, sample_count=3, as_of=date(2026, 12, 10))}
    res2 = resolve_battle(res1.character, res1.bosses, tp_r1, cur_improve, rules)
    assert res2.character.shield == 30
    assert res2.bosses[0].regress_streak == 1
    assert any(isinstance(e, RegressionWarning) for e in res2.events)

    # 후퇴 2회차 (d=0.14 -> 28.5): 피해 8 -> 보호막 22
    tp_r2 = {Metric.FAT: TrendPoint(28.5, 15.0, 25.0, sample_count=4, as_of=date(2026, 12, 12))}
    res3 = resolve_battle(res2.character, res2.bosses, tp_r2, tp_r1, rules)
    assert res3.character.shield == 22
    assert res3.bosses[0].regress_streak == 2
    assert any(isinstance(e, BossCountered) and e.damage == 8 for e in res3.events)

    # 후퇴 3회차 (d=0.16 -> 29.0): 피해 16 -> 보호막 6
    tp_r3 = {Metric.FAT: TrendPoint(29.0, 15.0, 25.0, sample_count=5, as_of=date(2026, 12, 14))}
    res4 = resolve_battle(res3.character, res3.bosses, tp_r3, tp_r2, rules)
    assert res4.character.shield == 6
    assert res4.bosses[0].regress_streak == 3
    assert any(isinstance(e, BossCountered) and e.damage == 16 for e in res4.events)


def test_single_measurement_regression_has_no_penalty(rules: RulesConfig) -> None:
    boss = make_test_boss(best_d=0.1, initial_d=0.2)
    char = make_character()
    cur = {Metric.FAT: TrendPoint(29.0, 15.0, 25.0, sample_count=1, as_of=date(2026, 12, 8))}
    prev = {Metric.FAT: TrendPoint(27.5, 15.0, 25.0, sample_count=1, as_of=date(2026, 12, 1))}

    res = resolve_battle(char, [boss], cur, prev, rules)
    assert res.character.shield == 30
    assert res.bosses[0].regress_streak == 0
    assert res.events == ()


def test_exhaustion_and_three_recovery_quests(rules: RulesConfig) -> None:
    boss = make_test_boss(attack=10, regress_streak=1)
    char = make_character(hp=10, shield=0)
    cur = {Metric.FAT: TrendPoint(31.0, 15.0, 25.0, sample_count=2, as_of=date(2026, 12, 8))}
    prev = {Metric.FAT: TrendPoint(30.0, 15.0, 25.0, sample_count=1, as_of=date(2026, 12, 1))}

    res = resolve_battle(char, [boss], cur, prev, rules)
    assert res.character.hp == 0
    assert res.character.status is CharacterStatus.EXHAUSTED
    assert any(isinstance(e, CharacterExhausted) for e in res.events)

    # 퀘스트 3개 (10 + 15 + 20 = 45 >= 30)
    c = res.character
    c, ev1 = apply_quest(c, rules.recovery_quests.quests["drink_water"], rules)
    assert c.hp == 10 and c.status is CharacterStatus.EXHAUSTED and ev1 == []
    c, ev2 = apply_quest(c, rules.recovery_quests.quests["walk_15m"], rules)
    assert c.hp == 25 and c.status is CharacterStatus.EXHAUSTED and ev2 == []
    c, ev3 = apply_quest(c, rules.recovery_quests.quests["sleep_7h"], rules)
    assert c.hp == 45 and c.status is CharacterStatus.ACTIVE
    assert any(isinstance(e, CharacterRecovered) for e in ev3)


def test_all_normal_starts_sealed(rules: RulesConfig) -> None:
    d0 = date(2026, 12, 1)
    state = GameState(character=make_character(), bosses=())
    history = {
        Metric.FAT: [ms(d0, 20.0, 15.0, 25.0)],
        Metric.MUSCLE: [ms(d0, 32.0, 28.0, 36.0)],
        Metric.VISCERAL: [ms(d0, 6.0, 1.0, 9.0)],
    }
    tr = process_inbody(state, history, d0, rules)
    assert tr.state.bosses == ()
    assert tr.state.character.phase is CharacterPhase.SEALED
    assert any(isinstance(e, SealEstablished) for e in tr.events)


def test_boss_defeated_on_in_range(rules: RulesConfig) -> None:
    d0 = date(2026, 12, 1)
    d1 = date(2026, 12, 8)
    state = GameState(character=make_character(), bosses=())
    history = {Metric.FAT: [ms(d0, 30.0, 15.0, 25.0)]}
    tr1 = process_inbody(state, history, d0, rules)

    # 21일 평균이 25.0 이하가 되도록 20.0 입력 -> (30 + 20)/2 = 25.0 (범위 안)
    history[Metric.FAT].append(ms(d1, 20.0, 15.0, 25.0))
    tr2 = process_inbody(tr1.state, history, d1, rules)
    assert tr2.state.bosses[0].status is BossStatus.DEFEATED
    assert tr2.state.bosses[0].current_hp == 0
    assert tr2.state.character.phase is CharacterPhase.SEALED
    assert any(isinstance(e, BossDefeated) for e in tr2.events)
    assert any(isinstance(e, SealEstablished) for e in tr2.events)
