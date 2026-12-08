from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.deps import CurrentUser, get_app_rules, get_current_user, get_now
from app.api.mappers import boss_to_out, character_to_out
from app.api.schemas import EventListOut, EventOut, SummaryCardOut
from app.db.repositories import Repos
from app.db.session import get_session
from app.domain.enums import StreakKind
from app.domain.rules_config import RulesConfig
from app.services.summary_service import get_summary_card

router = APIRouter(tags=["events"])


@router.get("/events", response_model=EventListOut)
def list_events(
    limit: int = Query(default=20, ge=1, le=100),
    before: int | None = Query(default=None),
    event_type: str | None = Query(default=None, alias="type"),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> EventListOut:
    rows, next_cursor = Repos(session).events.list_cursor(
        user.id,
        limit=limit,
        before_id=before,
        event_type=event_type,
    )
    return EventListOut(
        items=[
            EventOut(
                id=r.id,
                type=r.type,
                payload=r.payload,
                created_at=r.created_at,
            )
            for r in rows
        ],
        next_cursor=next_cursor,
    )


@router.get("/summary-card", response_model=SummaryCardOut)
def summary_card(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> SummaryCardOut:
    card = get_summary_card(session, user.id, now, rules)
    streak = Repos(session).activity.get_streak_count(user.id, StreakKind.DILIGENCE)
    return SummaryCardOut(
        character=character_to_out(
            card.character,
            seal_weeks=card.seal_weeks,
            diligence_streak=streak,
            titles=list(card.titles),
        ),
        display_stats=card.display_stats,
        bosses=[boss_to_out(b) for b in card.bosses],
        seal_weeks=card.seal_weeks,
        titles=list(card.titles),
        recent_events=card.recent_events,
    )
