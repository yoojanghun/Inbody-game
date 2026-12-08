from datetime import datetime

from app.config import get_settings
from app.core.timeutil import KST
from app.scheduler.main import build_scheduler


def test_weekly_job_fires_monday_0010_kst() -> None:
    sched = build_scheduler()
    job = sched.get_job("weekly_judgement")
    assert job is not None
    base = datetime(2026, 12, 3, 12, 0, tzinfo=KST)  # 목요일
    assert job.trigger.get_next_fire_time(None, base) == datetime(
        2026, 12, 7, 0, 10, tzinfo=KST
    )


def test_scheduler_jobs_and_web_default_disabled() -> None:
    sched = build_scheduler()
    job_ids = {j.id for j in sched.get_jobs()}
    assert job_ids == {
        "weekly_judgement",
        "judgement_reconcile",
        "scan_inbody",
        "scan_activity",
        "scan_recovery",
        "dispatch",
    }
    assert sched._job_defaults["coalesce"] is True
    assert sched._job_defaults["max_instances"] == 1
    assert sched._job_defaults["misfire_grace_time"] == 3600

    assert get_settings().scheduler_enabled is False
