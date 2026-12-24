"""Native-handle registration fixtures. Fixtures only; builders are ``tests/support``.

``native_db``: a row-security installation of this module whose owner is made a member of the
database's validated-writer role (a test-only grant in a throwaway database: the writer-only
tenantless path of AM-02 is the one home of the tenantless handle rows; F-018 and D-DATA02B-4
keep every runtime grant open). ``native_world``: the D201 native-trace starting state seeded in
it as its owner inside one transaction rolled back after the test. ``fresh_native_db``: a
database of its own for a test that commits.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from tests.support.native_handles import NativeWorld, writer_database
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory


@pytest.fixture(scope="module")
def native_db(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    return writer_database(pg_cluster, row_security_factory)


@pytest.fixture
def native_world(pg_cluster: PgCluster, native_db: RowSecurityDb) -> Iterator[NativeWorld]:
    with pg_cluster.role_conn(native_db.name, native_db.migrator) as conn:
        yield NativeWorld(conn).seed()


@pytest.fixture
def fresh_native_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> Callable[[], RowSecurityDb]:
    return lambda: writer_database(pg_cluster, row_security_factory)
