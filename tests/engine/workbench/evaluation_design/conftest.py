"""E201-EVAL design route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.evaluation_design.support import DesignRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every evaluation design route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def design_routes(workbench_mount: Any, workbench_client: Any) -> DesignRouteWorld:
    """The author, four more members of the author's tenant and a principal of another tenant
    over one mounted evaluation design owner."""
    return DesignRouteWorld(workbench_mount, workbench_client)
