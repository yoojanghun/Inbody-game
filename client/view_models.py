from dataclasses import dataclass
from typing import Any

from client.api import ApiError

MEDICAL_DISCLAIMER = (
    "이 앱은 건강 관리 동기를 돕기 위한 게임형 도구이며, "
    "의학적 진단·치료·상담을 제공하지 않습니다. "
    "건강 상태나 운동·식단 변경에 대한 판단은 의사 등 전문가와 상의하세요."
)

BOSS_NAMES: dict[str, str] = {
    "body_fat_excess": "지방의 군주",
    "skeletal_muscle_deficit": "근손실의 망령",
    "visceral_fat_excess": "내장의 괴수",
}

BOSS_STATUS_BADGES: dict[str, str] = {
    "active": "⚔️ 전투 중",
    "defeated": "🏆 격파 완료",
    "cracked": "⚠️ 봉인 균열",
}

CHAR_STATUS_BADGES: dict[str, str] = {
    "active": "💚 활동 가능",
    "exhausted": "😮‍💨 탈진 상태",
}

CHAR_PHASE_BADGES: dict[str, str] = {
    "battle": "⚔️ 보스 공략 중",
    "sealed": "🛡️ 봉인 유지 중",
}

ERROR_MESSAGES: dict[str, str] = {
    "QUEST_ALREADY_COMPLETED": "오늘은 이미 완료한 회복 퀘스트예요.",
    "QUEST_NOT_FOUND": "존재하지 않는 퀘스트예요.",
    "BACKDATED_MEASUREMENT": "가장 최근 측정일보다 이전 날짜는 입력할 수 없어요.",
    "EMAIL_ALREADY_EXISTS": "이미 가입된 이메일이에요.",
    "INVALID_CREDENTIALS": "이메일 또는 비밀번호가 올바르지 않아요.",
    "CONCURRENT_UPDATE": "동시에 다른 요청이 처리되었어요. 다시 시도해 주세요.",
}


@dataclass(frozen=True)
class BossCard:
    name: str
    tier_label: str
    hp_ratio: float
    hp_text: str
    status_badge: str
    hint: str


@dataclass(frozen=True)
class CharacterView:
    hp_ratio: float
    hp_text: str
    hp_zone_label: str
    shield_ratio: float
    shield_text: str
    status_badge: str
    phase_badge: str
    seal_weeks: int
    diligence_streak: int
    titles: tuple[str, ...]


@dataclass(frozen=True)
class BattleDeltaView:
    notice: str
    lines: tuple[str, ...]
    celebrate: bool


def hp_zone(ratio: float) -> str:
    """Return accessible text zone label alongside progress bar color."""
    if ratio < 0.25:
        return "위험"
    if ratio < 0.6:
        return "주의"
    return "양호"


def _clamp_ratio(cur: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return min(1.0, max(0.0, cur / total))


def boss_card(b: dict[str, Any]) -> BossCard:
    ratio = _clamp_ratio(int(b.get("current_hp", 0)), int(b.get("max_hp", 0)))
    needed = b.get("needed_change_to_range")
    metric = b.get("metric", "")
    direction = b.get("direction", "")
    hint = ""
    if b.get("status") == "active" and needed is not None and needed > 0:
        unit = "kg" if metric == "muscle" else "%p" if metric == "fat" else "레벨"
        verb = "증가" if direction == "below" else "감소"
        hint = f"표준 범위까지 {needed}{unit} {verb} 필요"

    return BossCard(
        name=BOSS_NAMES.get(str(b.get("boss_type")), str(b.get("boss_type"))),
        tier_label=f"Lv.{b.get('tier', 1)}",
        hp_ratio=ratio,
        hp_text=f"{b.get('current_hp', 0)} / {b.get('max_hp', 0)}",
        status_badge=BOSS_STATUS_BADGES.get(str(b.get("status")), str(b.get("status"))),
        hint=hint,
    )


def character_view(c: dict[str, Any]) -> CharacterView:
    hp = int(c.get("hp", 0))
    max_hp = int(c.get("max_hp", 100))
    shield = int(c.get("shield", 0))
    max_shield = int(c.get("max_shield", 30))
    hp_ratio = _clamp_ratio(hp, max_hp)
    return CharacterView(
        hp_ratio=hp_ratio,
        hp_text=f"{hp} / {max_hp}",
        hp_zone_label=hp_zone(hp_ratio),
        shield_ratio=_clamp_ratio(shield, max_shield),
        shield_text=f"{shield} / {max_shield}",
        status_badge=CHAR_STATUS_BADGES.get(str(c.get("status")), str(c.get("status"))),
        phase_badge=CHAR_PHASE_BADGES.get(str(c.get("phase")), str(c.get("phase"))),
        seal_weeks=int(c.get("seal_weeks", 0)),
        diligence_streak=int(c.get("diligence_streak", 0)),
        titles=tuple(c.get("titles", [])),
    )


def battle_feedback(result: dict[str, Any]) -> BattleDeltaView:
    if not result.get("evaluated", True):
        return BattleDeltaView(
            notice="기록만 수정했어요. 오늘 전투 결과는 바뀌지 않아요.",
            lines=(),
            celebrate=False,
        )

    battle = result.get("battle", {})
    lines: list[str] = []
    celebrate = False

    for btype, dmg in battle.get("damaged", {}).items():
        name = BOSS_NAMES.get(btype, btype)
        lines.append(f"⚔️ {name}에게 ▼ {dmg} 데미지!")
    for btype in battle.get("defeated", []):
        name = BOSS_NAMES.get(btype, btype)
        lines.append(f"🏆 {name} 격파 완료!")
        celebrate = True
    for btype in battle.get("warnings", []):
        name = BOSS_NAMES.get(btype, btype)
        lines.append(
            f"💡 {name}: 이번엔 추세가 조금 내려갔어요. 한 번 더 이어지면 반격이 시작돼요."
        )
    for btype, dmg in battle.get("countered", {}).items():
        name = BOSS_NAMES.get(btype, btype)
        lines.append(f"🛡️ {name}의 반격: 보호막/체력 ▼ {dmg}")

    for ev in result.get("events", []):
        if ev.get("type") == "TitleEarned":
            title = ev.get("payload", {}).get("title", "")
            lines.append(f"🎖️ 새 칭호 획득: {title}")
            celebrate = True

    notice = "인바디 평가가 반영되었어요!" if lines else "측정 기록이 저장되었어요."
    return BattleDeltaView(notice=notice, lines=tuple(lines), celebrate=celebrate)


def friendly_error(exc: ApiError) -> str:
    """Translate API error codes into user-friendly Korean messages."""
    return ERROR_MESSAGES.get(exc.code, exc.message)
