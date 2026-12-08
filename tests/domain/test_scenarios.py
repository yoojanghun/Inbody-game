from app.domain.character_state import apply_quest, update_phase
from app.domain.combat import resolve_battle
from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus, JudgementResult, Metric
from app.domain.events import (
    BossCountered,
    BossDamaged,
    BossDefeated,
    CharacterExhausted,
    CharacterRecovered,
    RegressionWarning,
    SealBroken,
    SealEstablished,
)
from app.domain.rules_config import RulesConfig
from app.domain.seal import judge_week
from tests.conftest import Scenario, has_event, make_boss, make_character, trend


def test_single_bad_reading_is_not_punished(rules: RulesConfig) -> None:
    s = Scenario(rules)
    s.measure(0, 30)   # 보스 생성: d=0.2, 티어4, HP200, ATK8
    s.measure(7, 27)   # 추세 28.5 -> d=0.14 -> 데미지 60 (HP 140)
    s.measure(14, 31)  # 단일값 악화, 추세 29.33 -> 후퇴 1회째

    boss = s.boss("body_fat_excess")
    assert boss.regress_streak == 1
    assert (s.char.hp, s.char.shield) == (100, 30)
    assert has_event(s.events, RegressionWarning)
    assert not has_event(s.events, BossCountered)


def test_single_high_reading_with_improving_trend_deals_damage(rules: RulesConfig) -> None:
    # 30, 28, 26 입력 후 21일째에 29 입력 -> 21일 윈도우는 28·26·29 평균 27.67 (< 직전 28.0)
    s = Scenario(rules)
    s.measure(0, 30)
    s.measure(7, 28)
    s.measure(14, 26)
    hp_before = s.boss("body_fat_excess").current_hp

    tr = s.measure(21, 29)
    boss = s.boss("body_fat_excess")
    assert boss.current_hp < hp_before
    assert boss.regress_streak == 0
    assert has_event(tr.events, BossDamaged)


def test_first_regression_after_recovery_is_warning_only(rules: RulesConfig) -> None:
    boss = make_boss(tier=4, attack=8, regress_streak=5)
    char = make_character(hp=30, shield=10)
    prev, cur = {Metric.FAT: trend(28.5, n=2)}, {Metric.FAT: trend(29.0, n=2)}

    # 1) 탈진 진입 -> 모든 보스 regress_streak 0 초기화
    r1 = resolve_battle(char, [boss], cur, prev, rules)
    assert r1.character.status is CharacterStatus.EXHAUSTED
    assert has_event(r1.events, CharacterExhausted)
    assert r1.bosses[0].regress_streak == 0

    # 2) 회복 퀘스트 3종으로 복귀
    c = r1.character
    for code in ("drink_water", "walk_15m", "sleep_7h"):
        c, ev = apply_quest(c, rules.recovery_quests.quests[code], rules)
    assert c.status is CharacterStatus.ACTIVE
    assert has_event(ev, CharacterRecovered)

    # 3) 복귀 후 첫 후퇴는 경고만(피해 0)
    cur2 = {Metric.FAT: trend(29.5, n=3)}
    r2 = resolve_battle(c, r1.bosses, cur2, cur, rules)
    assert (r2.character.hp, r2.character.shield) == (45, 0)
    assert r2.bosses[0].regress_streak == 1
    assert has_event(r2.events, RegressionWarning)
    assert not has_event(r2.events, BossCountered)


def test_defeat_seal_crack_revive_flow(rules: RulesConfig) -> None:
    s = Scenario(rules)
    s.measure(0, 30)
    s.measure(14, 20)  # 윈도우 평균 25.0 -> 상한과 동일 -> 정상 -> 격파
    assert s.boss("body_fat_excess").status is BossStatus.DEFEATED
    assert s.char.phase is CharacterPhase.SEALED
    assert has_event(s.events, BossDefeated)
    assert has_event(s.events, SealEstablished)

    # 1주 유지 -> 2주 스킵 -> 3주 균열 -> 4주 부활
    w1 = judge_week(s.state.bosses, {Metric.FAT: trend(22.0)}, True, 0, rules)
    w2 = judge_week(w1.bosses, {}, False, w1.seal_weeks, rules)
    w3 = judge_week(w2.bosses, {Metric.FAT: trend(26.0)}, True, w2.seal_weeks, rules)
    w4 = judge_week(w3.bosses, {Metric.FAT: trend(26.0)}, True, w3.seal_weeks, rules)
    assert w4.result is JudgementResult.REVIVED
    assert w4.seal_weeks == 0
    assert w4.bosses[0].revive_count == 1
    char_after, ev_phase = update_phase(s.char, w4.bosses)
    assert char_after.phase is CharacterPhase.BATTLE
    assert has_event(ev_phase, SealBroken)
