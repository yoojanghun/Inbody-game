from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.api.deps import get_now
from app.api.limiter import limiter
from app.db.session import get_session
from app.main import app


@pytest.fixture
def api_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _conn_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def api_clock() -> dict[str, datetime]:
    return {"now": datetime(2026, 1, 5, 1, 0, tzinfo=UTC)}


@pytest.fixture
def client(api_session: Session, api_clock: dict[str, datetime]):
    limiter.reset()

    def _override_session():
        try:
            yield api_session
            api_session.commit()
        except Exception:
            api_session.rollback()
            raise

    app.dependency_overrides[get_session] = _override_session
    app.dependency_overrides[get_now] = lambda: api_clock["now"]
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def signup_and_login(
    client: TestClient,
    email: str = "user@example.com",
    password: str = "secret1234",
    nickname: str = "모험가",
) -> str:
    r1 = client.post(
        "/auth/signup",
        json={"email": email, "password": password, "nickname": nickname},
    )
    assert r1.status_code == 201
    r2 = client.post("/auth/login", json={"email": email, "password": password})
    assert r2.status_code == 200
    return r2.json()["access_token"]
