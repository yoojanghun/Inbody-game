from datetime import date, timedelta

from app.domain.rules_config import RulesConfig, StreakReward


def is_diligent(
    exercised: bool,
    meal_logged: bool,
    sleep_hours: float | None,
    rules: RulesConfig,
) -> bool:
    """Return True if at least N daily log categories are satisfied."""
    sleep_ok = sleep_hours is not None and sleep_hours >= rules.daily_log.min_sleep_hours
    completed = int(exercised) + int(meal_logged) + int(sleep_ok)
    return completed >= rules.daily_log.min_items_for_diligent_day


def diligence_run(days: set[date], as_of: date) -> tuple[int, date | None]:
    """Compute consecutive diligent days up to as_of (or yesterday if today not logged yet)."""
    d = as_of if as_of in days else as_of - timedelta(days=1)
    count = 0
    while d in days:
        count += 1
        d -= timedelta(days=1)
    return count, (d + timedelta(days=1) if count else None)


def eligible_streak_rewards(count: int, rules: RulesConfig) -> list[StreakReward]:
    """Return streak rewards unlocked at or below the current streak count."""
    return [r for r in rules.daily_log.streak_rewards if count >= r.days]
