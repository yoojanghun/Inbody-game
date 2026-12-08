from datetime import date, timedelta

from sqlmodel import Session, select

from app.db.tables import ActivityLog, Streak
from app.domain.enums import StreakKind


class ActivityRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def upsert(self, log: ActivityLog) -> ActivityLog:
        existing = self.s.exec(
            select(ActivityLog).where(
                ActivityLog.user_id == log.user_id,
                ActivityLog.log_date == log.log_date,
            )
        ).first()
        if existing is None:
            self.s.add(log)
            self.s.flush()
            return log

        existing.exercised = log.exercised
        existing.exercise_minutes = log.exercise_minutes
        existing.meal_logged = log.meal_logged
        existing.sleep_hours = log.sleep_hours
        existing.is_diligent = log.is_diligent
        self.s.flush()
        return existing

    def diligent_days(self, user_id: int, until: date, days: int = 60) -> set[date]:
        since = until - timedelta(days=days - 1)
        rows = self.s.exec(
            select(ActivityLog.log_date).where(
                ActivityLog.user_id == user_id,
                ActivityLog.log_date >= since,
                ActivityLog.log_date <= until,
                ActivityLog.is_diligent.is_(True),
            )
        ).all()
        return set(rows)

    def upsert_streak(
        self,
        user_id: int,
        kind: StreakKind,
        current_count: int,
        updated_on: date | None,
    ) -> Streak:
        existing = self.s.exec(
            select(Streak).where(
                Streak.user_id == user_id,
                Streak.kind == kind.value,
            )
        ).first()
        if existing is None:
            row = Streak(
                user_id=user_id,
                kind=kind.value,
                current_count=current_count,
                best_count=current_count,
                updated_on=updated_on,
            )
            self.s.add(row)
            self.s.flush()
            return row

        existing.current_count = current_count
        existing.best_count = max(existing.best_count, current_count)
        existing.updated_on = updated_on
        self.s.flush()
        return existing

    def get_streak_count(self, user_id: int, kind: StreakKind) -> int:
        row = self.s.exec(
            select(Streak.current_count).where(
                Streak.user_id == user_id,
                Streak.kind == kind.value,
            )
        ).first()
        return int(row) if row is not None else 0

    def list_range(
        self,
        user_id: int,
        from_date: date,
        to_date: date,
    ) -> list[ActivityLog]:
        return list(
            self.s.exec(
                select(ActivityLog)
                .where(
                    ActivityLog.user_id == user_id,
                    ActivityLog.log_date >= from_date,
                    ActivityLog.log_date <= to_date,
                )
                .order_by(ActivityLog.log_date)
            ).all()
        )
