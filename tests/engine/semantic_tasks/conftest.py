"""Fixtures of the bounded semantic task execution tests."""

from __future__ import annotations

import pytest

from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import JobsWorld, build_world
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database
from tests.support.semantic_tasks import SemanticTaskWorld, semantic_task_world
from tests.support.task_configuration import TENANT


@pytest.fixture
def world() -> SemanticTaskWorld:
    """A fresh world: the real task configuration registry, the real semantic intake with one
    accepted packet, a deterministic procedure, a scripted model gateway, fixture tools and a
    kernel-bridge stand-in."""
    return semantic_task_world()


@pytest.fixture(scope="module")
def semantic_jobs_db(pg_cluster: PgCluster) -> CoreContractDb:
    """A committed core-contract database for the kernel bridge tests of this module."""
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def semantic_jobs(pg_cluster: PgCluster, semantic_jobs_db: CoreContractDb) -> JobsWorld:
    """One job world of the fixtures' tenant over a fresh available control scope."""
    return build_world(pg_cluster, semantic_jobs_db, tenant_id=TENANT, wake=False)
