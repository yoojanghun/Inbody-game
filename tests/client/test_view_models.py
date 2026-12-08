import pytest

from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus
from client.view_models import (
    BOSS_STATUS_BADGES,
    CHAR_PHASE_BADGES,
    CHAR_STATUS_BADGES,
    battle_feedback,
    boss_card,
    hp_zone,
)


def test_enum_mappings_cover_all_values() -> None:
    assert set(BOSS_STATUS_BADGES.keys()) == {s.value for s in BossStatus}
    assert set(CHAR_STATUS_BADGES.keys()) == {s.value for s in CharacterStatus}
    assert set(CHAR_PHASE_BADGES.keys()) == {p.value for p in CharacterPhase}


@pytest.mark.parametrize(
    ("ratio", "expected"),
    [(0.0, "위험"), (0.24, "위험"), (0.25, "주의"), (0.59, "주의"), (0.6, "양호"), (1.0, "양호")],
)
def test_hp_zone_boundaries(ratio: float, expected: str) -> None:
    assert hp_zone(ratio) == expected


def test_boss_card_handles_zero_max_hp_and_goal_hint() -> None:
    zero = boss_card(
        {
            "boss_type": "body_fat_excess",
            "tier": 1,
            "current_hp": 10,
            "max_hp": 0,
            "status": "active",
        }
    )
    assert zero.hp_ratio == 0.0

    active = boss_card(
        {
            "boss_type": "body_fat_excess",
            "metric": "fat",
            "direction": "above",
            "tier": 4,
            "current_hp": 100,
            "max_hp": 200,
            "status": "active",
            "needed_change_to_range": 3.2,
        }
    )
    assert active.name == "지방의 군주"
    assert active.hp_ratio == 0.5
    assert "3.2%p 감소" in active.hint


def test_battle_feedback_philosophy_and_reentry() -> None:
    reentry = battle_feedback({"evaluated": False})
    assert "기록만 수정" in reentry.notice
    assert reentry.celebrate is False

    warn = battle_feedback(
        {
            "evaluated": True,
            "battle": {
                "warnings": ["body_fat_excess"],
                "damaged": {},
                "defeated": [],
                "countered": {},
            },
            "events": [],
        }
    )
    joined = " ".join(warn.lines)
    assert "벌칙" not in joined
    assert "실패" not in joined

    defeated = battle_feedback(
        {
            "evaluated": True,
            "battle": {
                "warnings": [],
                "damaged": {},
                "defeated": ["body_fat_excess"],
                "countered": {},
            },
            "events": [{"type": "TitleEarned", "payload": {"title": "꾸준한 모험가"}}],
        }
    )
    assert defeated.celebrate is True
