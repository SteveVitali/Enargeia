"""Use-policy fixtures (fixtures only; the builders are in ``tests/support/use_policy.py`` and
``tests/support/policy_store.py``).

Every test of the package runs once per registry backend (``policy_backend``): in process, and
with the durable record store over PostgreSQL acting as the validated writer, rolled back at the
end (ADR-132).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack

import pytest

from tests.support.policy_store import PolicyStoreDb, build_policy_store_database, store_factory
from tests.support.postgres import PgCluster, RowSecurityFactory
from tests.support.use_policy import World, durable_registries


@pytest.fixture(scope="session")
def policy_store_dbs(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> tuple[PolicyStoreDb, ...]:
    """Two row-security databases whose validated writers hold test-only grants: one per
    independent registry a test makes (a test makes at most two)."""
    return tuple(build_policy_store_database(pg_cluster, row_security_factory) for _ in "ab")


@pytest.fixture(autouse=True, params=["in_process", pytest.param("postgres", marks=pytest.mark.pg)])
def policy_backend(request: pytest.FixtureRequest) -> Iterator[str]:
    """The registry backend of this run of the test (``new_registry`` uses it)."""
    if request.param == "in_process":
        yield "in_process"
        return
    cluster: PgCluster = request.getfixturevalue("pg_cluster")
    databases: tuple[PolicyStoreDb, ...] = request.getfixturevalue("policy_store_dbs")
    with ExitStack() as stack:
        conns = [stack.enter_context(cluster.role_conn(d.name, d.writer)) for d in databases]
        for conn in conns:
            conn.execute("SELECT 1")  # open the transaction every store write nests in
        with durable_registries(store_factory(conns)):
            yield "postgres"


@pytest.fixture
def policy_world() -> World:
    """A fresh synthetic policy world: three resources, their field policies, no decision."""
    return World()
