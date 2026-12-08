from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.db.repositories import Repos
from app.db.tables import QuestCompletion
from app.domain.character_state import apply_quest
from app.domain.events import DomainEvent
from app.domain.models import Character, GameState
from app.domain.rules_config import RulesConfig
from app.services.exceptions import DuplicateActionError, NotFoundError
from app.services.inbody_service import local_date


@dataclass(frozen=True)
class QuestResult:
    character: Character
    hp_restored: int
    events: tuple[DomainEvent, ...]


def complete_quest(
    session: Session,
    user_id: int,
    quest_code: str,
    now: datetime,
    rules: RulesConfig,
) -> QuestResult:
    """Complete a recovery quest once per day and update character HP/status."""
    quest = rules.recovery_quests.quests.get(quest_code)
    if quest is None:
        raise NotFoundError(f"Unknown recovery quest: {quest_code}", code="QUEST_NOT_FOUND")

    completed_on = local_date(now, rules.seal.timezone)
    repos = Repos(session)
    loaded = repos.game.load(user_id)

    try:
        with session.begin_nested():
            session.add(
                QuestCompletion(
                    user_id=user_id,
                    quest_code=quest_code,
                    completed_on=completed_on,
                    hp_restored=quest.heal_hp,
                )
            )
            session.flush()
    except IntegrityError as exc:
        raise DuplicateActionError(
            f"Quest '{quest_code}' already completed on {completed_on}.",
            code="QUEST_ALREADY_COMPLETED",
        ) from exc

    next_char, events = apply_quest(loaded.state.character, quest, rules)
    next_state = GameState(
        character=next_char,
        bosses=loaded.state.bosses,
        seal_weeks=loaded.state.seal_weeks,
    )
    repos.game.save(
        user_id,
        next_state,
        expected_version=loaded.version,
        previous_state=loaded.state,
        now=now,
    )
    repos.events.add_all(user_id, events, now)

    return QuestResult(
        character=next_char,
        hp_restored=quest.heal_hp,
        events=tuple(events),
    )
