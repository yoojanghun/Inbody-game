import logging
from datetime import datetime, timedelta
from typing import Any, Protocol

from sqlmodel import Session, desc, select

from app.core.timeutil import (
    KST,
    local_date,
    local_datetime,
    next_allowed_dispatch_time,
    week_end_of,
    week_start_of,
)
from app.db.repositories import Repos
from app.db.tables import ActivityLog, CharacterTable, Notification
from app.domain.enums import CharacterPhase, CharacterStatus
from app.domain.rules_config import RulesConfig

logger = logging.getLogger("inbody_rpg.notifications")


class Notifier(Protocol):
    def send(self, user_id: int, kind: str, payload: dict[str, Any]) -> bool: ...


class InAppNotifier:
    """MVP notifier: notifications are already persisted in DB for in-app inbox."""

    def send(self, user_id: int, kind: str, payload: dict[str, Any]) -> bool:  # noqa: ARG002
        logger.info("in_app_notification user_id=%s kind=%s", user_id, kind)
        return True


def _scheduled_time(now: datetime, rules: RulesConfig) -> datetime:
    return next_allowed_dispatch_time(
        now,
        quiet_start=rules.notifications.quiet_hours_start,
        quiet_end=rules.notifications.quiet_hours_end,
        tz=KST,
    )


def scan_inbody_reminders(
    session: Session,
    now: datetime,
    rules: RulesConfig,
) -> int:
    """Create INBODY_REMINDER notifications for SEALED (weekly) and BATTLE (10d+) users."""
    repos = Repos(session)
    today = local_date(now, KST)
    cur_week = week_start_of(today)
    cur_week_end = week_end_of(cur_week)
    scheduled_for = _scheduled_time(now, rules)
    created = 0

    chars = session.exec(select(CharacterTable)).all()
    for ch in chars:
        if ch.phase == CharacterPhase.SEALED.value:
            if not repos.inbody.has_measurement_in_range(ch.user_id, cur_week, cur_week_end):
                ok = repos.notifications.enqueue(
                    user_id=ch.user_id,
                    kind="INBODY_REMINDER",
                    payload={"message": "이번 주 인바디를 가볍게 기록해 볼까요?"},
                    scheduled_for=scheduled_for,
                    dedupe_key=f"inbody:{cur_week.isoformat()}",
                    now=now,
                )
                created += int(ok)
        else:
            latest = repos.inbody.latest_date(ch.user_id)
            if latest is None:
                continue
            days_since = (today - latest).days
            if days_since >= rules.notifications.inbody_battle_days:
                bucket = days_since // rules.notifications.inbody_cooldown_days
                ok = repos.notifications.enqueue(
                    user_id=ch.user_id,
                    kind="INBODY_REMINDER",
                    payload={"message": "최근 몸 상태 변화를 확인해 볼까요?"},
                    scheduled_for=scheduled_for,
                    dedupe_key=f"inbody_battle:{latest.isoformat()}:{bucket}",
                    now=now,
                )
                created += int(ok)
    return created


def scan_activity_nudges(
    session: Session,
    now: datetime,
    rules: RulesConfig,
) -> int:
    """Create ACTIVITY_NUDGE when no activity is logged for 3+ consecutive days."""
    repos = Repos(session)
    today = local_date(now, KST)
    cutoff = today - timedelta(days=rules.notifications.activity_inactivity_days - 1)
    scheduled_for = _scheduled_time(now, rules)
    cooldown_since = now - timedelta(days=rules.notifications.activity_inactivity_days)
    created = 0

    chars = session.exec(select(CharacterTable)).all()
    for ch in chars:
        recent_log = session.exec(
            select(ActivityLog.id)
            .where(
                ActivityLog.user_id == ch.user_id,
                ActivityLog.log_date >= cutoff,
                ActivityLog.log_date <= today,
            )
            .limit(1)
        ).first()
        if recent_log is not None:
            continue
        if repos.notifications.count_kind_since(ch.user_id, "ACTIVITY_NUDGE", cooldown_since) > 0:
            continue
        ok = repos.notifications.enqueue(
            user_id=ch.user_id,
            kind="ACTIVITY_NUDGE",
            payload={"message": "오늘 가볍게 한 가지만 기록해 볼까요?"},
            scheduled_for=scheduled_for,
            dedupe_key=f"activity:{today.isoformat()}",
            now=now,
        )
        created += int(ok)
    return created


def scan_recovery_nudges(
    session: Session,
    now: datetime,
    rules: RulesConfig,
) -> int:
    """Create RECOVERY_NUDGE for EXHAUSTED users (3-day cooldown, max 3 times)."""
    repos = Repos(session)
    today = local_date(now, KST)
    scheduled_for = _scheduled_time(now, rules)
    cooldown_since = now - timedelta(days=rules.notifications.recovery_cooldown_days)
    created = 0

    exhausted_chars = session.exec(
        select(CharacterTable).where(
            CharacterTable.status == CharacterStatus.EXHAUSTED.value
        )
    ).all()
    for ch in exhausted_chars:
        if (
            ch.last_evaluated_at is not None
            and (today - local_date(ch.last_evaluated_at, KST)).days
            < rules.notifications.recovery_exhausted_days
        ):
            continue
        total_sent = repos.notifications.count_kind_since(
            ch.user_id,
            "RECOVERY_NUDGE",
            None,
        )
        if total_sent >= rules.notifications.recovery_max_nudges:
            continue
        if (
            repos.notifications.count_kind_since(ch.user_id, "RECOVERY_NUDGE", cooldown_since)
            > 0
        ):
            continue
        ok = repos.notifications.enqueue(
            user_id=ch.user_id,
            kind="RECOVERY_NUDGE",
            payload={"message": "물 한 잔이나 가벼운 산책으로 컨디션을 회복해 보세요."},
            scheduled_for=scheduled_for,
            dedupe_key=f"recovery:{today.isoformat()}",
            now=now,
        )
        created += int(ok)
    return created


def dispatch_notifications(
    session: Session,
    now: datetime,
    notifier: Notifier,
    rules: RulesConfig,
) -> tuple[int, int]:
    """Dispatch due notifications respecting quiet hours, daily cap, and retry limit."""
    dt_kst = local_datetime(now, KST)
    if (
        dt_kst.hour >= rules.notifications.quiet_hours_start
        or dt_kst.hour < rules.notifications.quiet_hours_end
    ):
        return 0, 0

    day_start_kst = datetime(dt_kst.year, dt_kst.month, dt_kst.day, 0, 0, 0, tzinfo=KST)
    day_end_kst = day_start_kst + timedelta(days=1)

    repos = Repos(session)
    due = repos.notifications.pending_to_dispatch(
        now,
        max_attempts=rules.notifications.max_dispatch_attempts,
    )
    sent = 0
    failed = 0
    for notif in due:
        if (
            repos.notifications.count_sent_between(notif.user_id, day_start_kst, day_end_kst)
            >= rules.notifications.daily_max_per_user
        ):
            continue
        try:
            ok = notifier.send(notif.user_id, notif.kind, notif.payload)
        except Exception:
            logger.exception("notification_send_error id=%s", notif.id)
            ok = False

        if ok:
            notif.sent_at = now
            sent += 1
        else:
            notif.attempts += 1
            failed += 1
        session.flush()
    return sent, failed


def latest_notifications(session: Session, user_id: int, limit: int = 30) -> list[Notification]:
    return list(
        session.exec(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(desc(Notification.created_at), desc(Notification.id))
            .limit(limit)
        ).all()
    )
