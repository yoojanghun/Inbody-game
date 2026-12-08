from datetime import date, timedelta

import pytest

from app.domain.enums import BossStatus, Metric
from app.domain.models import GameState, Measurement
from app.domain.pipeline import process_inbody
from app.domain.rules_config import RulesConfig
from tests.conftest import make_character, ms


@pytest.mark.parametrize(
    "fat_values",
    [
        [30.0, 29.0, 28.0, 27.0, 26.0, 25.0],
        [32.0, 33.0, 31.0, 34.0, 29.0, 24.0],
        [28.0, 28.5, 29.5, 31.0, 33.0, 35.0, 36.0],
    ],
)
def test_state_invariants_across_sequences(
    fat_values: list[float],
    rules: RulesConfig,
) -> None:
    state = GameState(character=make_character(), bosses=())
    history: dict[Metric, list[Measurement]] = {Metric.FAT: []}
    prev_best_d: float | None = None
    start = date(2026, 12, 1)

    for i, val in enumerate(fat_values):
        d = start + timedelta(days=i * 3)
        history[Metric.FAT].append(ms(d, val, std_min=15.0, std_max=25.0))
        tr = process_inbody(state, history, d, rules)
        # 결정성 검증
        assert process_inbody(state, history, d, rules) == tr
        state = tr.state

        # 캐릭터 HP/보호막 범위 불변식
        assert 0 <= state.character.hp <= state.character.max_hp
        assert 0 <= state.character.shield <= state.character.max_shield

        for boss in state.bosses:
            if prev_best_d is not None:
                assert boss.best_d <= prev_best_d
            prev_best_d = boss.best_d
            if boss.status is BossStatus.ACTIVE:
                assert boss.current_hp >= 1


def test_improvement_only_never_damages_character(rules: RulesConfig) -> None:
    state = GameState(character=make_character(hp=100, shield=30), bosses=())
    history: dict[Metric, list[Measurement]] = {Metric.FAT: []}
    start = date(2026, 12, 1)

    for i, val in enumerate([32.0, 30.0, 28.0, 26.0, 24.0]):
        d = start + timedelta(days=i * 4)
        history[Metric.FAT].append(ms(d, val, std_min=15.0, std_max=25.0))
        state = process_inbody(state, history, d, rules).state
        assert state.character.hp == 100
        assert state.character.shield == 30
