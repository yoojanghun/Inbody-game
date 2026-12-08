from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.deps import CurrentUser, get_app_rules, get_current_user, get_now
from app.api.mappers import (
    boss_to_out,
    character_to_out,
    domain_event_to_out,
    events_to_battle_out,
    inbody_row_to_out,
)
from app.api.schemas import InBodyCreate, InBodyOut, InBodyResultOut
from app.db.repositories import Repos
from app.db.session import get_session
from app.domain.enums import StreakKind
from app.domain.rules_config import RulesConfig
from app.services.inbody_service import InBodyInput, record_inbody

router = APIRouter(tags=["inbody"])


@router.post("/inbody", status_code=201, response_model=InBodyResultOut)
def post_inbody(
    body: InBodyCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> InBodyResultOut:
    payload = InBodyInput(
        measured_on=body.measured_on,
        skeletal_muscle_kg=body.skeletal_muscle_kg,
        body_fat_pct=body.body_fat_pct,
        visceral_fat_level=body.visceral_fat_level,
        muscle_std_min=body.muscle_std.min,
        muscle_std_max=body.muscle_std.max,
        fat_std_min=body.fat_std.min,
        fat_std_max=body.fat_std.max,
    )
    res = record_inbody(session, user.id, payload, now, rules)
    repos = Repos(session)
    rows = repos.inbody.list_paginated(user.id, limit=1, offset=0)
    streak = repos.activity.get_streak_count(user.id, StreakKind.DILIGENCE)
    titles = sorted(repos.titles.owned_codes(user.id))

    return InBodyResultOut(
        record=inbody_row_to_out(rows[0]),
        battle=events_to_battle_out(res.events),
        character=character_to_out(
            res.state.character,
            seal_weeks=res.state.seal_weeks,
            diligence_streak=streak,
            titles=titles,
        ),
        bosses=[boss_to_out(b) for b in res.state.bosses],
        events=[domain_event_to_out(e, now) for e in res.events],
        evaluated=res.evaluated,
    )


@router.get("/inbody", response_model=list[InBodyOut])
def list_inbody(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[InBodyOut]:
    rows = Repos(session).inbody.list_paginated(user.id, limit=limit, offset=offset)
    return [inbody_row_to_out(r) for r in rows]
