"""Canonical-transaction database fixtures.

``commit_world``: the D201 two-scope starting state seeded in the shared storage installation as
its owner (NOSUPERUSER NOBYPASSRLS), inside one transaction rolled back after the test.
``committed_commits_db``: a fresh storage installation of its own, for a test that commits (races
between connections).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.postgres import PgCluster, StorageDb, StorageFactory


@pytest.fixture
def commit_world(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn).seed()


@pytest.fixture
def committed_commits_db(storage_factory: StorageFactory) -> StorageDb:
    return storage_factory("commits")
