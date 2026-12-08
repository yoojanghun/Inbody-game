from datetime import datetime

from sqlmodel import Session, select

from app.db.tables import UserTitle


class TitleRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def owned_codes(self, user_id: int) -> set[str]:
        rows = self.s.exec(
            select(UserTitle.title_code).where(UserTitle.user_id == user_id)
        ).all()
        return set(rows)

    def grant(self, user_id: int, title_code: str, earned_at: datetime) -> bool:
        existing = self.s.exec(
            select(UserTitle.id)
            .where(UserTitle.user_id == user_id, UserTitle.title_code == title_code)
            .limit(1)
        ).first()
        if existing is not None:
            return False
        self.s.add(
            UserTitle(user_id=user_id, title_code=title_code, earned_at=earned_at)
        )
        self.s.flush()
        return True
