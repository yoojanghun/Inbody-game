from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete
from sqlmodel import Session, select

from app.api.deps import CurrentUser, get_app_rules, get_current_user
from app.api.limiter import limiter
from app.api.schemas import (
    DeleteAccountRequest,
    LoginRequest,
    SignupRequest,
    TokenOut,
    UserOut,
)
from app.config import Settings, get_settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.repositories.game_state_repo import GameStateRepo
from app.db.session import get_session
from app.db.tables import (
    ActivityLog,
    BossInstance,
    CharacterTable,
    Event,
    InBodyRecord,
    Notification,
    NotificationSetting,
    QuestCompletion,
    Streak,
    User,
    UserTitle,
    WeeklyJudgement,
)
from app.domain.rules_config import RulesConfig
from app.services.exceptions import AuthError, ConflictError

router = APIRouter(tags=["auth"])


@router.post("/auth/signup", status_code=201, response_model=UserOut)
def signup(
    body: SignupRequest,
    session: Session = Depends(get_session),
    rules: RulesConfig = Depends(get_app_rules),
) -> UserOut:
    existing = session.exec(select(User).where(User.email == body.email)).first()
    if existing is not None:
        raise ConflictError("이미 가입된 이메일입니다.", code="EMAIL_ALREADY_EXISTS")

    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
        sex=body.sex,
    )
    session.add(user)
    session.flush()
    assert user.id is not None
    GameStateRepo(session).create_initial(user.id, rules)
    return UserOut(
        id=user.id,
        email=user.email,
        nickname=user.nickname,
        sex=user.sex,
        created_at=user.created_at,
    )


@router.post("/auth/login", response_model=TokenOut)
@limiter.limit("5/minute")
def login(
    request: Request,  # noqa: ARG001 - required by slowapi
    body: LoginRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> TokenOut:
    user = session.exec(select(User).where(User.email == body.email)).first()
    if user is None or user.id is None or not verify_password(body.password, user.password_hash):
        raise AuthError(
            "이메일 또는 비밀번호가 올바르지 않습니다.",
            code="INVALID_CREDENTIALS",
        )
    token = create_access_token(user.id, settings)
    return TokenOut(access_token=token)


@router.get("/me", response_model=UserOut)
def get_me(
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> UserOut:
    row = session.get(User, user.id)
    assert row is not None and row.id is not None
    return UserOut(
        id=row.id,
        email=row.email,
        nickname=row.nickname,
        sex=row.sex,
        created_at=row.created_at,
    )


@router.delete("/me", status_code=204)
def delete_me(
    body: DeleteAccountRequest,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> Response:
    row = session.get(User, user.id)
    if row is None or not verify_password(body.password, row.password_hash):
        raise AuthError("비밀번호가 올바르지 않습니다.", code="INVALID_CREDENTIALS")
    for model in (
        Notification,
        NotificationSetting,
        Event,
        WeeklyJudgement,
        UserTitle,
        Streak,
        QuestCompletion,
        ActivityLog,
        BossInstance,
        InBodyRecord,
        CharacterTable,
    ):
        session.exec(delete(model).where(model.user_id == user.id))
    session.exec(delete(User).where(User.id == user.id))
    return Response(status_code=204)
