from sqlmodel import Session

from app.db.repositories.activity_repo import ActivityRepo
from app.db.repositories.event_repo import EventRepo
from app.db.repositories.game_state_repo import GameStateRepo
from app.db.repositories.inbody_repo import InBodyRepo
from app.db.repositories.job_run_repo import JobRunRepo
from app.db.repositories.judgement_repo import JudgementRepo
from app.db.repositories.notification_repo import NotificationRepo
from app.db.repositories.title_repo import TitleRepo


class Repos:
    """Repository bundle bound to a single SQLModel Session."""

    def __init__(self, session: Session) -> None:
        self.inbody = InBodyRepo(session)
        self.game = GameStateRepo(session)
        self.activity = ActivityRepo(session)
        self.events = EventRepo(session)
        self.titles = TitleRepo(session)
        self.judgements = JudgementRepo(session)
        self.notifications = NotificationRepo(session)
        self.job_runs = JobRunRepo(session)
