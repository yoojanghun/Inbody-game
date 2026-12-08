from datetime import datetime

from sqlmodel import Session, desc, select

from app.db.tables import JobRun


class JobRunRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def record(
        self,
        job_name: str,
        started_at: datetime,
        finished_at: datetime,
        ok_count: int = 0,
        failed_count: int = 0,
        error: str | None = None,
    ) -> JobRun:
        row = JobRun(
            job_name=job_name,
            started_at=started_at,
            finished_at=finished_at,
            ok_count=ok_count,
            failed_count=failed_count,
            error=error[:500] if error else None,
        )
        self.s.add(row)
        self.s.flush()
        return row

    def latest(self, job_name: str) -> JobRun | None:
        return self.s.exec(
            select(JobRun)
            .where(JobRun.job_name == job_name)
            .order_by(desc(JobRun.started_at), desc(JobRun.id))
            .limit(1)
        ).first()
