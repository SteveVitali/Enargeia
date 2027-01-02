"""Repair route fixtures. Fixtures only; builders are ``support.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.repairs.support import RepairRouteWorld
from tests.support.repair_routes import MountedRepairs, StoredRepairs


@pytest.fixture
def routes(workbench_mount, workbench_client, monkeypatch):
    """The signed-in owner and a principal of another tenant over one mounted repair owner whose
    tenant has one repair, ``repair-1``, that was only asked for."""
    world = RepairRouteWorld(
        workbench_mount, workbench_client, lambda tenant: MountedRepairs(monkeypatch, tenant)
    )
    world.mounted.begin()
    return world


@pytest.fixture(params=["in_memory", pytest.param("postgres", marks=pytest.mark.pg)])
def journey(request, workbench_mount, workbench_client, monkeypatch):
    """The same without any repair, over rows in memory and over PostgreSQL."""

    def build(tenant):
        if request.param == "in_memory":
            return MountedRepairs(monkeypatch, tenant)
        cluster = request.getfixturevalue("pg_cluster")
        database = request.getfixturevalue("storage_factory")("repair_routes")
        return StoredRepairs(lambda: cluster.connect(database.name, role=database.migrator), tenant)

    return RepairRouteWorld(workbench_mount, workbench_client, build)
