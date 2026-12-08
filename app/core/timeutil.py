from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


def local_date(now_utc: datetime, tz: ZoneInfo = KST) -> date:
    """Convert a timezone-aware datetime to a local date in tz (default KST)."""
    return now_utc.astimezone(tz).date()


def local_datetime(now_utc: datetime, tz: ZoneInfo = KST) -> datetime:
    """Convert a timezone-aware datetime to a local datetime in tz (default KST)."""
    return now_utc.astimezone(tz)


def week_start_of(d: date) -> date:
    """Return the Monday date of the week containing d."""
    return d - timedelta(days=d.weekday())


def week_end_of(week_start: date) -> date:
    """Return the Sunday date of the week starting at week_start."""
    return week_start + timedelta(days=6)


def last_completed_week_start(now_utc: datetime, tz: ZoneInfo = KST) -> date:
    """Return the Monday date of the most recently completed Mon-Sun week."""
    return week_start_of(local_date(now_utc, tz)) - timedelta(days=7)


def eligible_completed_week_start(
    now_utc: datetime,
    tz: ZoneInfo = KST,
    grace_minutes: int = 10,
) -> date:
    """Return last completed week_start after applying cron boundary grace minutes."""
    return last_completed_week_start(now_utc - timedelta(minutes=grace_minutes), tz=tz)


def next_allowed_dispatch_time(
    now_utc: datetime,
    quiet_start: int = 22,
    quiet_end: int = 8,
    tz: ZoneInfo = KST,
) -> datetime:
    """Defer timestamps in quiet hours [quiet_start, quiet_end) to quiet_end KST (in UTC)."""
    dt_local = now_utc.astimezone(tz)
    hour = dt_local.hour
    if hour >= quiet_start:
        next_day = dt_local.date() + timedelta(days=1)
        allowed_local = datetime(
            next_day.year, next_day.month, next_day.day, quiet_end, 0, 0, tzinfo=tz
        )
        return allowed_local.astimezone(ZoneInfo("UTC"))
    if hour < quiet_end:
        same_day = dt_local.date()
        allowed_local = datetime(
            same_day.year, same_day.month, same_day.day, quiet_end, 0, 0, tzinfo=tz
        )
        return allowed_local.astimezone(ZoneInfo("UTC"))
    return now_utc
