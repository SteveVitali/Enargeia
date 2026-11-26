"""Row-security fixtures: the behavioural world (``rls_world``) and its role connections
(``connect``).

The world is a row-security database committed once per module by the superuser, with test-only
table grants to every bound runtime role so that RLS, not ACLs, decides; its rows are seeded by
``tests.engine.database.row_security.support.seed_world``. Every behaviour is then exercised
through ``PgCluster.role_conn`` connections acting as a NOSUPERUSER role, which always roll back.
The isolation step forbids role memberships, so no connection ever ``SET ROLE``s from the owner
to the writer.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import ExitStack

import pytest

from tests.engine.database.row_security.support import RlsWorld, build_rls_world
from tests.support.postgres import Connection, PgCluster, RowSecurityFactory


@pytest.fixture(scope="module")
def rls_world(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RlsWorld:
    """A committed row-security database with test-only grants to every bound role and seed rows.

    Never passed to a verifier or apply test (it is deliberately not grant-free).
    """
    return build_rls_world(pg_cluster, row_security_factory("amend_rls"))


@pytest.fixture
def connect(pg_cluster: PgCluster, rls_world: RlsWorld) -> Iterator[Callable[..., Connection]]:
    """``connect(who, tenant=None)``: a role connection to the world with the test's transaction
    already open under ``app.tenant_id`` (empty without a tenant), so every inner
    ``conn.transaction()`` is a savepoint; every connection is rolled back and closed."""
    with ExitStack() as opened:

        def factory(who: str, tenant: str | None = None) -> Connection:
            conn = opened.enter_context(
                pg_cluster.role_conn(rls_world.db.name, rls_world.role(who))
            )
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant or "",))
            return conn

        yield factory
