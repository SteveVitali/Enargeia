"""C201-UI13 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

from typing import Any

import pytest

from tests.engine.workbench.native_acceptance.support import AcceptanceRouteWorld
from tests.support.network_guard import forbid_network
from tests.support.postgres import PgCluster, StorageFactory


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every native acceptance route test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def acceptance_routes(
    workbench_mount: Any,
    workbench_client: Any,
    pg_cluster: PgCluster,
    storage_factory: StorageFactory,
) -> AcceptanceRouteWorld:
    """The owner (and a principal of another tenant) over one mounted native acceptance owner
    whose kernel bridge and batch store use a fresh committed storage installation."""
    return AcceptanceRouteWorld(workbench_mount, workbench_client, pg_cluster, storage_factory)
