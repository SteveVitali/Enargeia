"""Fixtures of the evaluation charter, run and readout tests."""

from __future__ import annotations

import pytest

from tests.support.database.contract_rows import CoreContractRows
from tests.support.evaluation_design import TENANT
from tests.support.evaluation_runs import RunWorld, run_world
from tests.support.jobs import JobsWorld, build_world
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database


@pytest.fixture
def world() -> RunWorld:
    """Study A's frozen frame and protocol, the real evaluation design registry, and the fixture
    artifact, observation and job seams."""
    return run_world("A")


@pytest.fixture(scope="module")
def evaluation_jobs_db(pg_cluster: PgCluster) -> CoreContractDb:
    """A committed core-contract database for the kernel bridge tests of this module."""
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def evaluation_jobs(pg_cluster: PgCluster, evaluation_jobs_db: CoreContractDb) -> JobsWorld:
    """One job world of the fixtures' tenant over a fresh available control scope."""
    return build_world(pg_cluster, evaluation_jobs_db, tenant_id=TENANT, wake=False)
