from __future__ import annotations

import pytest

from tests.support.relation_planning import PlanWorld, plan_world


@pytest.fixture
def planning() -> PlanWorld:
    return plan_world()
