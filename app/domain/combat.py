from collections.abc import Sequence
from dataclasses import dataclass, replace

from app.domain.character_state import take_damage
from app.domain.enums import BossStatus, CharacterStatus, Metric
from app.domain.events import (
    BossCountered,
    BossDamaged,
    BossDefeated,
    DomainEvent,
    RegressionWarning,
)
from app.domain.models import Boss, Character, TrendPoint
from app.domain.rules_config import RulesConfig
from app.domain.standard_range import directional_d, round_half_up


@dataclass(frozen=True)
class BattleResult:
    """Result of resolving one battle evaluation across all active bosses."""

    character: Character
    bosses: tuple[Boss, ...]
    events: tuple[DomainEvent, ...]


def apply_attack(boss: Boss, d: float) -> tuple[Boss, list[DomainEvent]]:
    """Apply player progress damage to a boss when best_d improves or metric enters range."""
    if d <= 0:
        return (
            replace(
                boss,
                current_hp=0,
                best_d=0.0,
                regress_streak=0,
                status=BossStatus.DEFEATED,
            ),
            [BossDefeated(boss_type=boss.boss_type)],
        )
    if d < boss.best_d:
        dmg = round_half_up(boss.max_hp * (boss.best_d - d) / boss.initial_d)
        hp = max(1, boss.current_hp - dmg)
        return (
            replace(boss, current_hp=hp, best_d=d),
            [BossDamaged(boss_type=boss.boss_type, damage=dmg, remaining_hp=hp)],
        )
    return boss, []


def apply_counter(
    boss: Boss,
    d_prev: float,
    d_cur: float,
    can_counter: bool,
) -> tuple[Boss, int, list[DomainEvent]]:
    """Evaluate boss counterattack on trend regression."""
    if d_cur - d_prev > 1e-9:
        if not can_counter:
            return boss, 0, []
        streak = boss.regress_streak + 1
        dmg = boss.attack * (streak - 1)
        events: list[DomainEvent] = (
            [RegressionWarning(boss_type=boss.boss_type)]
            if dmg == 0
            else [BossCountered(boss_type=boss.boss_type, damage=dmg)]
        )
        return replace(boss, regress_streak=streak), dmg, events
    return replace(boss, regress_streak=0), 0, []


def resolve_battle(
    character: Character,
    bosses: Sequence[Boss],
    cur: dict[Metric, TrendPoint],
    prev: dict[Metric, TrendPoint],
    rules: RulesConfig,  # noqa: ARG001 - kept for uniform engine signature
) -> BattleResult:
    """Resolve attacks and counterattacks deterministically across bosses."""
    updated_bosses: list[Boss] = []
    events: list[DomainEvent] = []

    for boss in sorted(bosses, key=lambda b: b.boss_type):
        if boss.status is not BossStatus.ACTIVE or boss.metric not in cur:
            updated_bosses.append(boss)
            continue

        tp_cur = cur[boss.metric]
        d_cur = directional_d(boss.direction, tp_cur)
        boss, ev_atk = apply_attack(boss, d_cur)
        events.extend(ev_atk)

        can_counter = (
            character.status is CharacterStatus.ACTIVE
            and tp_cur.sample_count >= 2
            and boss.metric in prev
        )
        if boss.status is BossStatus.ACTIVE and boss.metric in prev:
            d_prev = directional_d(boss.direction, prev[boss.metric])
            boss, dmg, ev_cnt = apply_counter(boss, d_prev, d_cur, can_counter)
            events.extend(ev_cnt)
            if dmg > 0:
                prev_status = character.status
                character, ev_dmg = take_damage(character, dmg)
                events.extend(ev_dmg)
                if (
                    prev_status is CharacterStatus.ACTIVE
                    and character.status is CharacterStatus.EXHAUSTED
                ):
                    boss = replace(boss, regress_streak=0)
                    updated_bosses = [
                        replace(b, regress_streak=0) for b in updated_bosses
                    ]

        if character.status is CharacterStatus.EXHAUSTED and boss.regress_streak != 0:
            boss = replace(boss, regress_streak=0)

        updated_bosses.append(boss)

    return BattleResult(
        character=character,
        bosses=tuple(updated_bosses),
        events=tuple(events),
    )
