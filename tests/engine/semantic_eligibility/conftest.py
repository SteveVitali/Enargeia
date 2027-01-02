"""Fixtures of the semantic eligibility tests. Fixtures only; builders are
``tests.support.semantic_eligibility``."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.network_guard import forbid_network
from tests.support.postgres import PgCluster, StorageDb, StorageFactory
from tests.support.semantic_eligibility import FakeConnection, JourneyChain, journey_chain


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Real DNS and non-UNIX connects fail the test."""
    forbid_network(monkeypatch)


@pytest.fixture
def chain(offline: None) -> JourneyChain:
    """The pinned review journey, its activation current."""
    return journey_chain()


@pytest.fixture
def connection() -> FakeConnection:
    return FakeConnection()


@pytest.fixture
def eligibility_world(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    """The D201 two-scope starting state in one rolled-back transaction, as the storage owner."""
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn).seed()


@pytest.fixture
def committed_scopes(
    pg_cluster: PgCluster, storage_factory: StorageFactory
) -> Iterator[Callable[[], psycopg.Connection]]:
    """The two-scope state committed in a database of its own; a factory of connections."""
    database, opened = storage_factory("eligibility"), []

    def connect() -> psycopg.Connection:
        conn = pg_cluster.connect(database.name, role=database.migrator)
        opened.append(conn)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    seed = connect()
    CommitWorld(seed).seed()
    seed.commit()
    yield connect
    for conn in opened:
        conn.close()
