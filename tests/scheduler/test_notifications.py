from datetime import UTC, date, datetime, timedelta

from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.timeutil import KST
from app.db.repositories import Repos
from app.db.tables import CharacterTable, Notification, User
from app.domain.enums import CharacterPhase, CharacterStatus
from app.domain.rules_config import RulesConfig
from app.services.notification_service import (
    InAppNotifier,
    dispatch_notifications,
    scan_activity_nudges,
    scan_inbody_reminders,
    scan_recovery_nudges,
)


def _session():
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
    return Session(engine)


def _add_user(s: Session, email: str, rules: RulesConfig) -> int:
    u = User(email=email, password_hash="h", nickname="hero")
    s.add(u)
    s.flush()
    assert u.id is not None
    Repos(s).game.create_initial(u.id, rules)
    s.commit()
    return u.id


class _FailingNotifier:
    def send(self, user_id: int, kind: str, payload: dict) -> bool:
        return False


def test_quiet_hours_daily_cap_and_dedupe(rules: RulesConfig) -> None:
    with _session() as s:
        uid = _add_user(s, "n1@ex.com", rules)
        repos = Repos(s)
        night = datetime(2026, 12, 7, 23, 0, tzinfo=KST)

        # 밤 23:00에 2건 생성 -> scheduled_for는 익일 08:00 KST
        repos.notifications.enqueue(
            uid,
            "INBODY_REMINDER",
            {"m": 1},
            datetime(2026, 12, 8, 8, 0, tzinfo=KST).astimezone(UTC),
            "k1",
            night,
        )
        repos.notifications.enqueue(
            uid,
            "ACTIVITY_NUDGE",
            {"m": 2},
            datetime(2026, 12, 8, 8, 0, tzinfo=KST).astimezone(UTC),
            "k2",
            night,
        )
        # 같은 dedupe_key 중복 스캔 -> 무시
        assert (
            repos.notifications.enqueue(
                uid,
                "INBODY_REMINDER",
                {"m": 1},
                datetime(2026, 12, 8, 8, 0, tzinfo=KST).astimezone(UTC),
                "k1",
                night,
            )
            is False
        )
        s.commit()

        # 방해 금지 시간(23:30 KST)에는 발송 0건
        night_res = dispatch_notifications(
            s, datetime(2026, 12, 7, 23, 30, tzinfo=KST), InAppNotifier(), rules
        )
        assert night_res == (0, 0)

        # 다음 날 08:05 KST -> 하루 상한 1건만 발송
        sent, failed = dispatch_notifications(
            s, datetime(2026, 12, 8, 8, 5, tzinfo=KST), InAppNotifier(), rules
        )
        assert (sent, failed) == (1, 0)


def test_recovery_nudge_cooldown_max_3_and_opt_out(rules: RulesConfig) -> None:
    with _session() as s:
        u1 = _add_user(s, "ex@ex.com", rules)
        u2 = _add_user(s, "optout@ex.com", rules)

        for uid in (u1, u2):
            ch = s.get(CharacterTable, uid)
            assert ch is not None
            ch.status = CharacterStatus.EXHAUSTED.value
            ch.hp = 0
            ch.last_evaluated_at = datetime(2026, 12, 1, 10, 0, tzinfo=KST).astimezone(UTC)
        Repos(s).notifications.set_enabled(u2, "RECOVERY_NUDGE", False)
        s.commit()

        # 3일 간격으로 4번 스캔 -> u1은 최대 3회만, u2는 수신 거부로 0회
        for i in range(4):
            now = datetime(2026, 12, 4, 12, 0, tzinfo=KST) + timedelta(days=i * 3)
            scan_recovery_nudges(s, now, rules)
        s.commit()

        rows_u1 = s.exec(select(Notification).where(Notification.user_id == u1)).all()
        rows_u2 = s.exec(select(Notification).where(Notification.user_id == u2)).all()
        assert len(rows_u1) == 3
        assert len(rows_u2) == 0


def test_dispatch_failure_stops_after_3_attempts(rules: RulesConfig) -> None:
    with _session() as s:
        uid = _add_user(s, "fail@ex.com", rules)
        day_time = datetime(2026, 12, 8, 12, 0, tzinfo=KST)
        Repos(s).notifications.enqueue(uid, "ACTIVITY_NUDGE", {}, day_time, "d1", day_time)
        s.commit()

        for _ in range(4):
            dispatch_notifications(s, day_time + timedelta(minutes=5), _FailingNotifier(), rules)
        row = s.exec(select(Notification).where(Notification.user_id == uid)).one()
        assert row.attempts == 3
        assert row.sent_at is None


def test_scan_inbody_and_activity_nudges(rules: RulesConfig) -> None:
    with _session() as s:
        uid = _add_user(s, "sealed@ex.com", rules)
        ch = s.get(CharacterTable, uid)
        assert ch is not None
        ch.phase = CharacterPhase.SEALED.value
        ch.sealed_on = date(2026, 12, 1)
        s.commit()

        sat = datetime(2026, 12, 12, 11, 0, tzinfo=KST)
        assert scan_inbody_reminders(s, sat, rules) == 1
        assert scan_inbody_reminders(s, sat, rules) == 0
        assert scan_activity_nudges(s, sat, rules) == 1
