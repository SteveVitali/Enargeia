"""SEM-C05 program route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_programs.support import ProgramRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every program route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def program_routes(workbench_mount: Any, workbench_client: Any) -> ProgramRouteWorld:
    """The owner, a principal of another tenant and one mounted semantic programs owner."""
    return ProgramRouteWorld(workbench_mount, workbench_client)
