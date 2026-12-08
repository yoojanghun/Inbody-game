import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.config import get_rules
from app.domain.combat import resolve_battle
from app.domain.enums import CharacterStatus, Metric
from app.domain.events import BossCountered, RegressionWarning
from app.domain.rules_config import RulesConfig
from tests.conftest import Scenario, has_event, make_boss, make_character, trend


@pytest.mark.core_requirement
@pytest.mark.parametrize("tier", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("worsen", [0.001, 0.05, 0.30])
def test_first_regression_never_hurts(
    tier: int,
    worsen: float,
    rules: RulesConfig,
) -> None:
    """regress_streak=0에서 악화가 한 번 와도 hp/shield 불변, 이벤트는 경고뿐."""
    d_prev = 0.10
    prev_val = 25.0 * (1.0 + d_prev)
    cur_val = 25.0 * (1.0 + d_prev + worsen)

    boss = make_boss(tier=tier, attack=tier * 2, initial_d=d_prev, best_d=d_prev, regress_streak=0)
    char = make_character(hp=100, shield=30)

    r = resolve_battle(
        char,
        [boss],
        {Metric.FAT: trend(cur_val, n=2)},
        {Metric.FAT: trend(prev_val, n=2)},
        rules,
    )
    assert (r.character.hp, r.character.shield) == (100, 30)
    assert has_event(r.events, RegressionWarning)
    assert not has_event(r.events, BossCountered)


@pytest.mark.core_requirement
@given(st.lists(st.floats(min_value=25.0, max_value=60.0), min_size=2, max_size=12))
def test_improving_inputs_never_damage_character(values: list[float]) -> None:
    """개선만 하는 모든 입력에서 캐릭터는 절대 피해를 받지 않는다."""
    rules = get_rules()
    s = Scenario(rules)
    for i, v in enumerate(sorted(values, reverse=True)):
        s.measure(i * 7, v)
    assert (s.char.hp, s.char.shield) == (100, 30)


@pytest.mark.core_requirement
def test_alternating_regress_and_improve_deals_zero_damage(rules: RulesConfig) -> None:
    """후퇴와 개선이 번갈아 오는 입력에서는 연속 2회가 없으므로 피해 0."""
    boss = make_boss(tier=5, attack=10, initial_d=0.4, best_d=0.2, regress_streak=0)
    char = make_character(hp=100, shield=30)
    sequence = [31.0, 30.0, 31.0, 30.0, 31.0, 30.0]

    prev_tp = {Metric.FAT: trend(30.0, n=2)}
    for val in sequence:
        cur_tp = {Metric.FAT: trend(val, n=3)}
        res = resolve_battle(char, [boss], cur_tp, prev_tp, rules)
        char = res.character
        boss = res.bosses[0]
        assert not has_event(res.events, BossCountered)
        prev_tp = cur_tp

    assert (char.hp, char.shield) == (100, 30)


@pytest.mark.core_requirement
def test_exhausted_state_never_triggers_counter(rules: RulesConfig) -> None:
    """탈진 상태에서는 어떤 입력에도 반격이 없다."""
    boss = make_boss(tier=5, attack=10, regress_streak=0)
    char = make_character(hp=0, shield=0, status=CharacterStatus.EXHAUSTED)
    res = resolve_battle(
        char,
        [boss],
        {Metric.FAT: trend(40.0, n=3)},
        {Metric.FAT: trend(30.0, n=2)},
        rules,
    )
    assert res.character.hp == 0
    assert not has_event(res.events, BossCountered)
