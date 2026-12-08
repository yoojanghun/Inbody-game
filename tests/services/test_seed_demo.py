from datetime import date

import pytest
from sqlmodel import Session

from app.domain.rules_config import RulesConfig
from app.scripts.seed_demo import SCENARIO_NAMES, run_scenario


@pytest.mark.parametrize("scenario", SCENARIO_NAMES)
def test_seed_scenarios_satisfy_expected_states(
    session: Session,
    rules: RulesConfig,
    scenario: str,
) -> None:
    uid = run_scenario(session, scenario, date(2026, 12, 8), rules, reset=True)
    assert uid > 0
