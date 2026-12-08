from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import update
from sqlmodel import Session, select

from app.core.timeutil import local_date
from app.db.tables import BossInstance, CharacterTable
from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    Metric,
)
from app.domain.models import Boss, Character, GameState
from app.domain.rules_config import RulesConfig
from app.services.exceptions import ConcurrentUpdateError, NotFoundError


@dataclass(frozen=True)
class LoadedGameState:
    """Loaded GameState paired with DB concurrency and evaluation metadata."""

    state: GameState
    version: int
    last_evaluated_at: datetime | None
    sealed_on: date | None = None


def character_to_domain(row: CharacterTable) -> Character:
    return Character(
        hp=row.hp,
        max_hp=row.max_hp,
        shield=row.shield,
        max_shield=row.max_shield,
        status=CharacterStatus(row.status),
        phase=CharacterPhase(row.phase),
    )


def boss_to_domain(row: BossInstance) -> Boss:
    return Boss(
        boss_type=row.boss_type,
        metric=Metric(row.metric),
        direction=Direction(row.direction),
        tier=row.tier,
        max_hp=row.max_hp,
        current_hp=row.current_hp,
        attack=row.attack,
        initial_d=row.initial_d,
        best_d=row.best_d,
        regress_streak=row.regress_streak,
        status=BossStatus(row.status),
        revive_count=row.revive_count,
        crack_weeks=row.crack_weeks,
    )


class GameStateRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def create_initial(self, user_id: int, rules: RulesConfig) -> LoadedGameState:
        row = CharacterTable(
            user_id=user_id,
            hp=rules.character.max_hp,
            max_hp=rules.character.max_hp,
            shield=0,
            max_shield=rules.character.initial_max_shield,
            status=CharacterStatus.ACTIVE.value,
            phase=CharacterPhase.BATTLE.value,
            seal_weeks=0,
            version=1,
        )
        self.s.add(row)
        self.s.flush()
        return LoadedGameState(
            state=GameState(
                character=character_to_domain(row),
                bosses=(),
                seal_weeks=0,
            ),
            version=row.version,
            last_evaluated_at=row.last_evaluated_at,
        )

    def load(self, user_id: int) -> LoadedGameState:
        ch = self.s.exec(
            select(CharacterTable).where(CharacterTable.user_id == user_id)
        ).first()
        if ch is None:
            raise NotFoundError(f"Character not found for user_id={user_id}")
        boss_rows = self.s.exec(
            select(BossInstance)
            .where(BossInstance.user_id == user_id)
            .order_by(BossInstance.boss_type)
        ).all()
        state = GameState(
            character=character_to_domain(ch),
            bosses=tuple(boss_to_domain(b) for b in boss_rows),
            seal_weeks=ch.seal_weeks,
        )
        return LoadedGameState(
            state=state,
            version=ch.version,
            last_evaluated_at=ch.last_evaluated_at,
            sealed_on=ch.sealed_on,
        )

    def save(
        self,
        user_id: int,
        new_state: GameState,
        expected_version: int,
        *,
        last_evaluated_at: datetime | None = None,
        previous_state: GameState | None = None,
        now: datetime | None = None,
    ) -> int:
        c = new_state.character
        values: dict[str, object] = {
            "hp": c.hp,
            "max_hp": c.max_hp,
            "shield": c.shield,
            "max_shield": c.max_shield,
            "status": c.status.value,
            "phase": c.phase.value,
            "seal_weeks": new_state.seal_weeks,
            "version": expected_version + 1,
        }
        if last_evaluated_at is not None:
            values["last_evaluated_at"] = last_evaluated_at

        if c.phase is CharacterPhase.BATTLE:
            values["sealed_on"] = None
        elif (
            previous_state is None or previous_state.character.phase is not CharacterPhase.SEALED
        ) and now is not None:
            values["sealed_on"] = local_date(now)

        stmt = (
            update(CharacterTable)
            .where(
                CharacterTable.user_id == user_id,
                CharacterTable.version == expected_version,
            )
            .values(**values)
        )
        result = self.s.exec(stmt)
        if result.rowcount == 0:
            raise ConcurrentUpdateError(
                f"Optimistic lock conflict for user_id={user_id}, version={expected_version}"
            )

        existing_rows = {
            row.boss_type: row
            for row in self.s.exec(
                select(BossInstance).where(BossInstance.user_id == user_id)
            ).all()
        }
        prev_map = (
            {b.boss_type: b for b in previous_state.bosses}
            if previous_state is not None
            else {}
        )

        for boss in new_state.bosses:
            if previous_state is not None and prev_map.get(boss.boss_type) == boss:
                continue
            row = existing_rows.get(boss.boss_type)
            if boss.status is BossStatus.DEFEATED and (row is None or row.defeated_at is None):
                defeated_at = now
            elif boss.status is BossStatus.ACTIVE:
                defeated_at = None
            else:
                defeated_at = row.defeated_at if row else None
            if row is None:
                self.s.add(
                    BossInstance(
                        user_id=user_id,
                        boss_type=boss.boss_type,
                        metric=boss.metric.value,
                        direction=boss.direction.value,
                        tier=boss.tier,
                        max_hp=boss.max_hp,
                        current_hp=boss.current_hp,
                        attack=boss.attack,
                        initial_d=boss.initial_d,
                        best_d=boss.best_d,
                        regress_streak=boss.regress_streak,
                        status=boss.status.value,
                        revive_count=boss.revive_count,
                        crack_weeks=boss.crack_weeks,
                        defeated_at=defeated_at,
                    )
                )
            else:
                row.tier = boss.tier
                row.max_hp = boss.max_hp
                row.current_hp = boss.current_hp
                row.attack = boss.attack
                row.initial_d = boss.initial_d
                row.best_d = boss.best_d
                row.regress_streak = boss.regress_streak
                row.status = boss.status.value
                row.revive_count = boss.revive_count
                row.crack_weeks = boss.crack_weeks
                row.defeated_at = defeated_at

        self.s.flush()
        return expected_version + 1
