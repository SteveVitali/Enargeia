"""Bulk, access and saved-filter route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.operator_surfaces.support import SurfaceWorld
from tests.support.network_guard import forbid_network


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every operator-surface route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def surfaces(workbench_mount: Any, workbench_client: Any) -> SurfaceWorld:
    """The three owners and the fixture member owner, connected on one mounted runtime."""
    return SurfaceWorld(workbench_mount, workbench_client)


@pytest.fixture
def unconnected(workbench_mount: Any, workbench_client: Any) -> SurfaceWorld:
    """The same principals with nothing connected (the shipped runtime's owners)."""
    return SurfaceWorld(workbench_mount, workbench_client, connect=False)
