from datetime import UTC, datetime

from fastapi.testclient import TestClient

from tests.api.conftest import signup_and_login


def _inbody_payload(
    measured_on: str = "2026-01-05",
    fat: float = 30.0,
    muscle: float = 32.0,
    visceral: int = 6,
) -> dict:
    return {
        "measured_on": measured_on,
        "skeletal_muscle_kg": muscle,
        "body_fat_pct": fat,
        "visceral_fat_level": visceral,
        "muscle_std": {"min": 28.0, "max": 36.0},
        "fat_std": {"min": 10.0, "max": 25.0},
    }


def test_auth_requires_token_and_rejects_invalid(client: TestClient) -> None:
    assert client.get("/character").status_code == 401
    r_bad = client.get("/character", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert r_bad.status_code == 401
    assert r_bad.json()["error"]["code"] == "INVALID_TOKEN"


def test_signup_duplicate_and_wrong_password(client: TestClient) -> None:
    signup_and_login(client, email="dup@example.com")
    r_dup = client.post(
        "/auth/signup",
        json={"email": "dup@example.com", "password": "password123", "nickname": "중복"},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    r_wrong_pw = client.post(
        "/auth/login",
        json={"email": "dup@example.com", "password": "wrong"},
    )
    r_no_user = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "wrong"},
    )
    assert r_wrong_pw.status_code == 401
    assert r_no_user.status_code == 401
    assert r_wrong_pw.json() == r_no_user.json()


def test_user_isolation(client: TestClient) -> None:
    token_a = signup_and_login(client, email="a@example.com", nickname="A")
    token_b = signup_and_login(client, email="b@example.com", nickname="B")

    r = client.post(
        "/inbody",
        json=_inbody_payload("2026-01-05", fat=30.0),
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert r.status_code == 201

    bosses_b = client.get("/bosses", headers={"Authorization": f"Bearer {token_b}"})
    assert bosses_b.status_code == 200
    assert bosses_b.json() == []


def test_inbody_validation_and_backdate(client: TestClient) -> None:
    token = signup_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    # 범위 초과, min >= max, 미래 날짜, 알 수 없는 필드 -> 422
    r_bad_fat = client.post("/inbody", json=_inbody_payload(fat=150.0), headers=headers)
    assert r_bad_fat.status_code == 422
    bad_std = _inbody_payload()
    bad_std["fat_std"] = {"min": 25.0, "max": 10.0}
    assert client.post("/inbody", json=bad_std, headers=headers).status_code == 422
    r_future = client.post("/inbody", json=_inbody_payload("2026-01-06"), headers=headers)
    assert r_future.status_code == 422

    extra_field = _inbody_payload()
    extra_field["unknown"] = 1
    assert client.post("/inbody", json=extra_field, headers=headers).status_code == 422

    # 정상 입력 후 과거 날짜 역행 -> 409
    r_ok = client.post("/inbody", json=_inbody_payload("2026-01-05"), headers=headers)
    assert r_ok.status_code == 201
    r_back = client.post("/inbody", json=_inbody_payload("2026-01-03"), headers=headers)
    assert r_back.status_code == 409
    assert r_back.json()["error"]["code"] == "BACKDATED_MEASUREMENT"


def test_inbody_same_day_reentry_and_improvement(
    client: TestClient,
    api_clock: dict[str, datetime],
) -> None:
    token = signup_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    r1 = client.post("/inbody", json=_inbody_payload("2026-01-05", fat=30.0), headers=headers)
    assert r1.status_code == 201
    data1 = r1.json()
    assert data1["evaluated"] is True
    assert data1["bosses"][0]["current_hp"] == 200

    # 당일 재입력 -> evaluated=False
    r2 = client.post("/inbody", json=_inbody_payload("2026-01-05", fat=28.0), headers=headers)
    assert r2.status_code == 201
    assert r2.json()["evaluated"] is False

    # 7일 뒤 개선 입력 -> battle.damaged에 데미지 포함
    api_clock["now"] = datetime(2026, 1, 12, 1, 0, tzinfo=UTC)
    r3 = client.post("/inbody", json=_inbody_payload("2026-01-12", fat=27.0), headers=headers)
    assert r3.status_code == 201
    data3 = r3.json()
    assert data3["evaluated"] is True
    assert data3["battle"]["damaged"]["body_fat_excess"] > 0


def test_quests_activity_events_and_no_sensitive_fields(
    client: TestClient,
    api_clock: dict[str, datetime],
    api_session,
) -> None:
    token = signup_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}

    # 없는 퀘스트 -> 404
    assert client.post("/quests/unknown/complete", headers=headers).status_code == 404

    # 퀘스트 완료 및 중복 -> 409
    q1 = client.post("/quests/drink_water/complete", headers=headers)
    assert q1.status_code == 200
    q2 = client.post("/quests/drink_water/complete", headers=headers)
    assert q2.status_code == 409
    assert q2.json()["error"]["code"] == "QUEST_ALREADY_COMPLETED"

    # 활동 기록 PUT 2회 멱등성
    act_body = {"exercised": True, "exercise_minutes": 40, "meal_logged": True, "sleep_hours": 7.5}
    a1 = client.put("/activity-logs/2026-01-05", json=act_body, headers=headers)
    a2 = client.put("/activity-logs/2026-01-05", json=act_body, headers=headers)
    assert a1.status_code == 200 and a2.status_code == 200
    assert a1.json()["is_diligent"] is True
    assert a2.json()["streak_count"] == 1

    # 인바디 3회 입력해 이벤트 생성 후 커서 페이지네이션 검증
    client.post("/inbody", json=_inbody_payload("2026-01-05", fat=30.0), headers=headers)
    api_clock["now"] = datetime(2026, 1, 8, 1, 0, tzinfo=UTC)
    client.post("/inbody", json=_inbody_payload("2026-01-08", fat=28.0), headers=headers)
    api_clock["now"] = datetime(2026, 1, 12, 1, 0, tzinfo=UTC)
    client.post("/inbody", json=_inbody_payload("2026-01-12", fat=26.0), headers=headers)

    p1 = client.get("/events?limit=2", headers=headers).json()
    assert len(p1["items"]) == 2
    assert p1["next_cursor"] is not None
    p2 = client.get(f"/events?limit=2&before={p1['next_cursor']}", headers=headers).json()
    ids1 = {e["id"] for e in p1["items"]}
    ids2 = {e["id"] for e in p2["items"]}
    assert ids1.isdisjoint(ids2)

    # 민감/내부 필드 누출 방지 + 요약 카드 + 계정 삭제
    me = client.get("/me", headers=headers).json()
    assert "password_hash" not in me
    ch = client.get("/character", headers=headers).json()
    assert "version" not in ch
    summary = client.get("/summary-card", headers=headers)
    assert summary.status_code == 200

    # 잘못된 비밀번호로 삭제 시 401
    r_bad_del = client.request("DELETE", "/me", json={"password": "wrong"}, headers=headers)
    assert r_bad_del.status_code == 401

    # 올바른 비밀번호로 삭제 시 204 + 모든 user_id 테이블에서 0행 검증
    r_del = client.request("DELETE", "/me", json={"password": "secret1234"}, headers=headers)
    assert r_del.status_code == 204
    assert client.get("/me", headers=headers).status_code == 401

    from sqlalchemy import select as sa_select
    from sqlmodel import SQLModel

    for table in SQLModel.metadata.tables.values():
        if "user_id" in table.c:
            rows = api_session.exec(sa_select(table).where(table.c.user_id == me["id"])).all()
            assert rows == [], f"Leftover rows in {table.name}"
