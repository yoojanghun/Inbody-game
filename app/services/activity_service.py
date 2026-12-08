from dataclasses import dataclass, replace
from datetime import date, datetime

from sqlmodel import Session

from app.db.repositories import Repos
from app.db.tables import ActivityLog
from app.domain.enums import StreakKind
from app.domain.events import DomainEvent, ShieldBonus, TitleEarned
from app.domain.models import GameState
from app.domain.rules_config import RulesConfig
from app.domain.streaks import diligence_run, eligible_streak_rewards, is_diligent


@dataclass(frozen=True)
class ActivityInput:
    log_date: date
    exercised: bool = False
    exercise_minutes: int = 0
    meal_logged: bool = False
    sleep_hours: float = 0.0


@dataclass(frozen=True)
class ActivityResult:
    is_diligent: bool
    streak_count: int
    streak_start: date | None
    shield_bonus_applied: int
    earned_titles: tuple[str, ...]


def log_activity(
    session: Session,
    user_id: int,
    payload: ActivityInput,
    now: datetime,
    rules: RulesConfig,
) -> ActivityResult:
    """Log daily exercise/meal/sleep and grant streak rewards idempotently."""
    repos = Repos(session)
    diligent = is_diligent(
        payload.exercised,
        payload.meal_logged,
        payload.sleep_hours,
        rules,
    )
    repos.activity.upsert(
        ActivityLog(
            user_id=user_id,
            log_date=payload.log_date,
            exercised=payload.exercised,
            exercise_minutes=payload.exercise_minutes,
            meal_logged=payload.meal_logged,
            sleep_hours=payload.sleep_hours,
            is_diligent=diligent,
        )
    )

    days = repos.activity.diligent_days(user_id, until=payload.log_date, days=90)
    count, start_date = diligence_run(days, payload.log_date)
    repos.activity.upsert_streak(user_id, StreakKind.DILIGENCE, count, payload.log_date)

    shield_bonus = 0
    earned_titles: list[str] = []

    if start_date is not None and count > 0:
        rewards = eligible_streak_rewards(count, rules)
        event_items: list[tuple[DomainEvent, str | None]] = []
        for reward in rewards:
            if reward.type == "shield":
                ev = ShieldBonus(
                    days=reward.days,
                    amount=int(reward.value),
                    streak_start=start_date.isoformat(),
                )
                key = f"diligence:{start_date.isoformat()}:{reward.days}"
                event_items.append((ev, key))
            elif reward.type == "title":
                ev = TitleEarned(title=str(reward.value))
                key = f"title:{reward.value}"
                event_items.append((ev, key))

        inserted = repos.events.add_all(user_id, event_items, now)
        for ev in inserted:
            if isinstance(ev, ShieldBonus):
                loaded = repos.game.load(user_id)
                c = loaded.state.character
                new_shield = min(c.max_shield, c.shield + ev.amount)
                new_state = GameState(
                    character=replace(c, shield=new_shield),
                    bosses=loaded.state.bosses,
                    seal_weeks=loaded.state.seal_weeks,
                )
                repos.game.save(
                    user_id,
                    new_state,
                    expected_version=loaded.version,
                    previous_state=loaded.state,
                    now=now,
                )
                shield_bonus += ev.amount
            elif isinstance(ev, TitleEarned) and repos.titles.grant(
                user_id, ev.title, now
            ):
                earned_titles.append(ev.title)

    return ActivityResult(
        is_diligent=diligent,
        streak_count=count,
        streak_start=start_date,
        shield_bonus_applied=shield_bonus,
        earned_titles=tuple(earned_titles),
    )
