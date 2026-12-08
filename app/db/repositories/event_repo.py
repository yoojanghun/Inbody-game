from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlmodel import Session, desc, select

from app.db.tables import Event
from app.domain.events import DomainEvent


def _insert_ignore_conflict(session: Session, values: dict[str, Any]) -> bool:
    """Insert an Event row using ON CONFLICT DO NOTHING; return True if inserted."""
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_insert(Event).values(**values).on_conflict_do_nothing()
    else:
        stmt = sqlite_insert(Event).values(**values).on_conflict_do_nothing()
    res = session.exec(stmt)
    return bool(res.rowcount and res.rowcount > 0)


class EventRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def add_all(
        self,
        user_id: int,
        events: Sequence[DomainEvent | tuple[DomainEvent, str | None]],
        now: datetime,
    ) -> list[DomainEvent]:
        """Persist domain events; deduplicated items return only newly inserted events."""
        inserted: list[DomainEvent] = []
        for item in events:
            if isinstance(item, tuple):
                ev, dedupe_key = item
            else:
                ev, dedupe_key = item, None

            values = {
                "user_id": user_id,
                "type": type(ev).__name__,
                "dedupe_key": dedupe_key,
                "payload": asdict(ev),
                "created_at": now,
            }
            if dedupe_key is not None:
                if _insert_ignore_conflict(self.s, values):
                    inserted.append(ev)
            else:
                self.s.add(Event(**values))
                inserted.append(ev)
        self.s.flush()
        return inserted

    def list_recent(self, user_id: int, limit: int = 20) -> list[Event]:
        return list(
            self.s.exec(
                select(Event)
                .where(Event.user_id == user_id)
                .order_by(desc(Event.created_at), desc(Event.id))
                .limit(limit)
            ).all()
        )

    def list_cursor(
        self,
        user_id: int,
        limit: int = 20,
        before_id: int | None = None,
        event_type: str | None = None,
    ) -> tuple[list[Event], int | None]:
        stmt = select(Event).where(Event.user_id == user_id)
        if before_id is not None:
            stmt = stmt.where(Event.id < before_id)
        if event_type is not None:
            stmt = stmt.where(Event.type == event_type)
        rows = list(self.s.exec(stmt.order_by(desc(Event.id)).limit(limit + 1)).all())
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor = items[-1].id if has_more and items else None
        return items, next_cursor

    def exists(self, user_id: int, dedupe_key: str) -> bool:
        row = self.s.exec(
            select(Event.id)
            .where(Event.user_id == user_id, Event.dedupe_key == dedupe_key)
            .limit(1)
        ).first()
        return row is not None
