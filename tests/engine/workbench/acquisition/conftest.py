"""C201-UI08/UI09/UI11 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.acquisition.support import AcquisitionRouteWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every acquisition route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def acquisition_routes(workbench_mount, workbench_client):
    """The owner (and a principal of another tenant) over one mounted acquisition owner."""
    return AcquisitionRouteWorld(workbench_mount, workbench_client)
