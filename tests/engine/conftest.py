"""One accepted state on PostgreSQL that the reconciliation and causal lineage tests share, so its
installation is made once: the journey's change accepted (A:2, B:2) in a row-security installation,
with later observations of the permit recorded. Builders are ``tests.support.semantic_acceptance``
and ``tests.support.support_attachments``."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.native_handles import writer_database
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory
from tests.support.semantic_acceptance import (
    LICENCE,
    accept,
    connections,
    register,
    standing_world,
)
from tests.support.semantic_eligibility import AssertionWorld
from tests.support.support_attachments import (
    FIRST,
    observation,
    record_observation,
    with_status,
)


@pytest.fixture
def assertions() -> AssertionWorld:
    return standing_world()


@pytest.fixture(scope="session")
def observed_again(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> RowSecurityDb:
    """The accepted state. Nobody stays connected: it is copied, never used itself."""
    database = writer_database(pg_cluster, row_security_factory, "reconciliation")
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        register(CommitWorld(conn).seed(), standing_world())
        conn.commit()
    accept(pg_cluster, database.name, database.migrator)
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        world = CommitWorld(conn)
        world.x("SELECT set_config('app.tenant_id', 't1', true)")
        for body in (observation(FIRST), observation("again"), observation("once-more"),
                     with_status("changed", "F")):  # fmt: skip
            record_observation(world, body)
        # the same key in a new resource epoch is another occurrence, so another record
        record_observation(world, observation("other-epoch", resource_epoch="epoch-b"), LICENCE)
        record_observation(world, observation("unbound"), None)
        conn.commit()
    return database


@pytest.fixture
def support_scopes(
    pg_cluster: PgCluster, observed_again: RowSecurityDb
) -> Iterator[Callable[[], psycopg.Connection]]:
    """A factory of connections to a copy of that state of the test's own."""
    owner = observed_again.migrator
    name = pg_cluster.database("reconciliation", owner=owner, copy_of=observed_again.name)
    yield from connections(pg_cluster, name, owner)
