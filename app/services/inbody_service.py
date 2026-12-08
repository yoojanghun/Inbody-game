from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlmodel import Session

from app.db.repositories import Repos
from app.db.tables import InBodyRecord
from app.domain.events import BossDefeated, DomainEvent, TitleEarned
from app.domain.models import GameState
from app.domain.pipeline import Transition, process_inbody
from app.domain.rules_config import RulesConfig
from app.services.exceptions import ConflictError, ValidationError


@dataclass(frozen=True)
class InBodyInput:
    measured_on: date
    skeletal_muscle_kg: float
    body_fat_pct: float
    visceral_fat_level: int
    muscle_std_min: float
    muscle_std_max: float
    fat_std_min: float
    fat_std_max: float


@dataclass(frozen=True)
class InBodyResult:
    state: GameState
    events: tuple[DomainEvent, ...]
    evaluated: bool
    version: int


def local_date(dt: datetime, tz_name: str) -> date:
    """Convert a timezone-aware (or naive UTC) datetime to local date."""
    return dt.astimezone(ZoneInfo(tz_name)).date()


def validate_inbody(payload: InBodyInput, today: date, rules: RulesConfig) -> None:
    """Validate InBody input ranges, standard bounds, and non-future date."""
    if payload.measured_on > today:
        raise ValidationError("measured_on cannot be in the future.")

    v = rules.inbody
    if not (
        v.skeletal_muscle_mass_kg.min
        <= payload.skeletal_muscle_kg
        <= v.skeletal_muscle_mass_kg.max
    ):
        raise ValidationError("skeletal_muscle_kg is out of allowed range.")
    if not (v.body_fat_percentage.min <= payload.body_fat_pct <= v.body_fat_percentage.max):
        raise ValidationError("body_fat_pct is out of allowed range.")
    if not (v.visceral_fat_level.min <= payload.visceral_fat_level <= v.visceral_fat_level.max):
        raise ValidationError("visceral_fat_level is out of allowed range.")
    if payload.muscle_std_min <= 0 or payload.muscle_std_min >= payload.muscle_std_max:
        raise ValidationError("Invalid skeletal muscle standard range.")
    if payload.fat_std_min <= 0 or payload.fat_std_min >= payload.fat_std_max:
        raise ValidationError("Invalid body fat standard range.")


def _event_with_dedupe(
    ev: DomainEvent,
    boss_revives: dict[str, int],
) -> tuple[DomainEvent, str | None]:
    if isinstance(ev, BossDefeated):
        revive_count = boss_revives.get(ev.boss_type, 0)
        return ev, f"defeat:{ev.boss_type}:{revive_count}"
    if isinstance(ev, TitleEarned):
        return ev, f"title:{ev.title}"
    return ev, None


def record_inbody(
    session: Session,
    user_id: int,
    payload: InBodyInput,
    now: datetime,
    rules: RulesConfig,
    *,
    process_fn: Callable[..., Transition] = process_inbody,
) -> InBodyResult:
    """Record an InBody measurement and run the domain pipeline in one transaction."""
    today = local_date(now, rules.seal.timezone)
    validate_inbody(payload, today=today, rules=rules)

    repos = Repos(session)
    latest_date = repos.inbody.latest_date(user_id)
    if latest_date is not None and payload.measured_on < latest_date:
        raise ConflictError(
            f"measured_on ({payload.measured_on}) cannot be earlier "
            f"than latest record ({latest_date}).",
            code="BACKDATED_MEASUREMENT",
        )
    loaded = repos.game.load(user_id)

    record = InBodyRecord(
        user_id=user_id,
        measured_on=payload.measured_on,
        skeletal_muscle_kg=payload.skeletal_muscle_kg,
        body_fat_pct=payload.body_fat_pct,
        visceral_fat_level=payload.visceral_fat_level,
        muscle_std_min=payload.muscle_std_min,
        muscle_std_max=payload.muscle_std_max,
        fat_std_min=payload.fat_std_min,
        fat_std_max=payload.fat_std_max,
        visceral_std_min=1.0,
        visceral_std_max=float(rules.inbody.visceral_fat_normal_max),
    )
    repos.inbody.upsert(user_id, record)

    # 당일 재입력 정책: 이미 오늘 평가되었다면 기록만 갱신하고 전투는 재실행하지 않음
    if (
        loaded.last_evaluated_at is not None
        and local_date(loaded.last_evaluated_at, rules.seal.timezone) == payload.measured_on
    ):
        return InBodyResult(
            state=loaded.state,
            events=(),
            evaluated=False,
            version=loaded.version,
        )

    history = repos.inbody.history(user_id, until=payload.measured_on, days=45)
    first_record = repos.inbody.count(user_id) == 1

    transition = process_fn(
        loaded.state,
        history,
        payload.measured_on,
        rules,
        first_record=first_record,
    )

    new_version = repos.game.save(
        user_id,
        transition.state,
        expected_version=loaded.version,
        last_evaluated_at=now,
        previous_state=loaded.state,
        now=now,
    )

    boss_revives = {b.boss_type: b.revive_count for b in transition.state.bosses}
    event_items = [_event_with_dedupe(ev, boss_revives) for ev in transition.events]
    inserted = repos.events.add_all(user_id, event_items, now)
    for ev in inserted:
        if isinstance(ev, TitleEarned):
            repos.titles.grant(user_id, ev.title, now)

    return InBodyResult(
        state=transition.state,
        events=transition.events,
        evaluated=True,
        version=new_version,
    )
