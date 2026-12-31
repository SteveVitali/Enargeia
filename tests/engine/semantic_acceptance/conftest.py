"""Fixtures of the semantic acceptance tests. Builders are ``tests.support.semantic_acceptance``.

One installation is seeded per module and copied, so a test that commits costs one copy."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.postgres import PgCluster, StorageDb, StorageFactory
from tests.support.semantic_acceptance import register, standing_world
from tests.support.semantic_eligibility import AssertionWorld


@pytest.fixture
def assertions() -> AssertionWorld:
    return standing_world()


@pytest.fixture(scope="module")
def seeded_acceptance(pg_cluster: PgCluster, storage_factory: StorageFactory) -> StorageDb:
    """The committed starting state. Nobody stays connected: it is copied."""
    database = storage_factory("acceptance")
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        world = CommitWorld(conn).seed()
        register(world, standing_world())
        conn.commit()
    return database


@pytest.fixture
def acceptance_scopes(
    pg_cluster: PgCluster, seeded_acceptance: StorageDb
) -> Iterator[Callable[[], psycopg.Connection]]:
    """A factory of connections to a copy of the starting state of the test's own."""
    owner = seeded_acceptance.migrator
    name = pg_cluster.database("acceptance", owner=owner, copy_of=seeded_acceptance.name)
    opened = []

    def connect() -> psycopg.Connection:
        conn = pg_cluster.connect(name, role=owner)
        opened.append(conn)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    yield connect
    for conn in opened:
        conn.close()


@pytest.fixture
def acceptance_world(pg_cluster: PgCluster, seeded_copy: str, seeded_acceptance: StorageDb
                     ) -> Iterator[CommitWorld]:  # fmt: skip
    """The starting state in one rolled-back transaction."""
    with pg_cluster.role_conn(seeded_copy, seeded_acceptance.migrator) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        yield CommitWorld(conn)


@pytest.fixture(scope="module")
def seeded_copy(pg_cluster: PgCluster, seeded_acceptance: StorageDb) -> str:
    """The copy the rolled-back tests of a module share."""
    owner = seeded_acceptance.migrator
    return pg_cluster.database("acceptance", owner=owner, copy_of=seeded_acceptance.name)
