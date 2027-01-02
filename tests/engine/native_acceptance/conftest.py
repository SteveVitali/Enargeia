"""Native acceptance fixtures: the network-free harness, the in-process intake worlds and the
seeded storage installation the acceptance transaction writes in. Fixtures only; the builders are
``tests/support/native_acceptance.py``."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest

from tests.support.canonical_commits import CommitWorld
from tests.support.native_acceptance import IntakeWorld, intake_world
from tests.support.native_contracts import TENANT
from tests.support.network_guard import forbid_network
from tests.support.postgres import PgCluster, StorageDb


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every native acceptance test runs with real DNS and non-UNIX connects failing it."""
    forbid_network(monkeypatch)


@pytest.fixture
def observation_world() -> IntakeWorld:
    """A stream qualified for ``bulk`` only (a mutable sweep: positive observations only)."""
    return intake_world(datetime.now(UTC))


@pytest.fixture
def comparable_world() -> IntakeWorld:
    """A stream qualified for ``snapshot`` (a provably consistent frame: comparable)."""
    return intake_world(datetime.now(UTC), capabilities=("snapshot",))


@pytest.fixture
def native_rows(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    """Scope ``A`` with its claimed root job ``job-A``, seeded in the shared storage installation
    as its owner inside one transaction rolled back after the test."""
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn, tenant=TENANT).seed(scopes=("A",))
