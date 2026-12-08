import pytest
from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.db.repositories.game_state_repo import GameStateRepo
from app.db.tables import User
from app.domain.rules_config import RulesConfig


@pytest.fixture
def db_engine():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _conn_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture
def session(db_engine):
    with Session(db_engine) as s:
        yield s


@pytest.fixture
def user_id(session: Session, rules: RulesConfig) -> int:
    user = User(
        email="hero@example.com",
        password_hash="hashed",
        nickname="모험가",
    )
    session.add(user)
    session.flush()
    assert user.id is not None
    GameStateRepo(session).create_initial(user.id, rules)
    session.commit()
    return user.id
