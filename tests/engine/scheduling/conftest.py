"""Scheduler fixtures: a committed core-contract database per module and one job world (the job
owner and the one worker over a fresh control scope) per test. Fixtures only; the builders are
``tests/support/jobs.py``."""

from __future__ import annotations

import pytest

from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import build_world
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database


@pytest.fixture(scope="module")
def scheduling_db(pg_cluster: PgCluster) -> CoreContractDb:
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def scheduling_world(pg_cluster: PgCluster, scheduling_db: CoreContractDb):
    """One job world of tenant t1 with a two-second claim lease (crash tests wait it out)."""
    return build_world(pg_cluster, scheduling_db, lease_seconds=2)
