"""The fixtures of the repair writer. Every case that asks for ``repairs`` runs twice: over rows in
memory, which judge the writer's rules alone (``tests/support/repair_rows.py`` says what they do
not), and over PostgreSQL, in the canonical transaction's starting state."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.postgres import PgCluster, StorageDb
from tests.support.repair_rows import RowsWorld, rows_world
from tests.support.repair_runs import RepairWorld


@pytest.fixture(params=["in_memory", pytest.param("postgres", marks=pytest.mark.pg)])
def repairs(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> Iterator[RepairWorld]:
    """Everything a test writes is rolled back with its one transaction."""
    if request.param == "in_memory":
        yield rows_world(monkeypatch)
        return
    cluster: PgCluster = request.getfixturevalue("pg_cluster")
    database: StorageDb = request.getfixturevalue("storage_db")
    with cluster.role_conn(database.name, database.migrator) as conn:
        yield RepairWorld(CommitWorld(conn).seed())


@pytest.fixture
def in_memory(monkeypatch: pytest.MonkeyPatch) -> RowsWorld:
    """Only for a case that PostgreSQL cannot be brought to, or that needs a made-up group."""
    return rows_world(monkeypatch)
