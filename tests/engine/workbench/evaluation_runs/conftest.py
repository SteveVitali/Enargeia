"""Fixtures of the SEM-C07 / E201-EVAL / C201-UI18 evaluation route tests."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.evaluation_runs.support import EvaluationRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every evaluation route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def evaluation_routes(workbench_mount: Any, workbench_client: Any) -> EvaluationRouteWorld:
    """The owner and a principal of another tenant over one mounted evaluation runs owner."""
    return EvaluationRouteWorld(workbench_mount, workbench_client)
