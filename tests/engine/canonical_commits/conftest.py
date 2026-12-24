"""Canonical-transaction database fixtures.

``commit_world``: the D201 two-scope starting state seeded in the shared storage installation as
its owner (NOSUPERUSER NOBYPASSRLS), inside one transaction rolled back after the test.
``committed_commits_db``: a fresh storage installation of its own, for a test that commits (races
between connections); ``committed_world``: the two-scope starting state committed in it, as a
connection factory (each connection acts for the fixture tenant).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.postgres import Connection, PgCluster, StorageDb, StorageFactory


@pytest.fixture
def commit_world(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn).seed()


@pytest.fixture
def committed_commits_db(storage_factory: StorageFactory) -> StorageDb:
    return storage_factory("commits")


@pytest.fixture
def committed_world(
    pg_cluster: PgCluster, committed_commits_db: StorageDb
) -> Iterator[Callable[[], Connection]]:
    """The two-scope starting state committed in a fresh database; a connection factory."""

    def connect() -> Connection:
        conn = pg_cluster.connect(committed_commits_db.name, role=committed_commits_db.migrator)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    seed = connect()
    CommitWorld(seed).seed()
    seed.commit()
    seed.close()
    yield connect
