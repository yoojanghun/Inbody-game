from datetime import date, datetime, timedelta

from sqlmodel import Session

from app.db.repositories import Repos
from app.domain.character_state import update_phase
from app.domain.enums import CharacterPhase, StreakKind
from app.domain.events import DomainEvent, SealMaintained, TitleEarned
from app.domain.models import GameState
from app.domain.rules_config import RulesConfig
from app.domain.seal import WeekResult, judge_week, new_titles
from app.domain.trend import compute_trend


def run_weekly_judgement_for_user(
    session: Session,
    user_id: int,
    week_start: date,
    now: datetime,
    rules: RulesConfig,
) -> WeekResult | None:
    """Run idempotent weekly seal maintenance judgement for one user."""
    repos = Repos(session)
    if repos.judgements.exists(user_id, week_start):
        return None

    loaded = repos.game.load(user_id)
    if loaded.state.character.phase is not CharacterPhase.SEALED:
        return None

    week_end = week_start + timedelta(days=6)
    had_measurement = repos.inbody.has_measurement_in_range(user_id, week_start, week_end)

    trends = {}
    if had_measurement:
        history = repos.inbody.history(user_id, until=week_end, days=45)
        for metric, ms in history.items():
            tp = compute_trend(ms, as_of=week_end, window_days=rules.trend.default_window_days)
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

    return wr
