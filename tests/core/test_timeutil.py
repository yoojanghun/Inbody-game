from datetime import UTC, date, datetime

from app.core.timeutil import (
    KST,
    eligible_completed_week_start,
    last_completed_week_start,
    local_date,
    next_allowed_dispatch_time,
    week_start_of,
)


def test_utc_to_kst_week_boundary() -> None:
    # 일요일 14:59:59 UTC == 일요일 23:59:59 KST (2026-12-06 일요일 -> 주 시작 2026-11-30)
    sun_late = datetime(2026, 12, 6, 14, 59, 59, tzinfo=UTC)
    assert local_date(sun_late) == date(2026, 12, 6)
    assert week_start_of(local_date(sun_late)) == date(2026, 11, 30)

    # 일요일 15:00:00 UTC == 월요일 00:00:00 KST (2026-12-07 월요일 -> 다음 주)
    mon_zero = datetime(2026, 12, 6, 15, 0, 0, tzinfo=UTC)
    assert local_date(mon_zero) == date(2026, 12, 7)
    assert week_start_of(local_date(mon_zero)) == date(2026, 12, 7)


def test_monday_0009_vs_0010_grace_and_year_boundary() -> None:
    mon_0009 = datetime(2026, 12, 7, 0, 9, tzinfo=KST)
    mon_0010 = datetime(2026, 12, 7, 0, 10, tzinfo=KST)

    assert last_completed_week_start(mon_0010) == date(2026, 11, 30)
    assert eligible_completed_week_start(mon_0009) == date(2026, 11, 23)
    assert eligible_completed_week_start(mon_0010) == date(2026, 11, 30)

    # 연말·연초 경계: 2026-12-31(목) ~ 2027-01-03(일) -> week_start는 2026-12-28(월)
    assert week_start_of(date(2026, 12, 31)) == date(2026, 12, 28)
    assert week_start_of(date(2027, 1, 1)) == date(2026, 12, 28)


def test_quiet_hours_deferral() -> None:
    night = datetime(2026, 12, 7, 23, 0, tzinfo=KST)
    assert next_allowed_dispatch_time(night).astimezone(KST) == datetime(
        2026, 12, 8, 8, 0, tzinfo=KST
    )
    early = datetime(2026, 12, 8, 3, 0, tzinfo=KST)
    assert next_allowed_dispatch_time(early).astimezone(KST) == datetime(
        2026, 12, 8, 8, 0, tzinfo=KST
    )
    daytime = datetime(2026, 12, 8, 10, 0, tzinfo=KST)
    assert next_allowed_dispatch_time(daytime) == daytime
