from typing import Any

import httpx


class SessionExpired(Exception):
    """Raised on HTTP 401 so UI clears token and prompts login."""


class ApiError(Exception):
    """Raised on non-401 API errors with structured error code and message."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class ApiClient:
    """Thin HTTP client wrapping FastAPI endpoints."""

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._c = httpx.Client(base_url=base_url, timeout=10.0, transport=transport)
        self._token = token

    def _request(self, method: str, path: str, **kw: Any) -> Any:
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else {}
        try:
            r = self._c.request(method, path, headers=headers, **kw)
        except httpx.TimeoutException as exc:
            raise ApiError(
                504,
                "TIMEOUT",
                "서버 응답이 지연되고 있어요. 잠시 후 다시 시도해 주세요.",
            ) from exc
        except httpx.RequestError as exc:
            raise ApiError(503, "NETWORK_ERROR", "서버에 연결할 수 없어요.") from exc

        if r.status_code == 401:
            raise SessionExpired("로그인이 만료되었어요.")
        if r.is_error:
            try:
                err = r.json().get("error", {})
            except ValueError:
                err = {}
            raise ApiError(
                r.status_code,
                str(err.get("code", "UNKNOWN_ERROR")),
                str(err.get("message", r.text)),
            )
        if r.status_code == 204:
            return None
        return r.json()

    def signup(
        self,
        email: str,
        password: str,
        nickname: str,
        sex: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "email": email,
            "password": password,
            "nickname": nickname,
        }
        if sex:
            payload["sex"] = sex
        return self._request("POST", "/auth/signup", json=payload)

    def login(self, email: str, password: str) -> str:
        res = self._request("POST", "/auth/login", json={"email": email, "password": password})
        return str(res["access_token"])

    def get_me(self) -> dict[str, Any]:
        return self._request("GET", "/me")

    def get_character(self) -> dict[str, Any]:
        return self._request("GET", "/character")

    def get_bosses(self) -> list[dict[str, Any]]:
        return self._request("GET", "/bosses")

    def post_inbody(self, data: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/inbody", json=data)

    def get_inbody(self, limit: int = 30, offset: int = 0) -> list[dict[str, Any]]:
        return self._request("GET", "/inbody", params={"limit": limit, "offset": offset})

    def put_activity_log(self, log_date: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._request("PUT", f"/activity-logs/{log_date}", json=data)

    def get_activity_logs(self, from_date: str, to_date: str) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "/activity-logs",
            params={"from_date": from_date, "to_date": to_date},
        )

    def get_quests(self) -> list[dict[str, Any]]:
        res = self._request("GET", "/quests")
        return list(res.get("quests", []))

    def complete_quest(self, code: str) -> dict[str, Any]:
        return self._request("POST", f"/quests/{code}/complete")

    def get_events(
        self,
        limit: int = 20,
        before: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if before is not None:
            params["before"] = before
        return self._request("GET", "/events", params=params)

    def get_summary_card(self) -> dict[str, Any]:
        return self._request("GET", "/summary-card")

    def get_notifications(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._request("GET", "/notifications", params={"limit": limit})
