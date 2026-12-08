from app.domain.enums import BossStatus, JudgementResult, Metric
from app.domain.events import BossRevived, CrackWarning, SealMaintained, WeekSkipped
from app.domain.rules_config import RulesConfig
from app.domain.seal import judge_week, new_titles
from tests.conftest import has_event, make_boss, trend


def test_judge_week_all_outcomes(rules: RulesConfig) -> None:
    defeated = make_boss(current_hp=0, status=BossStatus.DEFEATED, best_d=0.0)
    normal = {Metric.FAT: trend(22.0)}
    above = {Metric.FAT: trend(26.0)}

    # 1) 유지
    w1 = judge_week([defeated], normal, had_measurement=True, seal_weeks=0, rules=rules)
    assert (w1.result, w1.seal_weeks) == (JudgementResult.MAINTAINED, 1)
    assert has_event(w1.events, SealMaintained)

    # 2) 미측정 스킵
    w2 = judge_week(w1.bosses, {}, had_measurement=False, seal_weeks=w1.seal_weeks, rules=rules)
    assert (w2.result, w2.seal_weeks) == (JudgementResult.SKIPPED, 1)
    assert has_event(w2.events, WeekSkipped)

    # 3) 1주차 균열 경고 (seal_weeks 동결)
    w3 = judge_week(w2.bosses, above, had_measurement=True, seal_weeks=w2.seal_weeks, rules=rules)
    assert (w3.result, w3.seal_weeks) == (JudgementResult.CRACK_WARNING, 1)
    assert w3.bosses[0].status is BossStatus.CRACKED
    assert w3.bosses[0].crack_weeks == 1
    assert has_event(w3.events, CrackWarning)

    # 4A) 2주 연속 이탈 -> 부활 (seal_weeks 0 초기화)
    w4_revive = judge_week(
        w3.bosses, above, had_measurement=True, seal_weeks=w3.seal_weeks, rules=rules
    )
    assert (w4_revive.result, w4_revive.seal_weeks) == (JudgementResult.REVIVED, 0)
    assert w4_revive.bosses[0].status is BossStatus.ACTIVE
    assert w4_revive.bosses[0].revive_count == 1
    assert has_event(w4_revive.events, BossRevived)

    # 4B) 정상 복귀 -> 균열 회복 & seal_weeks +1
    w4_recover = judge_week(
        w3.bosses, normal, had_measurement=True, seal_weeks=w3.seal_weeks, rules=rules
    )
    assert (w4_recover.result, w4_recover.seal_weeks) == (JudgementResult.MAINTAINED, 2)
    assert w4_recover.bosses[0].status is BossStatus.DEFEATED
    assert w4_recover.bosses[0].crack_weeks == 0


def test_new_titles_prevents_duplicates(rules: RulesConfig) -> None:
    milestones = rules.seal.maintenance_titles
    assert new_titles(4, milestones, owned=set()) == ["봉인의 수호자"]
    assert new_titles(4, milestones, owned={"봉인의 수호자"}) == []
    assert new_titles(26, milestones, owned={"봉인의 수호자"}) == [
        "불굴의 파수꾼",
        "전설의 봉인자",
    ]
