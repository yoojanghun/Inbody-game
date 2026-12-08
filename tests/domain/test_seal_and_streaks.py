from datetime import date

from app.domain.character_state import update_phase
from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    JudgementResult,
    Metric,
)
from app.domain.events import BossRevived, CrackWarning, SealBroken, SealMaintained, WeekSkipped
from app.domain.models import TrendPoint
from app.domain.rules_config import RulesConfig
from app.domain.seal import judge_week, new_titles
from app.domain.streaks import diligence_run, is_diligent
from tests.conftest import make_character, make_test_boss


def test_seal_lifecycle_maintained_skipped_crack_recover_revive(rules: RulesConfig) -> None:
    defeated = make_test_boss(current_hp=0, status=BossStatus.DEFEATED, best_d=0.0)
    char = make_character(phase=CharacterPhase.SEALED)
    normal = {Metric.FAT: TrendPoint(22.0, 15.0, 25.0, sample_count=2, as_of=date(2026, 12, 7))}
    above = {Metric.FAT: TrendPoint(28.0, 15.0, 25.0, sample_count=2, as_of=date(2026, 12, 14))}

    # 1) 유지 성공 -> seal_weeks +1
    w1 = judge_week([defeated], normal, had_measurement=True, seal_weeks=0, rules=rules)
    assert w1.result is JudgementResult.MAINTAINED
    assert w1.seal_weeks == 1
    assert any(isinstance(e, SealMaintained) for e in w1.events)

    # 2) 측정 없음 -> SKIPPED, seal_weeks 유지
    w2 = judge_week(w1.bosses, {}, had_measurement=False, seal_weeks=w1.seal_weeks, rules=rules)
    assert w2.result is JudgementResult.SKIPPED
    assert w2.seal_weeks == 1
    assert any(isinstance(e, WeekSkipped) for e in w2.events)

    # 3) 1주차 이탈 -> CRACK_WARNING, seal_weeks 동결(1 유지), phase는 여전히 SEALED
    w3 = judge_week(w2.bosses, above, had_measurement=True, seal_weeks=w2.seal_weeks, rules=rules)
    assert w3.result is JudgementResult.CRACK_WARNING
    assert w3.seal_weeks == 1
    assert w3.bosses[0].status is BossStatus.CRACKED
    assert w3.bosses[0].crack_weeks == 1
    assert any(isinstance(e, CrackWarning) for e in w3.events)
    char_after_crack, _ = update_phase(char, w3.bosses)
    assert char_after_crack.phase is CharacterPhase.SEALED

    # 4) 정상 복귀 -> 균열 회복 (DEFEATED, crack_weeks=0)
    w4 = judge_week(w3.bosses, normal, had_measurement=True, seal_weeks=w3.seal_weeks, rules=rules)
    assert w4.result is JudgementResult.MAINTAINED
    assert w4.seal_weeks == 2
    assert w4.bosses[0].status is BossStatus.DEFEATED
    assert w4.bosses[0].crack_weeks == 0

    # 5) 다시 2주 연속 이탈 -> 부활 (REVIVED, seal_weeks=0, phase=BATTLE)
    w5 = judge_week(w4.bosses, above, had_measurement=True, seal_weeks=w4.seal_weeks, rules=rules)
    w6 = judge_week(w5.bosses, above, had_measurement=True, seal_weeks=w5.seal_weeks, rules=rules)
    assert w6.result is JudgementResult.REVIVED
    assert w6.seal_weeks == 0
    assert w6.bosses[0].status is BossStatus.ACTIVE
    assert w6.bosses[0].revive_count == 1
    assert any(isinstance(e, BossRevived) for e in w6.events)
    char_revived, phase_ev = update_phase(char, w6.bosses)
    assert char_revived.phase is CharacterPhase.BATTLE
    assert any(isinstance(e, SealBroken) for e in phase_ev)


def test_new_titles_excludes_already_owned(rules: RulesConfig) -> None:
    milestones = rules.seal.maintenance_titles
    assert new_titles(4, milestones, set()) == ["봉인의 수호자"]
    assert new_titles(12, milestones, {"봉인의 수호자"}) == ["불굴의 파수꾼"]
    assert new_titles(30, milestones, {"봉인의 수호자", "불굴의 파수꾼", "전설의 봉인자"}) == []


def test_diligence_and_streak_run(rules: RulesConfig) -> None:
    assert is_diligent(True, True, 5.0, rules) is True
    assert is_diligent(True, False, 7.0, rules) is True
    assert is_diligent(True, False, 6.5, rules) is False

    days = {date(2026, 12, 4), date(2026, 12, 5), date(2026, 12, 6)}
    # 오늘(12/7) 아직 기록 전이어도 어제(12/6)까지 연속이면 3일 유지
    count, start = diligence_run(days, as_of=date(2026, 12, 7))
    assert count == 3
    assert start == date(2026, 12, 4)
