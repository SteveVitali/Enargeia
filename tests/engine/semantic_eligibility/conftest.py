"""Fixtures of the semantic eligibility tests. Fixtures only; builders are
``tests.support.semantic_eligibility``."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.network_guard import forbid_network
from tests.support.postgres import PgCluster, StorageDb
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
