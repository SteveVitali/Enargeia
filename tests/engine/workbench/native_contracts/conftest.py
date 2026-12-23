"""C201-UI03 route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.native_contracts.support import ContractsRouteWorld


@pytest.fixture
def contracts_routes(workbench_mount, workbench_client):
    """The owner (and a principal of another tenant) over one mounted native-contract owner."""
    return ContractsRouteWorld(workbench_mount, workbench_client)
