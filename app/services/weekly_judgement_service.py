import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, func, select

from app.config import get_rules
from app.core.timeutil import (
    KST,
    eligible_completed_week_start,
    next_allowed_dispatch_time,
    week_end_of,
    week_start_of,
)
from app.db.repositories import Repos
from app.db.session import session_scope
from app.db.tables import CharacterTable, WeeklyJudgement
from app.domain.character_state import update_phase
from app.domain.enums import CharacterPhase, StreakKind
from app.domain.events import DomainEvent, SealMaintained, TitleEarned
from app.domain.models import GameState
from app.domain.rules_config import RulesConfig
from app.domain.seal import WeekResult, judge_week, new_titles
from app.domain.trend import compute_trend
from app.services.exceptions import ConcurrentUpdateError

logger = logging.getLogger("inbody_rpg.weekly_judgement")


@dataclass(frozen=True)
class JobSummary:
    ok: int
    failed: int


def run_weekly_judgement_for_user(
    session: Session,
    user_id: int,
    week_start: date,
    now: datetime,
    rules: RulesConfig,
    *,
    notify: bool = True,
) -> WeekResult | None:
    """Run idempotent weekly seal maintenance judgement for one user."""
    repos = Repos(session)
    if repos.judgements.exists(user_id, week_start):
        return None

    loaded = repos.game.load(user_id)
    if loaded.state.character.phase is not CharacterPhase.SEALED:
        return None

    week_end = week_end_of(week_start)
    had_measurement = repos.inbody.has_measurement_in_range(user_id, week_start, week_end)

    trends = {}
    if had_measurement:
        history = repos.inbody.history(user_id, until=week_end, days=45)
        for metric, ms in history.items():
            tp = compute_trend(
                ms,
                as_of=week_end,
                window_days=rules.trend.default_window_days,
            )
            if tp is not None:
                trends[metric] = tp

    wr = judge_week(
        loaded.state.bosses,
        trends,
        had_measurement=had_measurement,
        seal_weeks=loaded.state.seal_weeks,
        rules=rules,
    )
    next_char, phase_events = update_phase(loaded.state.character, wr.bosses)
    next_state = GameState(
        character=next_char,
        bosses=wr.bosses,
        seal_weeks=wr.seal_weeks,
    )

    repos.game.save(
        user_id,
        next_state,
        expected_version=loaded.version,
        previous_state=loaded.state,
        now=now,
    )
    repos.judgements.add(user_id, week_start, wr.result, now)
    repos.activity.upsert_streak(user_id, StreakKind.SEAL_MAINTAIN, wr.seal_weeks, week_end)

    owned = repos.titles.owned_codes(user_id)
    titles = new_titles(wr.seal_weeks, rules.seal.maintenance_titles, owned)

    event_items: list[tuple[DomainEvent, str | None]] = []
    for ev in (*wr.events, *phase_events):
        if isinstance(ev, SealMaintained):
            event_items.append((ev, f"week:{week_start.isoformat()}"))
        else:
            event_items.append((ev, None))
    for title in titles:
        event_items.append((TitleEarned(title=title), f"title:{title}"))

    inserted = repos.events.add_all(user_id, event_items, now)
    for ev in inserted:
        if isinstance(ev, TitleEarned):
            repos.titles.grant(user_id, ev.title, now)

    if notify:
        scheduled_for = next_allowed_dispatch_time(
            now,
            quiet_start=rules.notifications.quiet_hours_start,
            quiet_end=rules.notifications.quiet_hours_end,
            tz=KST,
        )
        repos.notifications.enqueue(
            user_id=user_id,
            kind="SEAL_RESULT",
            payload={
                "week_start": week_start.isoformat(),
                "result": wr.result.value,
                "seal_weeks": wr.seal_weeks,
            },
            scheduled_for=scheduled_for,
            dedupe_key=f"judge:{week_start.isoformat()}",
            now=now,
        )

    return wr


def pending_user_ids(
    session: Session,
    target_week_start: date,
    limit: int = 500,
) -> list[int]:
    """Find sealed users whose sealed_on < target_week_start and have no judgement yet."""
    judged_subq = select(WeeklyJudgement.user_id).where(
        WeeklyJudgement.week_start == target_week_start
    )
    stmt = (
        select(CharacterTable.user_id)
        .where(
            CharacterTable.phase == CharacterPhase.SEALED.value,
            CharacterTable.sealed_on.is_not(None),
            CharacterTable.sealed_on < target_week_start,
            CharacterTable.user_id.not_in(judged_subq),
        )
        .limit(limit)
    )
    return list(session.exec(stmt).all())


def count_missing_weekly_judgements(
    session: Session,
    target_week_start: date,
) -> int:
    """Monitoring query: count eligible sealed users missing a judgement for target week."""
    judged_subq = select(WeeklyJudgement.user_id).where(
        WeeklyJudgement.week_start == target_week_start
    )
    res = session.exec(
        select(func.count())
        .select_from(CharacterTable)
        .where(
            CharacterTable.phase == CharacterPhase.SEALED.value,
            CharacterTable.sealed_on.is_not(None),
            CharacterTable.sealed_on < target_week_start,
            CharacterTable.user_id.not_in(judged_subq),
        )
    ).one()
    return int(res)


def pending_weeks(
    session: Session,
    user_id: int,
    sealed_on: date,
    up_to_week_start: date,
) -> list[date]:
    """Return missing week_start dates from first full week after sealed_on up to target."""
    first_full_week = week_start_of(sealed_on) + timedelta(days=7)
    if first_full_week > up_to_week_start:
        return []

    existing = set(
        session.exec(
            select(WeeklyJudgement.week_start).where(
                WeeklyJudgement.user_id == user_id,
                WeeklyJudgement.week_start >= first_full_week,
                WeeklyJudgement.week_start <= up_to_week_start,
            )
        ).all()
    )

    out: list[date] = []
    cur = first_full_week
    while cur <= up_to_week_start:
        if cur not in existing:
            out.append(cur)
        cur += timedelta(days=7)
    return out


def judge_pending_weeks(
    session_factory: Callable[[], AbstractContextManager[Session]],
    user_id: int,
    up_to_week_start: date,
    now: datetime,
    rules: RulesConfig,
) -> int:
    """Judge all missing weeks for one user in chronological order, 1 tx per week."""
    with session_factory() as s:
        loaded = Repos(s).game.load(user_id)
        if (
            loaded.state.character.phase is not CharacterPhase.SEALED
            or loaded.sealed_on is None
        ):
            return 0
        weeks = pending_weeks(s, user_id, loaded.sealed_on, up_to_week_start)

    judged_count = 0
    for week in weeks:
        with session_factory() as s:
            loaded = Repos(s).game.load(user_id)
            if loaded.state.character.phase is not CharacterPhase.SEALED:
                break
            wr = run_weekly_judgement_for_user(
                s,
                user_id,
                week,
                now,
                rules,
                notify=(week == up_to_week_start),
            )
            if wr is not None:
                judged_count += 1
                if wr.result.value == "revived":
                    break
    return judged_count


def _with_retry(fn: Callable[[], int], times: int = 3) -> int:
    for attempt in range(times):
        try:
            return fn()
        except ConcurrentUpdateError:
            if attempt == times - 1:
                raise
    return 0


def run_weekly_judgements(
    now: datetime | None = None,
    *,
    session_factory: Callable[[], AbstractContextManager[Session]] = session_scope,
    rules: RulesConfig | None = None,
    target_week_start: date | None = None,
) -> JobSummary:
    """Batch runner for weekly judgements across all eligible sealed users."""
    started_at = now or datetime.now(UTC)
    cfg = rules or get_rules()
    target = target_week_start or eligible_completed_week_start(started_at, tz=KST)

    ok = 0
    failed = 0
    with session_factory() as s:
        user_ids = pending_user_ids(s, target)

    for uid in user_ids:
        try:
            _with_retry(
                lambda u=uid: judge_pending_weeks(session_factory, u, target, started_at, cfg),
                times=3,
            )
            ok += 1
        except Exception:
            logger.exception("weekly_judgement_failed user_id=%s week=%s", uid, target)
            failed += 1

    finished_at = now or datetime.now(UTC)
    with session_factory() as s:
        Repos(s).job_runs.record(
            job_name="weekly_judgement",
            started_at=started_at,
            finished_at=finished_at,
            ok_count=ok,
            failed_count=failed,
        )
    return JobSummary(ok=ok, failed=failed)
