from datetime import date

import pytest

from app.domain.enums import Direction, Position
from app.domain.models import TrendPoint
from app.domain.standard_range import directional_d, evaluate, round_half_up, tier_of
from app.domain.trend import compute_trend, trend_pair
from tests.conftest import ms


@pytest.mark.parametrize(
    ("value", "std_min", "std_max", "expected_pos", "expected_d"),
    [
        (20.0, 15.0, 25.0, Position.IN_RANGE, 0.0),
        (15.0, 15.0, 25.0, Position.IN_RANGE, 0.0),
        (25.0, 15.0, 25.0, Position.IN_RANGE, 0.0),
        (30.0, 15.0, 25.0, Position.ABOVE, 0.2),
        (12.0, 15.0, 25.0, Position.BELOW, 0.2),
    ],
)
def test_evaluate_boundaries(
    value: float,
    std_min: float,
    std_max: float,
    expected_pos: Position,
    expected_d: float,
) -> None:
    dev = evaluate(value, std_min, std_max)
    assert dev.position == expected_pos
    assert dev.d == expected_d


@pytest.mark.parametrize(
    ("d", "expected_tier"),
    [
        (0.0, 0),
        (0.049999, 1),
        (0.05, 2),
        (0.099999, 2),
        (0.10, 3),
        (0.199999, 3),
        (0.20, 4),
        (0.349999, 4),
        (0.35, 5),
        (0.60, 5),
    ],
)
def test_tier_of_boundaries(d: float, expected_tier: int) -> None:
    assert tier_of(d) == expected_tier


def test_directional_d_ignores_opposite_direction() -> None:
    tp_below = TrendPoint(
        value=10.0,
        std_min=15.0,
        std_max=25.0,
        sample_count=2,
        as_of=date(2026, 12, 7),
    )
    assert directional_d(Direction.ABOVE, tp_below) == 0.0
    assert directional_d(Direction.BELOW, tp_below) == round((15.0 - 10.0) / 15.0, 6)


def test_round_half_up() -> None:
    assert round_half_up(2.5) == 3
    assert round_half_up(3.5) == 4
    assert round_half_up(2.49) == 2


def test_compute_trend_21_day_window_boundary() -> None:
    as_of = date(2026, 12, 21)
    measurements = [
        ms(date(2026, 11, 30), 40.0),  # 22일 전 (제외)
        ms(date(2026, 12, 1), 30.0),   # 정확히 21일 윈도우 시작일 (포함)
        ms(date(2026, 12, 21), 20.0, std_min=16.0, std_max=26.0),  # 최신 범위 사용
    ]
    tp = compute_trend(measurements, as_of=as_of, window_days=21)
    assert tp is not None
    assert tp.sample_count == 2
    assert tp.value == pytest.approx(25.0)
    assert tp.std_min == 16.0
    assert tp.std_max == 26.0


def test_compute_trend_empty_returns_none() -> None:
    assert compute_trend([], as_of=date(2026, 12, 7), window_days=21) is None


def test_trend_pair_recalculates_previous_without_storage() -> None:
    d1 = date(2026, 12, 1)
    d2 = date(2026, 12, 8)
    measurements = [ms(d1, 30.0), ms(d2, 26.0)]
    cur, prev = trend_pair(measurements, new_date=d2, window_days=21)
    assert cur is not None and cur.value == pytest.approx(28.0) and cur.sample_count == 2
    assert prev is not None and prev.value == pytest.approx(30.0) and prev.sample_count == 1
