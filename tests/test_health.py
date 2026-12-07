from fastapi.testclient import TestClient

from app.core.config import load_rules
from app.main import app


def test_load_rules() -> None:
    """rules.yaml loads expected top-level sections."""
    rules = load_rules()
    for key in (
        "inbody",
        "trend",
        "tiers",
        "bosses",
        "character",
        "daily_log",
        "recovery_quests",
        "seal",
    ):
        assert key in rules


def test_health_check() -> None:
    """GET /health returns status ok."""
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
