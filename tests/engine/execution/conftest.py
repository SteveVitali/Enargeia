"""Durable-execution database fixtures.

``execution_conn``: the shared integrated core-contract installation as its owner (NOSUPERUSER
NOBYPASSRLS), seeded with tenant t1 and an available scope s1, rolled back after the test.
``committed_execution_db``: a fresh module-owned installation whose seed rows are committed, for
tests that need several connections (races, crash and restart).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.engine.execution.support import seed
from tests.support.postgres import (
    Connection,
    CoreContractDb,
    PgCluster,
    build_core_contract_database,
)


@pytest.fixture
def execution_conn(pg_cluster: PgCluster, core_contract_db: CoreContractDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn:
        seed(conn)
        yield conn


@pytest.fixture(scope="module")
def committed_execution_db(pg_cluster: PgCluster) -> CoreContractDb:
    database = build_core_contract_database(pg_cluster)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        seed(conn)
        conn.commit()
    return database
