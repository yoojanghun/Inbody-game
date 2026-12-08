from enum import StrEnum


class Metric(StrEnum):
    """InBody body composition metrics tracked in MVP."""

    MUSCLE = "muscle"
    FAT = "fat"
    VISCERAL = "visceral"


class Direction(StrEnum):
    """Direction of abnormal deviation that spawns/triggers a boss."""

    BELOW = "below"
    ABOVE = "above"


class Position(StrEnum):
    """Relative position of a value against a standard range."""

    BELOW = "below"
    IN_RANGE = "in_range"
    ABOVE = "above"


class BossStatus(StrEnum):
    """Lifecycle status of a boss instance."""

    ACTIVE = "active"
    DEFEATED = "defeated"
    CRACKED = "cracked"


class CharacterStatus(StrEnum):
    """Character health status (independent of phase)."""

    ACTIVE = "active"
    EXHAUSTED = "exhausted"


class CharacterPhase(StrEnum):
    """Character progression phase."""

    BATTLE = "battle"
    SEALED = "sealed"


class StreakKind(StrEnum):
    """Kinds of tracked user streaks."""

    DILIGENCE = "diligence"
    SEAL_MAINTAIN = "seal_maintain"


class JudgementResult(StrEnum):
    """Weekly seal maintenance judgement outcomes."""

    MAINTAINED = "maintained"
    CRACK_WARNING = "crack_warning"
    REVIVED = "revived"
    SKIPPED = "skipped"
