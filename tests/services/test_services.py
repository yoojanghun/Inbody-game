from datetime import UTC, date, datetime, timedelta

import pytest
from sqlmodel import Session, select

from app.db.repositories import Repos
from app.db.tables import BossInstance, Event, InBodyRecord, UserTitle
from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus, Metric
from app.domain.events import TitleEarned
from app.domain.models import GameState
from app.domain.rules_config import RulesConfig
from app.services.activity_service import ActivityInput, log_activity
from app.services.exceptions import (
    ConcurrentUpdateError,
    DuplicateActionError,
    ValidationError,
)
from app.services.inbody_service import InBodyInput, record_inbody
from app.services.quest_service import complete_quest
from app.services.summary_service import get_summary_card
from app.services.weekly_judgement_service import run_weekly_judgement_for_user


def _inbody(
    measured_on: date,
    fat: float = 30.0,
    muscle: float = 32.0,
    visceral: int = 6,
) -> InBodyInput:
    return InBodyInput(
        measured_on=measured_on,
        skeletal_muscle_kg=muscle,
        body_fat_pct=fat,
        visceral_fat_level=visceral,
        muscle_std_min=28.0,
        muscle_std_max=36.0,
        fat_std_min=10.0,
        fat_std_max=25.0,
    )


def test_first_inbody_creates_boss_and_events(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)  # KST 2026-01-05 10:00
    res = record_inbody(session, user_id, _inbody(date(2026, 1, 5), fat=30.0), now, rules)
    session.commit()

    assert res.evaluated is True
    assert len(res.state.bosses) == 1
    assert res.state.bosses[0].boss_type == "body_fat_excess"

    boss_rows = session.exec(select(BossInstance).where(BossInstance.user_id == user_id)).all()
    event_rows = session.exec(select(Event).where(Event.user_id == user_id)).all()
    assert len(boss_rows) == 1
    assert len(event_rows) >= 1


def test_rollback_on_engine_exception_leaves_no_inbody_record(
    db_engine,
    user_id: int,
    rules: RulesConfig,
) -> None:
    def failing_engine(*_args, **_kwargs):
        raise RuntimeError("boom")

    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    with pytest.raises(RuntimeError, match="boom"), Session(db_engine) as s:
        try:
            record_inbody(
                s,
                user_id,
                _inbody(date(2026, 1, 5), fat=30.0),
                now,
                rules,
                process_fn=failing_engine,
            )
        except Exception:
            s.rollback()
            raise

    with Session(db_engine) as verify_s:
        records = verify_s.exec(
            select(InBodyRecord).where(InBodyRecord.user_id == user_id)
        ).all()
        assert records == []


def test_same_day_reentry_updates_record_without_re_evaluating(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    d0 = date(2026, 1, 5)
    t1 = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    t2 = datetime(2026, 1, 5, 5, 0, tzinfo=UTC)

    res1 = record_inbody(session, user_id, _inbody(d0, fat=30.0), t1, rules)
    assert res1.evaluated is True
    hp_after_first = res1.state.bosses[0].current_hp

    # 당일 재입력: 더 낮은 값으로 고쳐도 전투 재실행 없이 기록만 갱신
    res2 = record_inbody(session, user_id, _inbody(d0, fat=27.0), t2, rules)
    assert res2.evaluated is False
    assert res2.events == ()
    assert res2.state.bosses[0].current_hp == hp_after_first

    row = session.exec(select(InBodyRecord).where(InBodyRecord.user_id == user_id)).one()
    assert row.body_fat_pct == 27.0


def test_optimistic_lock_raises_on_stale_version(
    db_engine,
    user_id: int,
    rules: RulesConfig,
) -> None:
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    with Session(db_engine) as s1, Session(db_engine) as s2:
        r1 = Repos(s1)
        r2 = Repos(s2)
        loaded1 = r1.game.load(user_id)
        loaded2 = r2.game.load(user_id)

        r1.game.save(user_id, loaded1.state, expected_version=loaded1.version, now=now)
        s1.commit()

        with pytest.raises(ConcurrentUpdateError):
            r2.game.save(user_id, loaded2.state, expected_version=loaded2.version, now=now)


def test_duplicate_quest_same_day_raises(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    # 체력을 50으로 낮춰두고 회복 테스트
    repos = Repos(session)
    loaded = repos.game.load(user_id)
    from dataclasses import replace

    damaged_state = GameState(
        character=replace(loaded.state.character, hp=50, status=CharacterStatus.ACTIVE),
        bosses=loaded.state.bosses,
        seal_weeks=loaded.state.seal_weeks,
    )
    repos.game.save(user_id, damaged_state, expected_version=loaded.version, now=now)
    session.commit()

    res = complete_quest(session, user_id, "drink_water", now, rules)
    assert res.character.hp == 60
    session.commit()

    with pytest.raises(DuplicateActionError):
        complete_quest(session, user_id, "drink_water", now, rules)


def test_duplicate_title_event_grants_only_once(
    session: Session,
    user_id: int,
) -> None:
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    repos = Repos(session)
    items = [(TitleEarned(title="꾸준한 모험가"), "title:꾸준한 모험가")]

    inserted1 = repos.events.add_all(user_id, items, now)
    assert len(inserted1) == 1
    assert repos.titles.grant(user_id, "꾸준한 모험가", now) is True

    inserted2 = repos.events.add_all(user_id, items, now)
    assert inserted2 == []
    assert repos.titles.grant(user_id, "꾸준한 모험가", now) is False

    titles = session.exec(select(UserTitle).where(UserTitle.user_id == user_id)).all()
    assert len(titles) == 1


def test_weekly_judgement_is_idempotent(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    # 모든 지표 정상 입력 -> SEALED 시작
    d0 = date(2026, 1, 5)
    t0 = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    res = record_inbody(session, user_id, _inbody(d0, fat=20.0), t0, rules)
    assert res.state.character.phase is CharacterPhase.SEALED
    session.commit()

    week_start = date(2026, 1, 5)
    judge_now = datetime(2026, 1, 11, 15, 0, tzinfo=UTC)  # KST 2026-01-12 00:00

    w1 = run_weekly_judgement_for_user(session, user_id, week_start, judge_now, rules)
    session.commit()
    assert w1 is not None and w1.seal_weeks == 1

    # 같은 주 재실행 -> None 반환, seal_weeks는 1 유지
    w2 = run_weekly_judgement_for_user(session, user_id, week_start, judge_now, rules)
    assert w2 is None
    loaded = Repos(session).game.load(user_id)
    assert loaded.state.seal_weeks == 1


def test_activity_7_day_shield_bonus_and_summary_card(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    start = date(2026, 1, 1)
    for i in range(7):
        d = start + timedelta(days=i)
        now = datetime(d.year, d.month, d.day, 12, 0, tzinfo=UTC)
        res = log_activity(
            session,
            user_id,
            ActivityInput(log_date=d, exercised=True, meal_logged=True, sleep_hours=7.5),
            now,
            rules,
        )
    session.commit()

    assert res.streak_count == 7
    assert res.shield_bonus_applied == 10

    # 7일째 재입력해도 보호막 보너스 중복 지급 없음
    res_dup = log_activity(
        session,
        user_id,
        ActivityInput(
            log_date=start + timedelta(days=6),
            exercised=True,
            meal_logged=True,
            sleep_hours=8.0,
        ),
        datetime(2026, 1, 7, 13, 0, tzinfo=UTC),
        rules,
    )
    assert res_dup.shield_bonus_applied == 0

    summary = get_summary_card(session, user_id, datetime(2026, 1, 7, 13, 0, tzinfo=UTC), rules)
    assert summary.character.shield == 10
    assert summary.display_stats == {"STR": 100, "CON": 100, "DEF": 100}


def test_inbody_validation_rejects_outlier(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    with pytest.raises(ValidationError):
        record_inbody(session, user_id, _inbody(date(2026, 1, 5), fat=90.0), now, rules)


def test_repo_history_expands_all_three_metrics(
    session: Session,
    user_id: int,
    rules: RulesConfig,
) -> None:
    d0 = date(2026, 1, 5)
    now = datetime(2026, 1, 5, 1, 0, tzinfo=UTC)
    record_inbody(session, user_id, _inbody(d0, fat=30.0, muscle=31.0, visceral=10), now, rules)
    history = Repos(session).inbody.history(user_id, until=d0, days=45)
    assert len(history[Metric.MUSCLE]) == 1
    assert len(history[Metric.FAT]) == 1
    assert len(history[Metric.VISCERAL]) == 1
    assert history[Metric.VISCERAL][0].std_max == 9.0
    assert Repos(session).game.load(user_id).state.bosses[0].status is BossStatus.ACTIVE
