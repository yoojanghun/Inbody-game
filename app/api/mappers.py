from dataclasses import asdict
from datetime import datetime

from app.api.schemas import BattleOut, BossOut, CharacterOut, EventOut, InBodyOut
from app.db.tables import InBodyRecord
from app.domain.events import (
    BossCountered,
    BossDamaged,
    BossDefeated,
    DomainEvent,
    RegressionWarning,
)
from app.domain.models import Boss, Character, TrendPoint
from app.domain.standard_range import directional_d, needed_change_to_range


def character_to_out(
    c: Character,
    *,
    seal_weeks: int = 0,
    diligence_streak: int = 0,
    titles: list[str] | None = None,
) -> CharacterOut:
    return CharacterOut(
        hp=c.hp,
        max_hp=c.max_hp,
        shield=c.shield,
        max_shield=c.max_shield,
        status=c.status,
        phase=c.phase,
        seal_weeks=seal_weeks,
        diligence_streak=diligence_streak,
        titles=titles or [],
    )


def boss_to_out(b: Boss, tp: TrendPoint | None = None) -> BossOut:
    cur_d: float | None = None
    needed: float | None = None
    if tp is not None:
        cur_d = directional_d(b.direction, tp)
        needed = needed_change_to_range(tp, b.direction)
    return BossOut(
        boss_type=b.boss_type,
        metric=b.metric,
        direction=b.direction,
        tier=b.tier,
        max_hp=b.max_hp,
        current_hp=b.current_hp,
        attack=b.attack,
        best_d=b.best_d,
        regress_streak=b.regress_streak,
        status=b.status,
        revive_count=b.revive_count,
        crack_weeks=b.crack_weeks,
        current_deviation=cur_d,
        needed_change_to_range=needed,
    )


def inbody_row_to_out(row: InBodyRecord) -> InBodyOut:
    return InBodyOut(
        measured_on=row.measured_on,
        skeletal_muscle_kg=row.skeletal_muscle_kg,
        body_fat_pct=row.body_fat_pct,
        visceral_fat_level=row.visceral_fat_level,
        muscle_std_min=row.muscle_std_min,
        muscle_std_max=row.muscle_std_max,
        fat_std_min=row.fat_std_min,
        fat_std_max=row.fat_std_max,
        visceral_std_min=row.visceral_std_min,
        visceral_std_max=row.visceral_std_max,
    )


def events_to_battle_out(events: tuple[DomainEvent, ...]) -> BattleOut:
    damaged: dict[str, int] = {}
    defeated: list[str] = []
    countered: dict[str, int] = {}
    warnings: list[str] = []
    for ev in events:
        if isinstance(ev, BossDamaged):
            damaged[ev.boss_type] = damaged.get(ev.boss_type, 0) + ev.damage
        elif isinstance(ev, BossDefeated):
            defeated.append(ev.boss_type)
        elif isinstance(ev, BossCountered):
            countered[ev.boss_type] = countered.get(ev.boss_type, 0) + ev.damage
        elif isinstance(ev, RegressionWarning):
            warnings.append(ev.boss_type)
    return BattleOut(
        damaged=damaged,
        defeated=defeated,
        countered=countered,
        warnings=warnings,
    )


def domain_event_to_out(ev: DomainEvent, now: datetime | None = None) -> EventOut:
    return EventOut(
        type=type(ev).__name__,
        payload=asdict(ev),
        created_at=now,
    )
