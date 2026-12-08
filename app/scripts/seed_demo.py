import argparse
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete
from sqlmodel import Session, select

from app.config import get_rules
from app.core.security import hash_password
from app.core.timeutil import KST, week_start_of
from app.db.repositories import Repos
from app.db.session import session_scope
from app.db.tables import (
    ActivityLog,
    BossInstance,
    CharacterTable,
    Event,
    InBodyRecord,
    Notification,
    NotificationSetting,
    QuestCompletion,
    Streak,
    User,
    UserTitle,
    WeeklyJudgement,
)
from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus
from app.domain.rules_config import RulesConfig
from app.services.activity_service import ActivityInput, log_activity
from app.services.inbody_service import InBodyInput, record_inbody
from app.services.quest_service import complete_quest
from app.services.weekly_judgement_service import run_weekly_judgement_for_user

DEMO_PASSWORD = "demo-password-1234"
SCENARIO_NAMES = ("battle", "single_drop", "exhausted", "sealed", "revived")


def _kst_dt(d: date, hour: int = 10) -> datetime:
    return datetime(d.year, d.month, d.day, hour, 0, tzinfo=KST).astimezone(UTC)


def _inbody(
    d: date,
    fat: float,
    muscle: float = 32.0,
    visceral: int = 6,
) -> InBodyInput:
    return InBodyInput(
        measured_on=d,
        skeletal_muscle_kg=muscle,
        body_fat_pct=fat,
        visceral_fat_level=visceral,
        muscle_std_min=28.0,
        muscle_std_max=36.0,
        fat_std_min=10.0,
        fat_std_max=25.0,
    )


def _delete_user_if_exists(session: Session, email: str) -> None:
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None or user.id is None:
        return
    for model in (
        Notification,
        NotificationSetting,
        Event,
        WeeklyJudgement,
        UserTitle,
        Streak,
        QuestCompletion,
        ActivityLog,
        BossInstance,
        InBodyRecord,
        CharacterTable,
    ):
        session.exec(delete(model).where(model.user_id == user.id))
    session.exec(delete(User).where(User.id == user.id))
    session.flush()


def _create_user(session: Session, email: str, nickname: str, rules: RulesConfig) -> int:
    user = User(
        email=email,
        password_hash=hash_password(DEMO_PASSWORD),
        nickname=nickname,
    )
    session.add(user)
    session.flush()
    assert user.id is not None
    Repos(session).game.create_initial(user.id, rules)
    return user.id


def run_scenario(
    session: Session,
    name: str,
    today: date,
    rules: RulesConfig,
    *,
    reset: bool = True,
) -> int:
    """Run one deterministic demo scenario through real services and assert outcome."""
    email = f"demo+{name}@example.com"
    if reset:
        _delete_user_if_exists(session, email)
    existing = session.exec(select(User).where(User.email == email)).first()
    if existing is not None and existing.id is not None:
        return existing.id

    uid = _create_user(session, email, f"데모_{name}", rules)
    repos = Repos(session)

    if name == "battle":
        # 6주간 체지방 31 -> 26, 근육 26 -> 28.5로 개선 중
        for i, (fat, muscle) in enumerate(
            [(31.0, 26.0), (30.2, 26.5), (29.4, 27.0), (28.5, 27.5), (27.6, 28.0), (26.8, 28.5)]
        ):
            d = today - timedelta(days=(5 - i) * 7)
            record_inbody(session, uid, _inbody(d, fat=fat, muscle=muscle), _kst_dt(d), rules)
        for offset in reversed(range(7)):
            d = today - timedelta(days=offset)
            log_activity(session, uid, ActivityInput(d, True, 40, True, 7.5), _kst_dt(d), rules)
        state = repos.game.load(uid).state
        assert state.character.phase is CharacterPhase.BATTLE
        assert any(b.current_hp < b.max_hp for b in state.bosses)

    elif name == "single_drop":
        # 성실 기록 + 개선 후 단일 측정 상승 -> 경고만, 피해 없음
        for offset, fat in [(21, 30.0), (14, 28.0), (7, 27.0), (0, 31.0)]:
            d = today - timedelta(days=offset)
            record_inbody(session, uid, _inbody(d, fat=fat), _kst_dt(d), rules)
        for offset in reversed(range(10)):
            d = today - timedelta(days=offset)
            log_activity(session, uid, ActivityInput(d, True, 30, True, 7.5), _kst_dt(d), rules)
        state = repos.game.load(uid).state
        assert state.character.hp == 100
        assert state.character.shield == 10  # 7일 성실 보너스 유지 (피해 0)

    elif name == "exhausted":
        # 연속 후퇴로 탈진 후 회복 퀘스트 3종으로 복귀
        for i, fat in enumerate([30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 42.0, 44.0]):
            d = today - timedelta(days=(7 - i) * 3)
            record_inbody(session, uid, _inbody(d, fat=fat), _kst_dt(d), rules)
        # 체력이 0이 되지 않았더라도 테스트 결정성을 위해 탈진 보장
        loaded = repos.game.load(uid)
        if loaded.state.character.status is CharacterStatus.ACTIVE:
            for j in range(4):
                d = today - timedelta(days=1) + timedelta(hours=j)
                record_inbody(
                    session,
                    uid,
                    _inbody(today - timedelta(days=1), fat=46.0 + j),
                    _kst_dt(today - timedelta(days=1)),
                    rules,
                )
        for code in ("drink_water", "walk_15m", "sleep_7h"):
            complete_quest(session, uid, code, _kst_dt(today), rules)
        state = repos.game.load(uid).state
        assert state.character.status is CharacterStatus.ACTIVE
        assert state.character.hp >= rules.character.recovery_hp_threshold

    elif name == "sealed":
        # 전 보스 격파 후 4주 연속 봉인 유지 + 칭호 획득
        d_start = week_start_of(today) - timedelta(days=35)
        record_inbody(session, uid, _inbody(d_start, fat=28.0), _kst_dt(d_start), rules)
        record_inbody(
            session,
            uid,
            _inbody(d_start + timedelta(days=3), fat=20.0),
            _kst_dt(d_start + timedelta(days=3)),
            rules,
        )
        first_monday = week_start_of(d_start) + timedelta(days=7)
        for w in range(4):
            wk = first_monday + timedelta(days=w * 7)
            d_meas = wk + timedelta(days=2)
            record_inbody(session, uid, _inbody(d_meas, fat=21.0), _kst_dt(d_meas), rules)
            run_weekly_judgement_for_user(
                session, uid, wk, _kst_dt(wk + timedelta(days=7), 0), rules
            )
        state = repos.game.load(uid).state
        assert state.character.phase is CharacterPhase.SEALED
        assert state.seal_weeks == 4
        assert "봉인의 수호자" in repos.titles.owned_codes(uid)

    elif name == "revived":
        # 봉인 후 2주 연속 이탈 -> 부활
        d_start = week_start_of(today) - timedelta(days=28)
        record_inbody(session, uid, _inbody(d_start, fat=28.0), _kst_dt(d_start), rules)
        record_inbody(
            session,
            uid,
            _inbody(d_start + timedelta(days=3), fat=20.0),
            _kst_dt(d_start + timedelta(days=3)),
            rules,
        )
        first_monday = week_start_of(d_start) + timedelta(days=7)
        for w in range(2):
            wk = first_monday + timedelta(days=w * 7)
            d_meas = wk + timedelta(days=2)
            record_inbody(session, uid, _inbody(d_meas, fat=34.0), _kst_dt(d_meas), rules)
            run_weekly_judgement_for_user(
                session, uid, wk, _kst_dt(wk + timedelta(days=7), 0), rules
            )
        state = repos.game.load(uid).state
        assert state.character.phase is CharacterPhase.BATTLE
        assert any(b.status is BossStatus.ACTIVE and b.revive_count == 1 for b in state.bosses)
    else:
        raise ValueError(f"Unknown scenario: {name}")

    return uid


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Seed deterministic demo scenarios")
    parser.add_argument("--reset", action="store_true", help="Recreate demo accounts")
    parser.add_argument(
        "--scenario",
        choices=SCENARIO_NAMES,
        default=None,
        help="Run a single named scenario",
    )
    args = parser.parse_args(argv)

    rules = get_rules()
    today = datetime.now(UTC).astimezone(KST).date()
    targets = (args.scenario,) if args.scenario else SCENARIO_NAMES

    with session_scope() as s:
        for name in targets:
            uid = run_scenario(s, name, today, rules, reset=args.reset)
            print(f"seeded scenario={name} user_id={uid} email=demo+{name}@example.com")


if __name__ == "__main__":
    main()
