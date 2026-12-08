import pytest

from app.domain.enums import Direction, Position
from app.domain.rules_config import RulesConfig
from app.domain.standard_range import (
    directional_d,
    display_stat,
    evaluate,
    round_half_up,
    tier_of,
)
from tests.conftest import trend


@pytest.mark.parametrize(
    ("value", "pos"),
    [
        (10.00, Position.IN_RANGE),
        (9.99, Position.BELOW),
        (25.00, Position.IN_RANGE),
        (25.01, Position.ABOVE),
    ],
)
def test_range_boundaries(value: float, pos: Position) -> None:
    assert evaluate(value, 10.0, 25.0).position is pos


@pytest.mark.parametrize(
    ("d", "tier"),
    [
        (0.0, 0),
        (0.0499, 1),
        (0.05, 2),
        (0.0999, 2),
        (0.10, 3),
        (0.1999, 3),
        (0.20, 4),
        (0.3499, 4),
        (0.35, 5),
        (0.60, 5),
    ],
)
def test_tier_boundaries(d: float, tier: int) -> None:
    assert tier_of(d) == tier


def test_visceral_fat_level_10() -> None:
    dev = evaluate(10, 1, 9)
    assert dev.position is Position.ABOVE
    assert dev.d == pytest.approx(0.111111, abs=1e-6)
    assert tier_of(dev.d) == 3


@pytest.mark.parametrize(
    ("std_min", "std_max"),
    [
        (20.0, 20.0),
        (25.0, 20.0),
        (0.0, 25.0),
        (-5.0, 25.0),
    ],
)
def test_invalid_range_raises_value_error(std_min: float, std_max: float) -> None:
    with pytest.raises(ValueError):
        evaluate(20.0, std_min, std_max)


def test_directional_d_ignores_opposite_direction() -> None:
    tp_below = trend(8.0, std=(10.0, 25.0))
    assert directional_d(Direction.ABOVE, tp_below) == 0.0
    assert directional_d(Direction.BELOW, tp_below) == 0.2


def test_round_half_up_and_display_stat(rules: RulesConfig) -> None:
    assert round_half_up(2.5) == 3
    assert round_half_up(3.5) == 4
    assert display_stat(0.0, rules) == 100
    assert display_stat(0.2, rules) == 60
    assert display_stat(0.6, rules) == 0
