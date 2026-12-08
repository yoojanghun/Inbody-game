from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlmodel import Session

from app.db.repositories import Repos
from app.domain.enums import Metric
from app.domain.models import Boss, Character
from app.domain.rules_config import RulesConfig
from app.domain.standard_range import display_stat, evaluate
from app.domain.trend import compute_trend
from app.services.inbody_service import local_date


@dataclass(frozen=True)
class SummaryCard:
    character: Character
    display_stats: dict[str, int]
    bosses: tuple[Boss, ...]
    seal_weeks: int
    titles: tuple[str, ...]
    recent_events: list[dict[str, Any]]


def get_summary_card(
    session: Session,
    user_id: int,
    now: datetime,
    rules: RulesConfig,
) -> SummaryCard:
    """Aggregate read-only character stats, bosses, titles, and recent events."""
    repos = Repos(session)
    loaded = repos.game.load(user_id)
    today = local_date(now, rules.seal.timezone)
    history = repos.inbody.history(user_id, until=today, days=45)

    stats: dict[str, int] = {"STR": 100, "CON": 100, "DEF": 100}
    metric_stat_keys = {
        Metric.MUSCLE: "STR",
        Metric.FAT: "CON",
        Metric.VISCERAL: "DEF",
    }
    for metric, key in metric_stat_keys.items():
        tp = compute_trend(
            history[metric],
            as_of=today,
            window_days=rules.trend.default_window_days,
        )
        if tp is not None:
            dev = evaluate(tp.value, tp.std_min, tp.std_max)
            stats[key] = display_stat(dev.d, rules)

    titles = tuple(sorted(repos.titles.owned_codes(user_id)))
    recent = [
        {"type": ev.type, "payload": ev.payload, "created_at": ev.created_at.isoformat()}
        for ev in repos.events.list_recent(user_id, limit=20)
    ]

    return SummaryCard(
        character=loaded.state.character,
        display_stats=stats,
        bosses=loaded.state.bosses,
        seal_weeks=loaded.state.seal_weeks,
        titles=titles,
        recent_events=recent,
    )
