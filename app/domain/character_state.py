from collections.abc import Sequence
from dataclasses import replace

from app.domain.enums import BossStatus, CharacterPhase, CharacterStatus
from app.domain.events import (
    CharacterExhausted,
    CharacterRecovered,
    DomainEvent,
    SealBroken,
    SealEstablished,
)
from app.domain.models import Boss, Character
from app.domain.rules_config import RecoveryQuestDef, RulesConfig


def take_damage(character: Character, amount: int) -> tuple[Character, list[DomainEvent]]:
    """Apply counterattack damage to shield first, then HP; trigger exhaustion at HP 0."""
    if amount <= 0:
        return character, []
    absorbed = min(character.shield, amount)
    hp_damage = amount - absorbed
    next_char = replace(
        character,
        shield=character.shield - absorbed,
        hp=max(0, character.hp - hp_damage),
    )
    if next_char.hp == 0 and character.status is CharacterStatus.ACTIVE:
        return (
            replace(next_char, status=CharacterStatus.EXHAUSTED),
            [CharacterExhausted()],
        )
    return next_char, []


def apply_quest(
    character: Character,
    quest: RecoveryQuestDef,
    rules: RulesConfig,
) -> tuple[Character, list[DomainEvent]]:
    """Restore HP from a recovery quest and lift exhaustion if threshold is reached."""
    hp = min(character.max_hp, character.hp + quest.heal_hp)
    if (
        character.status is CharacterStatus.EXHAUSTED
        and hp >= rules.character.recovery_hp_threshold
    ):
        return (
            replace(character, hp=hp, status=CharacterStatus.ACTIVE),
            [CharacterRecovered(hp=hp)],
        )
    return replace(character, hp=hp), []


def update_phase(
    character: Character,
    bosses: Sequence[Boss],
) -> tuple[Character, list[DomainEvent]]:
    """Transition character phase between BATTLE and SEALED based on active bosses."""
    next_phase = (
        CharacterPhase.BATTLE
        if any(b.status is BossStatus.ACTIVE for b in bosses)
        else CharacterPhase.SEALED
    )
    if next_phase is character.phase:
        return character, []
    event: DomainEvent = (
        SealEstablished() if next_phase is CharacterPhase.SEALED else SealBroken()
    )
    return replace(character, phase=next_phase), [event]
