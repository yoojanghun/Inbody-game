from collections.abc import Sequence
from dataclasses import dataclass, replace

from app.domain.boss_factory import make_boss
from app.domain.enums import BossStatus, JudgementResult, Metric
from app.domain.events import (
    BossRevived,
    CrackWarning,
    DomainEvent,
    SealMaintained,
    WeekSkipped,
)
from app.domain.models import Boss, TrendPoint
from app.domain.rules_config import MaintenanceTitle, RulesConfig
from app.domain.standard_range import directional_d


@dataclass(frozen=True)
class WeekResult:
    """Outcome of a weekly seal maintenance judgement."""

    result: JudgementResult
    bosses: tuple[Boss, ...]
    seal_weeks: int
    events: tuple[DomainEvent, ...]


def judge_week(
    bosses: Sequence[Boss],
    trends: dict[Metric, TrendPoint],
    had_measurement: bool,
    seal_weeks: int,
    rules: RulesConfig,
) -> WeekResult:
    """Evaluate weekly seal maintenance, crack warnings, or boss revival."""
    if not had_measurement:
        return WeekResult(
            result=JudgementResult.SKIPPED,
            bosses=tuple(bosses),
            seal_weeks=seal_weeks,
            events=(WeekSkipped(),),
        )

    new_bosses: list[Boss] = []
    events: list[DomainEvent] = []
    any_revived = False
    any_cracked = False

    for boss in sorted(bosses, key=lambda b: b.boss_type):
        if boss.metric not in trends:
            new_bosses.append(boss)
            continue

        d = directional_d(boss.direction, trends[boss.metric])
        if d <= 0:
            new_bosses.append(
                replace(boss, status=BossStatus.DEFEATED, crack_weeks=0)
            )
            continue

        next_crack_weeks = boss.crack_weeks + 1
        if next_crack_weeks >= rules.seal.revival_consecutive_weeks:
            spec = rules.boss_spec_by_type(boss.boss_type)
            if spec is None:
                raise ValueError(f"Unknown boss_type in catalog: {boss.boss_type}")
            revived = make_boss(
                spec=spec,
                d0=d,
                rules=rules,
                revive_count=boss.revive_count + 1,
            )
            new_bosses.append(revived)
            events.append(
                BossRevived(
                    boss_type=revived.boss_type,
                    revive_count=revived.revive_count,
                    max_hp=revived.max_hp,
                )
            )
            any_revived = True
        else:
            new_bosses.append(
                replace(
                    boss,
                    status=BossStatus.CRACKED,
                    crack_weeks=next_crack_weeks,
                )
            )
            events.append(
                CrackWarning(boss_type=boss.boss_type, crack_weeks=next_crack_weeks)
            )
            any_cracked = True

    if any_revived:
        return WeekResult(
            result=JudgementResult.REVIVED,
            bosses=tuple(new_bosses),
            seal_weeks=0,
            events=tuple(events),
        )
    if any_cracked:
        return WeekResult(
            result=JudgementResult.CRACK_WARNING,
            bosses=tuple(new_bosses),
            seal_weeks=seal_weeks,
            events=tuple(events),
        )

    next_weeks = seal_weeks + 1
    events.append(SealMaintained(seal_weeks=next_weeks))
    return WeekResult(
        result=JudgementResult.MAINTAINED,
        bosses=tuple(new_bosses),
        seal_weeks=next_weeks,
        events=tuple(events),
    )


def new_titles(
    count: int,
    milestones: Sequence[MaintenanceTitle],
    owned: set[str],
) -> list[str]:
    """Return newly earned maintenance titles not yet owned."""
    return [m.title for m in milestones if count >= m.weeks and m.title not in owned]
