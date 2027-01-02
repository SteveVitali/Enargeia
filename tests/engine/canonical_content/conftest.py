"""Content-subtype database fixtures.

``content_world``: the D201 two-scope starting state seeded in the shared storage installation as
its owner (NOSUPERUSER NOBYPASSRLS), inside one transaction rolled back after the test.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.postgres import PgCluster, StorageDb


@pytest.fixture
def content_world(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn).seed()
