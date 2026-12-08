from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.config import Settings, get_rules, get_settings
from app.core.security import decode_access_token
from app.db.session import get_session
from app.db.tables import User
from app.domain.rules_config import RulesConfig
from app.services.exceptions import AuthError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    nickname: str


def get_now() -> datetime:
    """Return current UTC timestamp (overridable in tests)."""
    return datetime.now(UTC)


def get_app_rules() -> RulesConfig:
    """Return cached RulesConfig."""
    return get_rules()


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    """Authenticate Bearer JWT and return the active user."""
    if not token:
        raise AuthError("인증 토큰이 필요합니다.", code="MISSING_TOKEN")
    user_id = decode_access_token(token, settings)
    user = session.get(User, user_id)
    if user is None or user.id is None:
        raise AuthError("유효하지 않은 사용자입니다.", code="INVALID_TOKEN")
    return CurrentUser(id=user.id, email=user.email, nickname=user.nickname)
