import signal

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.timeutil import KST
from app.scheduler.jobs import (
    job_dispatch_notifications,
    job_scan_activity_nudges,
    job_scan_inbody_reminders,
    job_scan_recovery_nudges,
    job_weekly_judgements,
)


def build_scheduler() -> BlockingScheduler:
    """Build the standalone KST APScheduler instance."""
    sched = BlockingScheduler(
        timezone=KST,
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 3600,
        },
    )
    sched.add_job(
        job_weekly_judgements,
        CronTrigger(day_of_week="mon", hour=0, minute=10, timezone=KST),
        id="weekly_judgement",
    )
    sched.add_job(
        job_weekly_judgements,
        CronTrigger(minute=0, timezone=KST),
        id="judgement_reconcile",
    )
    sched.add_job(
        job_scan_inbody_reminders,
        CronTrigger(day_of_week="sat", hour=11, timezone=KST),
        id="scan_inbody",
    )
    sched.add_job(
        job_scan_activity_nudges,
        CronTrigger(hour=20, timezone=KST),
        id="scan_activity",
    )
    sched.add_job(
        job_scan_recovery_nudges,
        CronTrigger(hour=12, timezone=KST),
        id="scan_recovery",
    )
    sched.add_job(
        job_dispatch_notifications,
        IntervalTrigger(minutes=5, timezone=KST),
        id="dispatch",
    )
    return sched


def main() -> None:
    """Run scheduler process with startup reconciliation and graceful shutdown."""
    job_weekly_judgements()
    sched = build_scheduler()

    def _shutdown(_signum, _frame) -> None:
        sched.shutdown(wait=True)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    sched.start()


if __name__ == "__main__":
    main()
