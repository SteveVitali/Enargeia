"""Storage fixtures: connections to the shared committed ``storage_db`` and fresh targets.

``storage_owner_conn`` acts as the NOSUPERUSER NOBYPASSRLS migration role, so FORCE ROW LEVEL
SECURITY binds it. ``storage_superuser_conn`` is the superuser: it seeds rows that RLS or a
constraint would otherwise hide, and where RLS is the subject a test then narrows that same
uncommitted transaction to the owner with ``SET LOCAL ROLE`` (the seeded rows exist only inside
it; the role change ends with the transaction). Every connection comes from
``PgCluster.role_conn`` and is rolled back; nothing is committed to ``storage_db`` (the root
conftest's guard fails a test that does).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.postgres import Connection, PgCluster, StorageDb, StorageFactory


@pytest.fixture
def storage_owner_conn(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield conn


@pytest.fixture
def storage_superuser_conn(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(storage_db.name, None) as conn:
        yield conn


@pytest.fixture
def storage_target_db(storage_factory: StorageFactory) -> StorageDb:
    """A fresh database with J1 installed and PostGIS created, storage schema NOT installed."""
    return storage_factory("fund021_target", storage=False)


@pytest.fixture
def storage_target_conn(
    pg_cluster: PgCluster, storage_target_db: StorageDb
) -> Iterator[Connection]:
    """Idle connection to ``storage_target_db`` as its J1 owner (the installer opens its own
    transaction)."""
    with pg_cluster.role_conn(storage_target_db.name, storage_target_db.migrator) as conn:
        yield conn
