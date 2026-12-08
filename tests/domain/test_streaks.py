from app.domain.rules_config import RulesConfig
from app.domain.streaks import diligence_run, eligible_streak_rewards, is_diligent
from tests.conftest import day


def test_is_diligent_requires_two_of_three(rules: RulesConfig) -> None:
    assert is_diligent(True, True, 5.0, rules) is True
    assert is_diligent(True, False, 7.0, rules) is True
    assert is_diligent(False, True, 7.0, rules) is True
    assert is_diligent(True, False, 6.9, rules) is False


def test_diligence_streak_ignores_body_composition() -> None:
    days = {day(i) for i in range(14)}
    assert diligence_run(days, day(13)) == (14, day(0))
    # 오늘(day(14)) 아직 입력 전이라도 어제까지 연속이면 14일 유지
    assert diligence_run(days, day(14)) == (14, day(0))


def test_eligible_streak_rewards(rules: RulesConfig) -> None:
    assert [r.days for r in eligible_streak_rewards(6, rules)] == []
    assert [r.days for r in eligible_streak_rewards(14, rules)] == [7, 14]
    assert [r.days for r in eligible_streak_rewards(30, rules)] == [7, 14, 30]
