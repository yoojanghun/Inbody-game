from dataclasses import dataclass
from datetime import date

from app.domain.boss_factory import create_bosses
from app.domain.character_state import update_phase
from app.domain.combat import resolve_battle
from app.domain.enums import Metric
from app.domain.events import BossSpawned, DomainEvent
from app.domain.models import GameState, Measurement
from app.domain.rules_config import RulesConfig
from app.domain.trend import trend_pair


@dataclass(frozen=True)
class Transition:
    """Output of processing an InBody record through the pure domain pipeline."""

    state: GameState
    events: tuple[DomainEvent, ...]


def process_inbody(
    state: GameState,
    history: dict[Metric, list[Measurement]],
    new_date: date,
    rules: RulesConfig,
    *,
    first_record: bool | None = None,
) -> Transition:
    """Orchestrate trend calculation, boss spawn/battle, and phase transition."""
    pairs = {
        metric: trend_pair(ms, new_date, rules.trend.default_window_days)
        for metric, ms in history.items()
    }
    cur = {m: c for m, (c, _) in pairs.items() if c is not None}
    prev = {m: p for m, (_, p) in pairs.items() if p is not None}

    if not cur:
        return Transition(state=state, events=())

    events: list[DomainEvent] = []
    character = state.character
    bosses = state.bosses

    is_first = first_record if first_record is not None else (not bosses and not prev)
    if is_first:
        bosses = create_bosses(cur, rules)
        for boss in bosses:
            events.append(
                BossSpawned(
                    boss_type=boss.boss_type,
                    metric=boss.metric,
                    tier=boss.tier,
                    max_hp=boss.max_hp,
                )
            )
    else:
        battle = resolve_battle(character, bosses, cur, prev, rules)
        character = battle.character
        bosses = battle.bosses
        events.extend(battle.events)

    character, phase_events = update_phase(character, bosses)
    events.extend(phase_events)

    return Transition(
        state=GameState(
            character=character,
            bosses=bosses,
            seal_weeks=state.seal_weeks,
        ),
        events=tuple(events),
    )
