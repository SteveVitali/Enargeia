"""SEM-C06 configuration route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.task_configuration.support import TaskRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every configuration route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def task_routes(workbench_mount: Any, workbench_client: Any) -> TaskRouteWorld:
    """The owner and a principal of another tenant over one mounted configuration owner."""
    return TaskRouteWorld(workbench_mount, workbench_client)
