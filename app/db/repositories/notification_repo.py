from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlmodel import Session, desc, func, select

from app.db.tables import Notification, NotificationSetting


def _insert_ignore_conflict(session: Session, values: dict[str, Any]) -> bool:
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_insert(Notification).values(**values).on_conflict_do_nothing()
    else:
        stmt = sqlite_insert(Notification).values(**values).on_conflict_do_nothing()
    res = session.exec(stmt)
    return bool(res.rowcount and res.rowcount > 0)


class NotificationRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def is_enabled(self, user_id: int, kind: str) -> bool:
        row = self.s.exec(
            select(NotificationSetting).where(
                NotificationSetting.user_id == user_id,
                NotificationSetting.kind == kind,
            )
        ).first()
        return True if row is None else row.enabled

    def set_enabled(self, user_id: int, kind: str, enabled: bool) -> NotificationSetting:
        row = self.s.exec(
            select(NotificationSetting).where(
                NotificationSetting.user_id == user_id,
                NotificationSetting.kind == kind,
            )
        ).first()
        if row is None:
            row = NotificationSetting(user_id=user_id, kind=kind, enabled=enabled)
            self.s.add(row)
        else:
            row.enabled = enabled
        self.s.flush()
        return row

    def enqueue(
        self,
        user_id: int,
        kind: str,
        payload: dict[str, Any],
        scheduled_for: datetime,
        dedupe_key: str | None,
        now: datetime,
    ) -> bool:
        if not self.is_enabled(user_id, kind):
            return False
        values: dict[str, Any] = {
            "user_id": user_id,
            "kind": kind,
            "payload": payload,
            "scheduled_for": scheduled_for,
            "sent_at": None,
            "attempts": 0,
            "read_at": None,
            "dedupe_key": dedupe_key,
            "created_at": now,
        }
        if dedupe_key is not None:
            inserted = _insert_ignore_conflict(self.s, values)
            self.s.flush()
            return inserted
        self.s.add(Notification(**values))
        self.s.flush()
        return True

    def count_kind_since(
        self,
        user_id: int,
        kind: str,
        since: datetime | None = None,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.kind == kind,
            )
        )
        if since is not None:
            stmt = stmt.where(Notification.created_at > since)
        return int(self.s.exec(stmt).one())

    def count_sent_between(self, user_id: int, start: datetime, end: datetime) -> int:
        res = self.s.exec(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.sent_at.is_not(None),
                Notification.sent_at >= start,
                Notification.sent_at < end,
            )
        ).one()
        return int(res)

    def pending_to_dispatch(
        self,
        now: datetime,
        max_attempts: int = 3,
        limit: int = 100,
    ) -> list[Notification]:
        return list(
            self.s.exec(
                select(Notification)
                .where(
                    Notification.sent_at.is_(None),
                    Notification.scheduled_for <= now,
                    Notification.attempts < max_attempts,
                )
                .order_by(Notification.scheduled_for, Notification.id)
                .limit(limit)
            ).all()
        )

    def list_for_user(self, user_id: int, limit: int = 30) -> list[Notification]:
        return list(
            self.s.exec(
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(desc(Notification.created_at), desc(Notification.id))
                .limit(limit)
            ).all()
        )
