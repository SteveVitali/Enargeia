"""Discovery kernel fixtures: a committed core-contract database per module and one job world of
the discovery tenant per test. Fixtures only; the builders are ``tests/support/jobs.py`` and
``tests/support/discovery.py``."""

from __future__ import annotations

import pytest

from tests.support.admission import TENANT
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import build_world
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database


@pytest.fixture(scope="module")
def discovery_db(pg_cluster: PgCluster) -> CoreContractDb:
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def discovery_jobs(pg_cluster: PgCluster, discovery_db: CoreContractDb):
    """One job world of the discovery fixtures' tenant over a fresh available control scope."""
    return build_world(pg_cluster, discovery_db, tenant_id=TENANT, wake=False)
