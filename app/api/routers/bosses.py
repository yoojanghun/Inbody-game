from datetime import datetime

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.api.deps import CurrentUser, get_app_rules, get_current_user, get_now
from app.api.mappers import boss_to_out
from app.api.schemas import BossOut
from app.db.repositories import Repos
from app.db.session import get_session
from app.domain.rules_config import RulesConfig
from app.domain.trend import compute_trend
from app.services.inbody_service import local_date

router = APIRouter(tags=["bosses"])


@router.get("/bosses", response_model=list[BossOut])
def get_bosses(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    rules: RulesConfig = Depends(get_app_rules),
) -> list[BossOut]:
    repos = Repos(session)
    loaded = repos.game.load(user.id)
    today = local_date(now, rules.seal.timezone)
    history = repos.inbody.history(user.id, until=today, days=45)

    out: list[BossOut] = []
    for boss in loaded.state.bosses:
        tp = compute_trend(
            history[boss.metric],
            as_of=today,
            window_days=rules.trend.default_window_days,
        )
        out.append(boss_to_out(boss, tp))
    return out
