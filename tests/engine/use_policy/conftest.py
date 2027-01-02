"""Use-policy fixtures (fixtures only; the builders are in ``tests/support/use_policy.py`` and
``tests/support/policy_store.py``).

Every test of the package runs once per registry backend (``policy_backend``): in process, and
with the durable record store over PostgreSQL acting as the validated writer, rolled back at the
end; at teardown each store must hold exactly the registry's resource, field-policy and decision
versions, bodies, supersessions and current heads (ADR-132), and a registry rebuilt from its
journal must equal the registry in every part of its state (ADR-219).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import ExitStack

import pytest

from engine.use_policy import DatabaseRecordStore
from tests.support.policy_store import (
    PolicyStoreDb,
    build_policy_store_database,
    mirror_problems,
    rebuild_problems,
    store_factory,
)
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
            conn.execute("SET CONSTRAINTS ALL IMMEDIATE")  # check deferred keys at each write
        with durable_registries(store_factory(conns)) as made:
            yield "postgres"
            for registry, store in made:
                assert isinstance(store, DatabaseRecordStore)
                assert mirror_problems(registry, store) == []
                if request.node.get_closest_marker("planted_registry_state") is None:
                    assert rebuild_problems(registry, store) == []


@pytest.fixture
def policy_world() -> World:
    """A fresh synthetic policy world: three resources, their field policies, no decision."""
    return World()
