from datetime import datetime

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.api.deps import CurrentUser, get_app_rules, get_current_user, get_now
from app.api.mappers import character_to_out, domain_event_to_out
from app.api.schemas import QuestCompleteOut, QuestListOut, QuestOut
from app.db.repositories import Repos
from app.db.session import get_session
from app.db.tables import QuestCompletion
from app.domain.enums import StreakKind
from app.domain.rules_config import RulesConfig
from app.services.inbody_service import local_date
from app.services.quest_service import complete_quest

router = APIRouter(tags=["quests"])


@router.get("/quests", response_model=QuestListOut)
def list_quests(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> QuestListOut:
    today = local_date(now, rules.seal.timezone)
    completed = set(
        session.exec(
            select(QuestCompletion.quest_code).where(
                QuestCompletion.user_id == user.id,
                QuestCompletion.completed_on == today,
            )
        ).all()
    )
    loaded = Repos(session).game.load(user.id)
    needs_heal = loaded.state.character.hp < loaded.state.character.max_hp

    items = [
        QuestOut(
            code=q.code,
            name=q.name,
            heal_hp=q.heal_hp,
            completed_today=q.code in completed,
            available=(q.code not in completed) and needs_heal,
        )
        for q in rules.recovery_quests.quests.values()
    ]
    return QuestListOut(quests=items)


@router.post("/quests/{code}/complete", response_model=QuestCompleteOut)
def post_complete_quest(
    code: str,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> QuestCompleteOut:
    res = complete_quest(session, user.id, code, now, rules)
    repos = Repos(session)
    loaded = repos.game.load(user.id)
    streak = repos.activity.get_streak_count(user.id, StreakKind.DILIGENCE)
    titles = sorted(repos.titles.owned_codes(user.id))

    return QuestCompleteOut(
        quest_code=code,
        hp_restored=res.hp_restored,
        character=character_to_out(
            res.character,
            seal_weeks=loaded.state.seal_weeks,
            diligence_streak=streak,
            titles=titles,
        ),
        events=[domain_event_to_out(e, now) for e in res.events],
    )
