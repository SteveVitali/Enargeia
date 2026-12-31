"""Fixtures of the semantic acceptance tests. Builders are ``tests.support.semantic_acceptance``.

One installation is seeded and copied. A test that accepts a change costs one copy. The tests whose
change is refused share one, and so do the readings of one accepted change.

It is a row-security installation whose owner is a member of its validated-writer role (a test-only
grant in a throwaway database). The source record handles belong to no tenant, and only that role's
policy admits a row without one: the plain storage installation refuses it to its owner, whatever
the tenant of the connection."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.native_handles import writer_database
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory
from tests.support.semantic_acceptance import (
    AcceptedCopy,
    accept,
    connections,
    register,
    standing_world,
)
from tests.support.semantic_eligibility import AssertionWorld


@pytest.fixture
def assertions() -> AssertionWorld:
    return standing_world()


@pytest.fixture(scope="session")
def seeded_acceptance(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> RowSecurityDb:
    """The committed starting state. Nobody stays connected: it is copied, never used itself."""
    database = writer_database(pg_cluster, row_security_factory, "acceptance")
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        world = CommitWorld(conn).seed()
        register(world, standing_world())
        conn.commit()
    return database


@pytest.fixture
def acceptance_scopes(
    pg_cluster: PgCluster, seeded_acceptance: RowSecurityDb
) -> Iterator[Callable[[], psycopg.Connection]]:
    """A factory of connections to a copy of the starting state of the test's own."""
    owner = seeded_acceptance.migrator
    name = pg_cluster.database("acceptance", owner=owner, copy_of=seeded_acceptance.name)
    yield from connections(pg_cluster, name, owner)


@pytest.fixture(scope="module")
def seeded_copy(pg_cluster: PgCluster, seeded_acceptance: RowSecurityDb) -> str:
    """The copy shared by a module's tests that accept nothing."""
    owner = seeded_acceptance.migrator
    return pg_cluster.database("acceptance", owner=owner, copy_of=seeded_acceptance.name)


@pytest.fixture
def refusing_scopes(
    pg_cluster: PgCluster, seeded_acceptance: RowSecurityDb, seeded_copy: str
) -> Iterator[Callable[[], psycopg.Connection]]:
    """The same factory over the shared copy, only for a test whose change is refused. What it
    stages stays there, so it stages under a name of its own."""
    yield from connections(pg_cluster, seeded_copy, seeded_acceptance.migrator)


@pytest.fixture
def acceptance_world(pg_cluster: PgCluster, seeded_copy: str, seeded_acceptance: RowSecurityDb
                     ) -> Iterator[CommitWorld]:  # fmt: skip
    """The starting state in one rolled-back transaction."""
    with pg_cluster.role_conn(seeded_copy, seeded_acceptance.migrator) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield CommitWorld(conn)


@pytest.fixture(scope="module")
def accepted_copy(pg_cluster: PgCluster, seeded_acceptance: RowSecurityDb) -> AcceptedCopy:
    """A copy in which the journey's change was accepted, and what the act answered."""
    owner = seeded_acceptance.migrator
    name = pg_cluster.database("acceptance", owner=owner, copy_of=seeded_acceptance.name)
    return AcceptedCopy(name, accept(pg_cluster, name, owner))


@pytest.fixture
def accepted_world(
    pg_cluster: PgCluster, seeded_acceptance: RowSecurityDb, accepted_copy: AcceptedCopy
) -> Iterator[CommitWorld]:
    """That copy in one rolled-back transaction."""
    with pg_cluster.role_conn(accepted_copy.database, seeded_acceptance.migrator) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield CommitWorld(conn)
