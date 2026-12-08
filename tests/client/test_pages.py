from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from client.api import ApiClient

HOME_PAGE = str(Path(__file__).resolve().parents[2] / "client" / "pages" / "home.py")


def _mock_factory(char_payload: dict, bosses_payload: list[dict], calls: list[str] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request.url.path)
        if request.url.path == "/character":
            return httpx.Response(200, json=char_payload)
        if request.url.path == "/bosses":
            return httpx.Response(200, json=bosses_payload)
        if request.url.path == "/quests":
            return httpx.Response(
                200,
                json={
                    "quests": [
                        {
                            "code": "drink_water",
                            "name": "물 마시기",
                            "heal_hp": 10,
                            "completed_today": False,
                            "available": True,
                        }
                    ]
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    return lambda token: ApiClient("http://test", token=token, transport=transport)


def test_unauthenticated_home_stops_at_login_without_api_calls() -> None:
    calls: list[str] = []
    at = AppTest.from_file(HOME_PAGE)
    at.session_state["_client_factory"] = _mock_factory({}, [], calls=calls)
    at.run()
    assert calls == []
    assert any("로그인" in t.value for t in at.title)


def test_exhausted_home_shows_recovery_first_and_hides_bosses() -> None:
    char = {
        "hp": 0,
        "max_hp": 100,
        "shield": 0,
        "max_shield": 30,
        "status": "exhausted",
        "phase": "battle",
        "seal_weeks": 0,
        "diligence_streak": 2,
        "titles": [],
    }
    boss = {
        "boss_type": "body_fat_excess",
        "metric": "fat",
        "direction": "above",
        "tier": 4,
        "max_hp": 200,
        "current_hp": 150,
        "attack": 8,
        "best_d": 0.15,
        "regress_streak": 0,
        "status": "active",
        "revive_count": 0,
        "crack_weeks": 0,
    }
    at = AppTest.from_file(HOME_PAGE)
    at.session_state["token"] = "t"
    at.session_state["_client_factory"] = _mock_factory(char, [boss])
    at.run()

    assert "회복 퀘스트" in at.subheader[0].value
    assert not any("지방의 군주" in m.value for m in at.markdown)


def test_battle_and_sealed_and_cracked_home_states() -> None:
    # BATTLE
    char_b = {
        "hp": 100,
        "max_hp": 100,
        "shield": 30,
        "max_shield": 30,
        "status": "active",
        "phase": "battle",
        "seal_weeks": 0,
        "diligence_streak": 0,
        "titles": [],
    }
    boss_b = {
        "boss_type": "body_fat_excess",
        "metric": "fat",
        "direction": "above",
        "tier": 4,
        "max_hp": 200,
        "current_hp": 200,
        "attack": 8,
        "best_d": 0.2,
        "regress_streak": 0,
        "status": "active",
        "revive_count": 0,
        "crack_weeks": 0,
    }
    at_b = AppTest.from_file(HOME_PAGE)
    at_b.session_state["token"] = "t"
    at_b.session_state["_client_factory"] = _mock_factory(char_b, [boss_b])
    at_b.run()
    assert any("현재 보스" in s.value for s in at_b.subheader)
    assert any("지방의 군주" in m.value for m in at_b.markdown)

    # SEALED + CRACKED warning
    char_s = {**char_b, "phase": "sealed", "seal_weeks": 3}
    boss_c = {**boss_b, "current_hp": 0, "status": "cracked", "crack_weeks": 1}
    at_s = AppTest.from_file(HOME_PAGE)
    at_s.session_state["token"] = "t"
    at_s.session_state["_client_factory"] = _mock_factory(char_s, [boss_c])
    at_s.run()
    assert any("균열" in w.value for w in at_s.warning)
    assert any("봉인" in sc.value for sc in at_s.success)
