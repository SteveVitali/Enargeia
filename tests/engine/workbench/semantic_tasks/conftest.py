"""SEM-C06/SEM-C13 task route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.semantic_tasks.support import TaskRunWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every task route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def task_runs(workbench_mount: Any, workbench_client: Any) -> TaskRunWorld:
    """The owner and a principal of another tenant over one mounted task owner."""
    return TaskRunWorld(workbench_mount, workbench_client)
