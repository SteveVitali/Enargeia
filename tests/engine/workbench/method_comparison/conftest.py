"""Fixtures of the baseline comparison and promotion proposal route tests."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.method_comparison.support import ComparisonRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def comparison_routes(workbench_mount: Any, workbench_client: Any) -> ComparisonRouteWorld:
    """The method comparison owner over one mounted evaluation run world."""
    return ComparisonRouteWorld(workbench_mount, workbench_client)
