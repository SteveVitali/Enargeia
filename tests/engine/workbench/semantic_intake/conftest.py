"""C201-UI14 and SEM-C01 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_intake.support import SemanticRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every semantic intake route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def semantic_routes(workbench_mount: Any, workbench_client: Any) -> SemanticRouteWorld:
    """The owner (and a principal of another tenant) over one mounted semantic intake owner."""
    return SemanticRouteWorld(workbench_mount, workbench_client)
