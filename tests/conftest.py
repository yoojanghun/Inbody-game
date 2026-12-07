from datetime import UTC, datetime

import pytest

from app.config import get_rules
from app.domain.rules_config import RulesConfig


@pytest.fixture
def fixed_now() -> datetime:
    """Fixed UTC datetime for deterministic tests."""
    return datetime(2026, 12, 7, 12, 0, 0, tzinfo=UTC)


@pytest.fixture
def rules() -> RulesConfig:
    """Validated RulesConfig loaded from rules.yaml."""
    return get_rules()
