"""SEM-C05 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_rules.support import RulesRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every SEM-C05 route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def rule_routes(workbench_mount: Any, workbench_client: Any) -> RulesRouteWorld:
    """The owner and a principal of another tenant over one mounted SEM-C05 owner."""
    return RulesRouteWorld(workbench_mount, workbench_client)
