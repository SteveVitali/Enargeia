"""Repair route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.repairs.support import RepairRouteWorld


@pytest.fixture
def routes(workbench_mount, workbench_client, monkeypatch):
    """The signed-in owner and a principal of another tenant over one mounted repair owner whose
    tenant has one repair, ``repair-1``, that was only asked for."""
    return RepairRouteWorld(workbench_mount, workbench_client, monkeypatch)
