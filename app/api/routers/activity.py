from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.deps import CurrentUser, get_app_rules, get_current_user, get_now
from app.api.schemas import ActivityOut, ActivityUpsert
from app.db.repositories import Repos
from app.db.session import get_session
from app.domain.rules_config import RulesConfig
from app.services.activity_service import ActivityInput, log_activity

router = APIRouter(tags=["activity"])


@router.put("/activity-logs/{log_date}", response_model=ActivityOut)
def put_activity_log(
    log_date: date,
    body: ActivityUpsert,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> ActivityOut:
    res = log_activity(
        session,
        user.id,
        ActivityInput(
            log_date=log_date,
            exercised=body.exercised,
            exercise_minutes=body.exercise_minutes,
            meal_logged=body.meal_logged,
            sleep_hours=body.sleep_hours,
        ),
        now,
        rules,
    )
    return ActivityOut(
        log_date=log_date,
        exercised=body.exercised,
        exercise_minutes=body.exercise_minutes,
        meal_logged=body.meal_logged,
        sleep_hours=body.sleep_hours,
        is_diligent=res.is_diligent,
        streak_count=res.streak_count,
        shield_bonus_applied=res.shield_bonus_applied,
        earned_titles=list(res.earned_titles),
    )


@router.get("/activity-logs", response_model=list[ActivityOut])
def get_activity_logs(
    from_date: date = Query(...),
    to_date: date = Query(...),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> list[ActivityOut]:
    rows = Repos(session).activity.list_range(user.id, from_date=from_date, to_date=to_date)
    return [
        ActivityOut(
            log_date=r.log_date,
            exercised=r.exercised,
            exercise_minutes=r.exercise_minutes,
            meal_logged=r.meal_logged,
            sleep_hours=r.sleep_hours,
            is_diligent=r.is_diligent,
        )
        for r in rows
    ]
