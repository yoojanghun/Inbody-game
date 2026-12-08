from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Column, Index, String, UniqueConstraint, text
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
    timezone: str = Field(default="Asia/Seoul", max_length=64)
    created_at: datetime = Field(default_factory=utc_now)


class InBodyRecord(SQLModel, table=True):
    __tablename__ = "inbody_records"
    __table_args__ = (
        UniqueConstraint("user_id", "measured_on", name="uq_inbody_user_date"),
        Index("ix_inbody_user_measured_on", "user_id", "measured_on"),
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
    __table_args__ = (
        CheckConstraint("hp >= 0", name="ck_character_hp_non_negative"),
        CheckConstraint("shield >= 0", name="ck_character_shield_non_negative"),
        CheckConstraint("status IN ('active', 'exhausted')", name="ck_character_status"),
        CheckConstraint("phase IN ('battle', 'sealed')", name="ck_character_phase"),
        Index("ix_character_phase_sealed_on", "phase", "sealed_on"),
    )

    user_id: int = Field(foreign_key="users.id", primary_key=True)
    hp: int = Field(default=100)
    max_hp: int = Field(default=100)
    shield: int = Field(default=0)
    max_shield: int = Field(default=30)
    status: str = Field(
        default=CharacterStatus.ACTIVE.value,
        sa_column=Column(String(16), nullable=False),
    )
    phase: str = Field(
        default=CharacterPhase.BATTLE.value,
        sa_column=Column(String(16), nullable=False),
    )
    seal_weeks: int = Field(default=0)
    sealed_on: date | None = Field(default=None)
    last_evaluated_at: datetime | None = Field(default=None)
    version: int = Field(default=1)


class BossInstance(SQLModel, table=True):
    __tablename__ = "boss_instances"
    __table_args__ = (
        UniqueConstraint("user_id", "boss_type", name="uq_boss_user_type"),
        CheckConstraint("current_hp >= 0", name="ck_boss_hp_non_negative"),
        CheckConstraint("metric IN ('muscle', 'fat', 'visceral')", name="ck_boss_metric"),
        CheckConstraint("direction IN ('below', 'above')", name="ck_boss_direction"),
        CheckConstraint("status IN ('active', 'defeated', 'cracked')", name="ck_boss_status"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    boss_type: str = Field(max_length=64)
    metric: str = Field(
        default=Metric.FAT.value,
        sa_column=Column(String(16), nullable=False),
    )
    direction: str = Field(
        default=Direction.ABOVE.value,
        sa_column=Column(String(16), nullable=False),
    )
    tier: int
    max_hp: int
    current_hp: int
    attack: int
    initial_d: float
    best_d: float
    regress_streak: int = Field(default=0)
    status: str = Field(
        default=BossStatus.ACTIVE.value,
        sa_column=Column(String(16), nullable=False),
    )
    revive_count: int = Field(default=0)
    crack_weeks: int = Field(default=0)
    created_at: datetime = Field(default_factory=utc_now)
    defeated_at: datetime | None = Field(default=None)


class ActivityLog(SQLModel, table=True):
    __tablename__ = "activity_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "log_date", name="uq_activity_user_date"),
        Index("ix_activity_user_log_date", "user_id", "log_date"),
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
        CheckConstraint("kind IN ('diligence', 'seal_maintain')", name="ck_streak_kind"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    kind: str = Field(
        default=StreakKind.DILIGENCE.value,
        sa_column=Column(String(32), nullable=False),
    )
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
        CheckConstraint(
            "result IN ('maintained', 'crack_warning', 'revived', 'skipped')",
            name="ck_judgement_result",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    week_start: date = Field(index=True)
    result: str = Field(
        default=JudgementResult.MAINTAINED.value,
        sa_column=Column(String(32), nullable=False),
    )
    created_at: datetime = Field(default_factory=utc_now)


class Event(SQLModel, table=True):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_event_user_created_at", "user_id", "created_at"),
        Index(
            "uq_event_user_dedupe_key",
            "user_id",
            "dedupe_key",
            unique=True,
            sqlite_where=text("dedupe_key IS NOT NULL"),
            postgresql_where=text("dedupe_key IS NOT NULL"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    type: str = Field(max_length=64, index=True)
    dedupe_key: str | None = Field(default=None, max_length=128)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utc_now)


class Notification(SQLModel, table=True):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notification_sent_scheduled", "sent_at", "scheduled_for"),
        Index(
            "uq_notification_user_dedupe_key",
            "user_id",
            "dedupe_key",
            unique=True,
            sqlite_where=text("dedupe_key IS NOT NULL"),
            postgresql_where=text("dedupe_key IS NOT NULL"),
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    kind: str = Field(max_length=32, index=True)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    scheduled_for: datetime
    sent_at: datetime | None = Field(default=None)
    attempts: int = Field(default=0)
    read_at: datetime | None = Field(default=None)
    dedupe_key: str | None = Field(default=None, max_length=128)
    created_at: datetime = Field(default_factory=utc_now)


class NotificationSetting(SQLModel, table=True):
    __tablename__ = "notification_settings"
    __table_args__ = (
        UniqueConstraint("user_id", "kind", name="uq_notif_setting_user_kind"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    kind: str = Field(max_length=32)
    enabled: bool = Field(default=True)


class JobRun(SQLModel, table=True):
    __tablename__ = "job_runs"

    id: int | None = Field(default=None, primary_key=True)
    job_name: str = Field(max_length=64, index=True)
    started_at: datetime
    finished_at: datetime | None = Field(default=None)
    ok_count: int = Field(default=0)
    failed_count: int = Field(default=0)
    error: str | None = Field(default=None, max_length=500)
