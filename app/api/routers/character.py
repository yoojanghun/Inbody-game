from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.api.deps import CurrentUser, get_current_user
from app.api.mappers import character_to_out
from app.api.schemas import CharacterOut
from app.db.repositories import Repos
from app.db.session import get_session
from app.domain.enums import StreakKind

router = APIRouter(tags=["character"])


@router.get("/character", response_model=CharacterOut)
def get_character(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> CharacterOut:
    repos = Repos(session)
    loaded = repos.game.load(user.id)
    streak = repos.activity.get_streak_count(user.id, StreakKind.DILIGENCE)
    titles = sorted(repos.titles.owned_codes(user.id))
    return character_to_out(
        loaded.state.character,
        seal_weeks=loaded.state.seal_weeks,
        diligence_streak=streak,
        titles=titles,
    )
