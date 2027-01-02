"""Reconciliation route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.reconciliation.support import ReconciliationRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client):
    """The signed-in owner and a principal of another tenant over one mounted reconciliation
    owner."""
    return ReconciliationRouteWorld(workbench_mount, workbench_client)
