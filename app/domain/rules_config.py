from dataclasses import dataclass
from typing import Any

from app.domain.enums import Direction, Metric, Position


@dataclass(frozen=True)
class RangeBounds:
    min: float
    max: float


@dataclass(frozen=True)
class InBodyValidationConfig:
    skeletal_muscle_mass_kg: RangeBounds
    body_fat_percentage: RangeBounds
    visceral_fat_level: RangeBounds
    visceral_fat_normal_max: int


@dataclass(frozen=True)
class TrendConfig:
    default_window_days: int
    min_window_days: int
    max_window_days: int


@dataclass(frozen=True)
class TierThreshold:
    name: str
    level: int
    max_deviation: float | None


@dataclass(frozen=True)
class TiersConfig:
    thresholds: tuple[TierThreshold, ...]
    attack_per_tier: int


@dataclass(frozen=True)
class BossDefinition:
    key: str
    name: str
    metric: str
    condition: str


@dataclass(frozen=True)
class BossesConfig:
    min_hp: int
    hp_multiplier: int
    definitions: dict[str, BossDefinition]


@dataclass(frozen=True)
class DisplayStatsConfig:
    max_score: int
    deviation_penalty_multiplier: int


@dataclass(frozen=True)
class CharacterConfig:
    max_hp: int
    initial_max_shield: int
    exhaustion_hp_threshold: int
    recovery_hp_threshold: int
    display_stats: DisplayStatsConfig


@dataclass(frozen=True)
class StreakReward:
    days: int
    type: str
    value: int | str


@dataclass(frozen=True)
class DailyLogConfig:
    min_items_for_diligent_day: int
    min_sleep_hours: float
    streak_rewards: tuple[StreakReward, ...]


@dataclass(frozen=True)
class RecoveryQuestDef:
    code: str
    name: str
    heal_hp: int


@dataclass(frozen=True)
class RecoveryQuestsConfig:
    max_per_day_each: int
    quests: dict[str, RecoveryQuestDef]


@dataclass(frozen=True)
class WeeklyCheckSchedule:
    day_of_week: str
    hour: int
    minute: int


@dataclass(frozen=True)
class MaintenanceTitle:
    weeks: int
    title: str


@dataclass(frozen=True)
class SealConfig:
    timezone: str
    weekly_check: WeeklyCheckSchedule
    revival_consecutive_weeks: int
    maintenance_titles: tuple[MaintenanceTitle, ...]


@dataclass(frozen=True)
class NotificationsConfig:
    daily_max_per_user: int = 1
    quiet_hours_start: int = 22
    quiet_hours_end: int = 8
    max_dispatch_attempts: int = 3
    inbody_battle_days: int = 10
    inbody_cooldown_days: int = 7
    activity_inactivity_days: int = 3
    recovery_exhausted_days: int = 2
    recovery_cooldown_days: int = 3
    recovery_max_nudges: int = 3


@dataclass(frozen=True)
class RulesConfig:
    """Typed, validated representation of rules.yaml."""

    inbody: InBodyValidationConfig
    trend: TrendConfig
    tiers: TiersConfig
    bosses: BossesConfig
    character: CharacterConfig
    daily_log: DailyLogConfig
    recovery_quests: RecoveryQuestsConfig
    seal: SealConfig
    notifications: NotificationsConfig = NotificationsConfig()

    @property
    def tier_thresholds(self) -> tuple[float, ...]:
        """Return ordered deviation thresholds excluding the open-ended top tier."""
        return tuple(
            t.max_deviation for t in self.tiers.thresholds if t.max_deviation is not None
        )

    def boss_spec_for(self, metric: Metric, position: Position) -> BossDefinition | None:
        """Look up a boss definition by (metric, position) if configured in rules.yaml."""
        metric_map = {
            "skeletal_muscle_mass": Metric.MUSCLE,
            "body_fat_percentage": Metric.FAT,
            "visceral_fat_level": Metric.VISCERAL,
        }
        cond_map = {
            "below": Position.BELOW,
            "deficit": Position.BELOW,
            "above": Position.ABOVE,
            "excess": Position.ABOVE,
        }
        for spec in self.bosses.definitions.values():
            if metric_map.get(spec.metric) == metric and cond_map.get(spec.condition) == position:
                return spec
        return None

    def boss_spec_by_type(self, boss_type: str) -> BossDefinition | None:
        """Look up a boss definition by boss_type key."""
        return self.bosses.definitions.get(boss_type)

    @staticmethod
    def metric_for_spec(spec: BossDefinition) -> Metric:
        metric_map = {
            "skeletal_muscle_mass": Metric.MUSCLE,
            "body_fat_percentage": Metric.FAT,
            "visceral_fat_level": Metric.VISCERAL,
        }
        return metric_map[spec.metric]

    @staticmethod
    def direction_for_spec(spec: BossDefinition) -> Direction:
        cond_map = {
            "below": Direction.BELOW,
            "deficit": Direction.BELOW,
            "above": Direction.ABOVE,
            "excess": Direction.ABOVE,
        }
        return cond_map[spec.condition]

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "RulesConfig":
        """Parse and validate a raw dictionary loaded from rules.yaml."""
        if not isinstance(raw, dict):
            raise ValueError("Rules root must be a mapping.")

        inbody_raw = _req_dict(raw, "inbody")
        val_raw = _req_dict(inbody_raw, "validation")
        norm_raw = _req_dict(inbody_raw, "normal_defaults")
        inbody = InBodyValidationConfig(
            skeletal_muscle_mass_kg=_parse_bounds(
                _req_dict(val_raw, "skeletal_muscle_mass_kg"),
                "skeletal_muscle_mass_kg",
            ),
            body_fat_percentage=_parse_bounds(
                _req_dict(val_raw, "body_fat_percentage"),
                "body_fat_percentage",
            ),
            visceral_fat_level=_parse_bounds(
                _req_dict(val_raw, "visceral_fat_level"),
                "visceral_fat_level",
            ),
            visceral_fat_normal_max=int(norm_raw["visceral_fat_level_max"]),
        )

        trend_raw = _req_dict(raw, "trend")
        trend = TrendConfig(
            default_window_days=int(trend_raw["default_window_days"]),
            min_window_days=int(trend_raw["min_window_days"]),
            max_window_days=int(trend_raw["max_window_days"]),
        )
        if not (trend.min_window_days <= trend.default_window_days <= trend.max_window_days):
            raise ValueError("trend.default_window_days must be within [min, max].")

        tiers_raw = _req_dict(raw, "tiers")
        thresholds = tuple(
            TierThreshold(
                name=str(t["name"]),
                level=int(t["level"]),
                max_deviation=float(t["max_deviation"])
                if t["max_deviation"] is not None
                else None,
            )
            for t in tiers_raw["thresholds"]
        )
        if not thresholds:
            raise ValueError("tiers.thresholds must not be empty.")
        tiers = TiersConfig(
            thresholds=thresholds,
            attack_per_tier=int(tiers_raw["attack_per_tier"]),
        )

        bosses_raw = _req_dict(raw, "bosses")
        boss_defs = {
            key: BossDefinition(
                key=key,
                name=str(item["name"]),
                metric=str(item["metric"]),
                condition=str(item["condition"]),
            )
            for key, item in _req_dict(bosses_raw, "definitions").items()
        }
        bosses = BossesConfig(
            min_hp=int(bosses_raw["min_hp"]),
            hp_multiplier=int(bosses_raw["hp_multiplier"]),
            definitions=boss_defs,
        )

        char_raw = _req_dict(raw, "character")
        stats_raw = _req_dict(char_raw, "display_stats")
        character = CharacterConfig(
            max_hp=int(char_raw["max_hp"]),
            initial_max_shield=int(char_raw["initial_max_shield"]),
            exhaustion_hp_threshold=int(char_raw["exhaustion_hp_threshold"]),
            recovery_hp_threshold=int(char_raw["recovery_hp_threshold"]),
            display_stats=DisplayStatsConfig(
                max_score=int(stats_raw["max_score"]),
                deviation_penalty_multiplier=int(stats_raw["deviation_penalty_multiplier"]),
            ),
        )

        daily_raw = _req_dict(raw, "daily_log")
        rewards = tuple(
            StreakReward(
                days=int(r["days"]),
                type=str(r["type"]),
                value=int(r["value"]) if str(r["type"]) == "shield" else str(r["value"]),
            )
            for r in daily_raw["streak_rewards"]
        )
        daily_log = DailyLogConfig(
            min_items_for_diligent_day=int(daily_raw["min_items_for_diligent_day"]),
            min_sleep_hours=float(daily_raw["min_sleep_hours"]),
            streak_rewards=rewards,
        )

        rq_raw = _req_dict(raw, "recovery_quests")
        quests = {
            code: RecoveryQuestDef(
                code=code,
                name=str(q["name"]),
                heal_hp=int(q["heal_hp"]),
            )
            for code, q in _req_dict(rq_raw, "quests").items()
        }
        recovery_quests = RecoveryQuestsConfig(
            max_per_day_each=int(rq_raw["max_per_day_each"]),
            quests=quests,
        )

        seal_raw = _req_dict(raw, "seal")
        wc_raw = _req_dict(seal_raw, "weekly_check")
        titles = tuple(
            MaintenanceTitle(weeks=int(t["weeks"]), title=str(t["title"]))
            for t in seal_raw["maintenance_titles"]
        )
        seal = SealConfig(
            timezone=str(seal_raw["timezone"]),
            weekly_check=WeeklyCheckSchedule(
                day_of_week=str(wc_raw["day_of_week"]),
                hour=int(wc_raw["hour"]),
                minute=int(wc_raw["minute"]),
            ),
            revival_consecutive_weeks=int(seal_raw["revival_consecutive_weeks"]),
            maintenance_titles=titles,
        )

        notif_raw = raw.get("notifications", {})
        notifications = (
            NotificationsConfig(
                daily_max_per_user=int(notif_raw.get("daily_max_per_user", 1)),
                quiet_hours_start=int(notif_raw.get("quiet_hours_start", 22)),
                quiet_hours_end=int(notif_raw.get("quiet_hours_end", 8)),
                max_dispatch_attempts=int(notif_raw.get("max_dispatch_attempts", 3)),
                inbody_battle_days=int(notif_raw.get("inbody_battle_days", 10)),
                inbody_cooldown_days=int(notif_raw.get("inbody_cooldown_days", 7)),
                activity_inactivity_days=int(notif_raw.get("activity_inactivity_days", 3)),
                recovery_exhausted_days=int(notif_raw.get("recovery_exhausted_days", 2)),
                recovery_cooldown_days=int(notif_raw.get("recovery_cooldown_days", 3)),
                recovery_max_nudges=int(notif_raw.get("recovery_max_nudges", 3)),
            )
            if isinstance(notif_raw, dict)
            else NotificationsConfig()
        )

        return cls(
            inbody=inbody,
            trend=trend,
            tiers=tiers,
            bosses=bosses,
            character=character,
            daily_log=daily_log,
            recovery_quests=recovery_quests,
            seal=seal,
            notifications=notifications,
        )


def _req_dict(parent: dict[str, Any], key: str) -> dict[str, Any]:
    val = parent.get(key)
    if not isinstance(val, dict):
        raise ValueError(f"Expected mapping for '{key}'.")
    return val


def _parse_bounds(raw: dict[str, Any], name: str) -> RangeBounds:
    lo = float(raw["min"])
    hi = float(raw["max"])
    if lo >= hi:
        raise ValueError(f"Invalid bounds for '{name}': min ({lo}) >= max ({hi}).")
    return RangeBounds(min=lo, max=hi)
