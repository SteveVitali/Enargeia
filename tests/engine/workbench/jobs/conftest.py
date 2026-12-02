"""Job and budget route fixtures: the signed-in owner, a committed core-contract database and
the job owner mounted over it. This file declares fixtures only; the builders are
``support.py`` and ``tests/support/jobs.py``."""

from __future__ import annotations

import pytest

from tests.engine.workbench.jobs.support import JobsHttp
from tests.engine.workbench.operations.support import signed_in_session
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import build_world
from tests.support.postgres import CoreContractDb, PgCluster, build_core_contract_database


@pytest.fixture(scope="module")
def jobs_db(pg_cluster: PgCluster) -> CoreContractDb:
    """One committed core-contract installation per module, seeded with tenant t1 and the F1
    and F6 records the job documents cite; each test adds its own control scope."""
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        CoreContractRows(conn, integrated=True)
        conn.commit()
    return database


@pytest.fixture
def jobs_session(workbench_mount, workbench_client):
    """``(session, context)``: the signed-in owner with a permitting identity witness."""
    return signed_in_session(workbench_mount, workbench_client)


@pytest.fixture
def jobs_world(pg_cluster: PgCluster, jobs_db: CoreContractDb, jobs_session):
    """The job owner and worker over a fresh available control scope of the signed-in owner's
    tenant."""
    return build_world(pg_cluster, jobs_db, tenant_id=jobs_session[1].tenant_id)


@pytest.fixture
def jobs_http(workbench_mount, jobs_session, jobs_world):
    """The job owner mounted on the signed-in runtime with the fixture provider."""
    return JobsHttp(workbench_mount, jobs_session, jobs_world)
