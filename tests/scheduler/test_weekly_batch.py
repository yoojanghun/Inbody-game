from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.timeutil import KST
from app.db.repositories import Repos
from app.db.tables import CharacterTable, JobRun, Notification, User, WeeklyJudgement
from app.domain.enums import CharacterPhase
from app.domain.rules_config import RulesConfig
from app.services.exceptions import ConcurrentUpdateError
from app.services.inbody_service import InBodyInput, record_inbody
from app.services.weekly_judgement_service import (
    count_missing_weekly_judgements,
    run_weekly_judgements,
)


def _make_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _conn_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    return engine


def _session_factory(engine):
    @contextmanager
    def _scope():
        with Session(engine) as s:
            try:
                yield s
                s.commit()
            except Exception:
                s.rollback()
                raise

    return _scope


def _create_sealed_user(
    sf,
    email: str,
    sealed_dt: datetime,
    rules: RulesConfig,
    fat: float = 20.0,
) -> int:
    with sf() as s:
        u = User(email=email, password_hash="h", nickname=email.split("@")[0])
        s.add(u)
        s.flush()
        assert u.id is not None
        Repos(s).game.create_initial(u.id, rules)
        record_inbody(
            s,
            u.id,
            InBodyInput(
                measured_on=sealed_dt.astimezone(KST).date(),
                skeletal_muscle_kg=32.0,
                body_fat_pct=fat,
                visceral_fat_level=5,
                muscle_std_min=28.0,
                muscle_std_max=36.0,
                fat_std_min=10.0,
                fat_std_max=25.0,
            ),
            sealed_dt,
            rules,
        )
        return u.id


def test_monday_0009_skips_just_ended_week_and_idempotency(rules: RulesConfig) -> None:
    engine = _make_engine()
    sf = _session_factory(engine)
    # 2026-11-25(수) 봉인 -> 11/30 주부터 판정 대상
    uid = _create_sealed_user(sf, "u1@ex.com", datetime(2026, 11, 25, 10, 0, tzinfo=KST), rules)
    with sf() as s:
        record_inbody(
            s,
            uid,
            InBodyInput(date(2026, 12, 3), 32.0, 20.0, 5, 28.0, 36.0, 10.0, 25.0),
            datetime(2026, 12, 3, 10, 0, tzinfo=KST).astimezone(UTC),
            rules,
        )

    # 12/7(월) 00:09 KST 실행 -> 11/30 주는 아직 10분 유예 전이라 대상 아님
    s_early = run_weekly_judgements(
        now=datetime(2026, 12, 7, 0, 9, tzinfo=KST),
        session_factory=sf,
        rules=rules,
    )
    assert s_early.ok == 0

    # 12/7(월) 00:10 KST 실행 -> 11/30 주 판정 (2회 실행해도 멱등)
    mon_0010 = datetime(2026, 12, 7, 0, 10, tzinfo=KST)
    s1 = run_weekly_judgements(now=mon_0010, session_factory=sf, rules=rules)
    s2 = run_weekly_judgements(now=mon_0010, session_factory=sf, rules=rules)
    assert s1.ok == 1 and s2.ok == 0

    with sf() as s:
        loaded = Repos(s).game.load(uid)
        assert loaded.state.seal_weeks == 1
        rows = s.exec(select(WeeklyJudgement).where(WeeklyJudgement.user_id == uid)).all()
        assert len(rows) == 1


def test_sealed_week_excluded_and_catchup_matches_ontime(rules: RulesConfig) -> None:
    # A: 매주 정시 실행, B: 3주 밀린 뒤 일괄 실행 -> 결과 동일해야 함
    eng_a, eng_b = _make_engine(), _make_engine()
    sf_a, sf_b = _session_factory(eng_a), _session_factory(eng_b)

    wed = datetime(2026, 11, 25, 10, 0, tzinfo=KST)  # 11/23 주의 수요일 봉인
    uid_a = _create_sealed_user(sf_a, "a@ex.com", wed, rules)
    uid_b = _create_sealed_user(sf_b, "b@ex.com", wed, rules)

    # 11/23 주는 봉인 주라 11/30 월요일에 판정 안 됨
    assert (
        run_weekly_judgements(
            now=datetime(2026, 11, 30, 0, 10, tzinfo=KST), session_factory=sf_a, rules=rules
        ).ok
        == 0
    )

    # 매주 측정 입력 (11/30, 12/7, 12/14)
    for sf, uid in ((sf_a, uid_a), (sf_b, uid_b)):
        for day_offset in (5, 12, 19):
            dt = wed + timedelta(days=day_offset)
            with sf() as s:
                record_inbody(
                    s,
                    uid,
                    InBodyInput(
                        measured_on=dt.date(),
                        skeletal_muscle_kg=32.0,
                        body_fat_pct=20.0,
                        visceral_fat_level=5,
                        muscle_std_min=28.0,
                        muscle_std_max=36.0,
                        fat_std_min=10.0,
                        fat_std_max=25.0,
                    ),
                    dt.astimezone(UTC),
                    rules,
                )

    # A는 매주 정시 실행
    for monday in (date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21)):
        run_weekly_judgements(
            now=datetime(monday.year, monday.month, monday.day, 0, 10, tzinfo=KST),
            session_factory=sf_a,
            rules=rules,
        )

    # B는 12/21에 3주 밀린 뒤 한 번에 실행
    run_weekly_judgements(
        now=datetime(2026, 12, 21, 0, 10, tzinfo=KST),
        session_factory=sf_b,
        rules=rules,
    )

    with sf_a() as sa, sf_b() as sb:
        assert Repos(sa).game.load(uid_a).state.seal_weeks == 3
        assert Repos(sb).game.load(uid_b).state.seal_weeks == 3
        # B는 최근 주(12/14) 알림만 1건 생성
        notifs_b = sb.exec(select(Notification).where(Notification.user_id == uid_b)).all()
        assert len(notifs_b) == 1
        assert notifs_b[0].payload["week_start"] == "2026-12-14"


def test_catchup_stops_on_revival(rules: RulesConfig) -> None:
    engine = _make_engine()
    sf = _session_factory(engine)
    # 11/25 봉인 후 11/30, 12/7 주에 계속 이탈 수치(체지방 30%) 입력 -> 2주 연속 이탈로 부활
    uid = _create_sealed_user(sf, "rev@ex.com", datetime(2026, 11, 25, 10, 0, tzinfo=KST), rules)
    with sf() as s:
        # BossInstance 하나 만들어두고 DEFEATED 상태로 가정 (체지방 20 -> 30)
        from app.db.tables import BossInstance

        s.add(
            BossInstance(
                user_id=uid,
                boss_type="body_fat_excess",
                metric="fat",
                direction="above",
                tier=4,
                max_hp=200,
                current_hp=0,
                attack=8,
                initial_d=0.2,
                best_d=0.0,
                regress_streak=0,
                status="defeated",
            )
        )
    for d in (date(2026, 12, 2), date(2026, 12, 9), date(2026, 12, 16)):
        with sf() as s:
            record_inbody(
                s,
                uid,
                InBodyInput(d, 32.0, 35.0, 5, 28.0, 36.0, 10.0, 25.0),
                datetime(d.year, d.month, d.day, 10, 0, tzinfo=KST).astimezone(UTC),
                rules,
            )

    run_weekly_judgements(
        now=datetime(2026, 12, 21, 0, 10, tzinfo=KST),
        session_factory=sf,
        rules=rules,
    )
    with sf() as s:
        loaded = Repos(s).game.load(uid)
        assert loaded.state.character.phase is CharacterPhase.BATTLE
        # 11/30(균열), 12/7(부활)까지만 판정되고 12/14 주는 중단됨
        rows = s.exec(select(WeeklyJudgement).where(WeeklyJudgement.user_id == uid)).all()
        assert len(rows) == 2


def test_user_failure_isolation_and_retry_and_missing_query(
    rules: RulesConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = _make_engine()
    sf = _session_factory(engine)
    u1 = _create_sealed_user(sf, "ok@ex.com", datetime(2026, 11, 25, 10, 0, tzinfo=KST), rules)
    u2 = _create_sealed_user(sf, "fail@ex.com", datetime(2026, 11, 25, 10, 0, tzinfo=KST), rules)
    with sf() as s:
        record_inbody(
            s,
            u1,
            InBodyInput(date(2026, 12, 3), 32.0, 20.0, 5, 28.0, 36.0, 10.0, 25.0),
            datetime(2026, 12, 3, 10, 0, tzinfo=KST).astimezone(UTC),
            rules,
        )

    with sf() as s:
        assert count_missing_weekly_judgements(s, date(2026, 11, 30)) == 2

    from app.services import weekly_judgement_service as wjs

    real_fn = wjs.judge_pending_weeks
    attempts = {"u1": 0}

    def flaky_fn(session_factory, user_id, up_to, now, r):
        if user_id == u2:
            raise RuntimeError("db glitch")
        if user_id == u1 and attempts["u1"] == 0:
            attempts["u1"] += 1
            raise ConcurrentUpdateError("stale")
        return real_fn(session_factory, user_id, up_to, now, r)

    monkeypatch.setattr(wjs, "judge_pending_weeks", flaky_fn)
    summary = run_weekly_judgements(
        now=datetime(2026, 12, 7, 0, 10, tzinfo=KST),
        session_factory=sf,
        rules=rules,
    )
    assert (summary.ok, summary.failed) == (1, 1)

    with sf() as s:
        assert count_missing_weekly_judgements(s, date(2026, 11, 30)) == 1
        jr = s.exec(select(JobRun).where(JobRun.job_name == "weekly_judgement")).first()
        assert jr is not None and jr.ok_count == 1 and jr.failed_count == 1
        assert s.get(CharacterTable, u1).seal_weeks == 1
