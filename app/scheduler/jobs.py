from datetime import UTC, datetime

from app.config import get_rules
from app.db.repositories import Repos
from app.db.session import session_scope
from app.services.notification_service import (
    InAppNotifier,
    dispatch_notifications,
    scan_activity_nudges,
    scan_inbody_reminders,
    scan_recovery_nudges,
)
from app.services.weekly_judgement_service import run_weekly_judgements


def job_weekly_judgements(now: datetime | None = None) -> None:
    run_weekly_judgements(now=now or datetime.now(UTC))


def job_scan_inbody_reminders(now: datetime | None = None) -> None:
    ts = now or datetime.now(UTC)
    rules = get_rules()
    with session_scope() as s:
        count = scan_inbody_reminders(s, ts, rules)
        Repos(s).job_runs.record("scan_inbody", ts, datetime.now(UTC), ok_count=count)


def job_scan_activity_nudges(now: datetime | None = None) -> None:
    ts = now or datetime.now(UTC)
    rules = get_rules()
    with session_scope() as s:
        count = scan_activity_nudges(s, ts, rules)
        Repos(s).job_runs.record("scan_activity", ts, datetime.now(UTC), ok_count=count)


def job_scan_recovery_nudges(now: datetime | None = None) -> None:
    ts = now or datetime.now(UTC)
    rules = get_rules()
    with session_scope() as s:
        count = scan_recovery_nudges(s, ts, rules)
        Repos(s).job_runs.record("scan_recovery", ts, datetime.now(UTC), ok_count=count)


def job_dispatch_notifications(now: datetime | None = None) -> None:
    ts = now or datetime.now(UTC)
    rules = get_rules()
    notifier = InAppNotifier()
    with session_scope() as s:
        sent, failed = dispatch_notifications(s, ts, notifier, rules)
        Repos(s).job_runs.record(
            "dispatch_notifications",
            ts,
            datetime.now(UTC),
            ok_count=sent,
            failed_count=failed,
        )
