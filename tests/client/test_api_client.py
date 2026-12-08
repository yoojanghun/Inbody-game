import httpx
import pytest

from client.api import ApiClient, ApiError, SessionExpired


def test_api_client_sends_bearer_and_maps_errors() -> None:
    seen_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_auth.append(request.headers.get("Authorization"))
        if request.url.path == "/character":
            return httpx.Response(200, json={"hp": 100, "max_hp": 100})
        if request.url.path == "/expired":
            return httpx.Response(
                401, json={"error": {"code": "INVALID_TOKEN", "message": "expired"}}
            )
        if request.url.path == "/quests/drink_water/complete":
            return httpx.Response(
                409,
                json={"error": {"code": "QUEST_ALREADY_COMPLETED", "message": "dup"}},
            )
        if request.url.path == "/slow":
            raise httpx.ReadTimeout("timed out")
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = ApiClient("http://test", token="my-jwt", transport=transport)

    assert client.get_character()["hp"] == 100
    assert seen_auth[-1] == "Bearer my-jwt"

    with pytest.raises(SessionExpired):
        client._request("GET", "/expired")

    with pytest.raises(ApiError) as exc_info:
        client.complete_quest("drink_water")
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "QUEST_ALREADY_COMPLETED"

    with pytest.raises(ApiError) as timeout_info:
        client._request("GET", "/slow")
    assert timeout_info.value.code == "TIMEOUT"
