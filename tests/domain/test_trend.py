import pytest

from app.domain.trend import compute_trend, trend_pair
from tests.conftest import day, ms


def test_empty_window_returns_none() -> None:
    assert compute_trend([], as_of=day(10), window_days=21) is None
    assert compute_trend(ms((0, 30)), as_of=day(21), window_days=21) is None


def test_window_includes_day_20_before() -> None:
    t = compute_trend(ms((0, 30), (20, 26)), as_of=day(20), window_days=21)
    assert t is not None
    assert (t.sample_count, t.value) == (2, pytest.approx(28.0))


def test_window_excludes_day_21_before() -> None:
    t = compute_trend(ms((0, 30), (21, 26)), as_of=day(21), window_days=21)
    assert t is not None
    assert (t.sample_count, t.value) == (1, pytest.approx(26.0))


def test_clustered_measurements_are_count_weighted() -> None:
    # 0, 1, 2일에 연속 측정 후 15일째 1회 측정 -> 개수 평균 (30+30+30+22)/4 = 28.0
    t = compute_trend(
        ms((0, 30), (1, 30), (2, 30), (15, 22)),
        as_of=day(15),
        window_days=21,
    )
    assert t is not None
    assert (t.sample_count, t.value) == (4, pytest.approx(28.0))


def test_unordered_input_and_future_dates_ignored() -> None:
    records = ms((10, 26), (0, 30), (25, 10))  # 25일은 미래 기록
    t = compute_trend(records, as_of=day(10), window_days=21)
    assert t is not None
    assert (t.sample_count, t.value) == (2, pytest.approx(28.0))


def test_trend_pair_first_and_second_measurement() -> None:
    cur1, prev1 = trend_pair(ms((0, 30)), new_date=day(0), window_days=21)
    assert cur1 is not None and cur1.sample_count == 1
    assert prev1 is None

    cur2, prev2 = trend_pair(ms((0, 30), (7, 26)), new_date=day(7), window_days=21)
    assert cur2 is not None and cur2.value == pytest.approx(28.0)
    assert prev2 is not None and prev2.value == pytest.approx(30.0)
