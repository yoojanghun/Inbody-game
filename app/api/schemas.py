from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus, Direction, Metric


class StrictRequest(BaseModel):
    """Base request schema that rejects unknown fields."""

    model_config = ConfigDict(extra="forbid")


class SignupRequest(StrictRequest):
    email: str = Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    nickname: str = Field(min_length=1, max_length=50)
    sex: str | None = Field(default=None, max_length=16)


class LoginRequest(StrictRequest):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class DeleteAccountRequest(StrictRequest):
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    nickname: str
    sex: str | None
    created_at: datetime


class MetricStd(StrictRequest):
    min: float = Field(gt=0, le=100)
    max: float = Field(gt=0, le=100)

    @model_validator(mode="after")
    def check_order(self) -> "MetricStd":
        if self.min >= self.max:
            raise ValueError("min must be < max")
        return self


class InBodyCreate(StrictRequest):
    measured_on: date
    skeletal_muscle_kg: float = Field(ge=5, le=80)
    body_fat_pct: float = Field(ge=2, le=60)
    visceral_fat_level: int = Field(ge=1, le=30)
    muscle_std: MetricStd
    fat_std: MetricStd


class InBodyOut(BaseModel):
    measured_on: date
    skeletal_muscle_kg: float
    body_fat_pct: float
    visceral_fat_level: int
    muscle_std_min: float
    muscle_std_max: float
    fat_std_min: float
    fat_std_max: float
    visceral_std_min: float
    visceral_std_max: float


class CharacterOut(BaseModel):
    hp: int
    max_hp: int
    shield: int
    max_shield: int
    status: CharacterStatus
    phase: CharacterPhase
    seal_weeks: int = 0
    diligence_streak: int = 0
    titles: list[str] = Field(default_factory=list)


class BossOut(BaseModel):
    boss_type: str
    metric: Metric
    direction: Direction
    tier: int
    max_hp: int
    current_hp: int
    attack: int
    best_d: float
    regress_streak: int
    status: BossStatus
    revive_count: int
    crack_weeks: int
    current_deviation: float | None = None
    needed_change_to_range: float | None = None


class EventOut(BaseModel):
    id: int | None = None
    type: str
    payload: dict[str, Any]
    created_at: datetime | None = None


class BattleOut(BaseModel):
    damaged: dict[str, int] = Field(default_factory=dict)
    defeated: list[str] = Field(default_factory=list)
    countered: dict[str, int] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class InBodyResultOut(BaseModel):
    record: InBodyOut
    battle: BattleOut
    character: CharacterOut
    bosses: list[BossOut]
    events: list[EventOut]
    evaluated: bool


class ActivityUpsert(StrictRequest):
    exercised: bool = False
    exercise_minutes: int = Field(default=0, ge=0, le=1440)
    meal_logged: bool = False
    sleep_hours: float = Field(default=0.0, ge=0.0, le=24.0)


class ActivityOut(BaseModel):
    log_date: date
    exercised: bool
    exercise_minutes: int
    meal_logged: bool
    sleep_hours: float
    is_diligent: bool
    streak_count: int | None = None
    shield_bonus_applied: int = 0
    earned_titles: list[str] = Field(default_factory=list)


class QuestOut(BaseModel):
    code: str
    name: str
    heal_hp: int
    completed_today: bool
    available: bool


class QuestListOut(BaseModel):
    quests: list[QuestOut]


class QuestCompleteOut(BaseModel):
    quest_code: str
    hp_restored: int
    character: CharacterOut
    events: list[EventOut]


class EventListOut(BaseModel):
    items: list[EventOut]
    next_cursor: int | None


class SummaryCardOut(BaseModel):
    character: CharacterOut
    display_stats: dict[str, int]
    bosses: list[BossOut]
    seal_weeks: int
    titles: list[str]
    recent_events: list[dict[str, Any]]
