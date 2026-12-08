from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.domain.enums import (
    BossStatus,
    CharacterPhase,
    CharacterStatus,
    Direction,
    JudgementResult,
    Metric,
    StreakKind,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=255)
    password_hash: str = Field(max_length=255)
    nickname: str = Field(max_length=50)
    sex: str | None = Field(default=None, max_length=16)
    created_at: datetime = Field(default_factory=utc_now)


class InBodyRecord(SQLModel, table=True):
    __tablename__ = "inbody_records"
    __table_args__ = (
        UniqueConstraint("user_id", "measured_on", name="uq_inbody_user_date"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    measured_on: date = Field(index=True)

    skeletal_muscle_kg: float
    body_fat_pct: float
    visceral_fat_level: int

    muscle_std_min: float
    muscle_std_max: float
    fat_std_min: float
    fat_std_max: float
    visceral_std_min: float = 1.0
    visceral_std_max: float = 9.0

    created_at: datetime = Field(default_factory=utc_now)


class CharacterTable(SQLModel, table=True):
    __tablename__ = "characters"

    user_id: int = Field(foreign_key="users.id", primary_key=True)
    hp: int = Field(default=100)
    max_hp: int = Field(default=100)
    shield: int = Field(default=0)
    max_shield: int = Field(default=30)
    status: CharacterStatus = Field(default=CharacterStatus.ACTIVE)
    phase: CharacterPhase = Field(default=CharacterPhase.BATTLE)
    last_evaluated_at: datetime | None = Field(default=None)
    version: int = Field(default=1)


class BossInstance(SQLModel, table=True):
    __tablename__ = "boss_instances"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    boss_type: str = Field(max_length=64)
    metric: Metric
    direction: Direction
    tier: int
    max_hp: int
    current_hp: int
    attack: int
    initial_d: float
    best_d: float
    regress_streak: int = Field(default=0)
    status: BossStatus = Field(default=BossStatus.ACTIVE)
    revive_count: int = Field(default=0)
    crack_weeks: int = Field(default=0)
    created_at: datetime = Field(default_factory=utc_now)
    defeated_at: datetime | None = Field(default=None)


class ActivityLog(SQLModel, table=True):
    __tablename__ = "activity_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "log_date", name="uq_activity_user_date"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    log_date: date = Field(index=True)
    exercised: bool = Field(default=False)
    exercise_minutes: int = Field(default=0)
    meal_logged: bool = Field(default=False)
    sleep_hours: float = Field(default=0.0)
    is_diligent: bool = Field(default=False)


class QuestCompletion(SQLModel, table=True):
    __tablename__ = "quest_completions"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "quest_code", "completed_on", name="uq_quest_user_code_date"
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    quest_code: str = Field(max_length=64)
    completed_on: date = Field(index=True)
    hp_restored: int


class Streak(SQLModel, table=True):
    __tablename__ = "streaks"
    __table_args__ = (
        UniqueConstraint("user_id", "kind", name="uq_streak_user_kind"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    kind: StreakKind
    current_count: int = Field(default=0)
    best_count: int = Field(default=0)
    updated_on: date | None = Field(default=None)


class UserTitle(SQLModel, table=True):
    __tablename__ = "user_titles"
    __table_args__ = (
        UniqueConstraint("user_id", "title_code", name="uq_title_user_code"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    title_code: str = Field(max_length=64)
    earned_at: datetime = Field(default_factory=utc_now)


class WeeklyJudgement(SQLModel, table=True):
    __tablename__ = "weekly_judgements"
    __table_args__ = (
        UniqueConstraint("user_id", "week_start", name="uq_judgement_user_week"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    week_start: date = Field(index=True)
    result: JudgementResult
    created_at: datetime = Field(default_factory=utc_now)


class Event(SQLModel, table=True):
    __tablename__ = "events"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    type: str = Field(max_length=64, index=True)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utc_now)
