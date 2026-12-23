"""C201-UI12 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.extraction.support import ExtractionRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every extraction route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def extraction_routes(workbench_mount, workbench_client):
    """The owner (and a principal of another tenant) over one mounted extraction owner."""
    return ExtractionRouteWorld(workbench_mount, workbench_client)
