"""Fixtures of the E201 economic scenario and cost readout route tests."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.economics.support import EconomicsRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every economics route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def economics_routes(workbench_mount: Any, workbench_client: Any) -> EconomicsRouteWorld:
    """The owner and a principal of another tenant over one mounted economics owner."""
    return EconomicsRouteWorld(workbench_mount, workbench_client)
