from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlmodel import Session

from app.api.deps import CurrentUser, get_current_user
from app.db.repositories import Repos
from app.db.session import get_session

router = APIRouter(tags=["notifications"])


class NotificationOut(BaseModel):
    id: int
    kind: str
    payload: dict[str, Any]
    scheduled_for: datetime
    sent_at: datetime | None
    read_at: datetime | None
    created_at: datetime


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[NotificationOut]:
    rows = Repos(session).notifications.list_for_user(user.id, limit=limit)
    return [
        NotificationOut(
            id=r.id or 0,
            kind=r.kind,
            payload=r.payload,
            scheduled_for=r.scheduled_for,
            sent_at=r.sent_at,
            read_at=r.read_at,
            created_at=r.created_at,
        )
        for r in rows
    ]
