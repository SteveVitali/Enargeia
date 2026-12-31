"""The fixtures of the repair writer: a repair over the canonical transaction's starting state."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.postgres import PgCluster, StorageDb
from tests.support.repair_runs import RepairWorld


@pytest.fixture
def repairs(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[RepairWorld]:
    """Everything a test writes is rolled back with its one transaction."""
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield RepairWorld(CommitWorld(conn).seed())
