from datetime import date, datetime

from sqlmodel import Session, select

from app.db.tables import WeeklyJudgement
from app.domain.enums import JudgementResult


class JudgementRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def exists(self, user_id: int, week_start: date) -> bool:
        row = self.s.exec(
            select(WeeklyJudgement.id)
            .where(
                WeeklyJudgement.user_id == user_id,
                WeeklyJudgement.week_start == week_start,
            )
            .limit(1)
        ).first()
        return row is not None

    def add(
        self,
        user_id: int,
        week_start: date,
        result: JudgementResult,
        created_at: datetime,
    ) -> WeeklyJudgement:
        row = WeeklyJudgement(
            user_id=user_id,
            week_start=week_start,
            result=result.value,
            created_at=created_at,
        )
        self.s.add(row)
        self.s.flush()
        return row
