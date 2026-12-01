"""Recovery and barrier fixtures: the signed-in owner, the operations owner over the real
controller and a committed control database. This file declares fixtures only; the builders are
``support.py`` and ``tests/support/operations.py``."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from tests.engine.workbench.operations.support import OperationsWorld, signed_in_session
from tests.support.current_control import Connection, controller_role, seed_control_database
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory


@pytest.fixture
def operations_session(workbench_mount, workbench_client):
    """``(session, context)``: the signed-in owner with a permitting identity witness."""
    return signed_in_session(workbench_mount, workbench_client)


@pytest.fixture
def operations_db(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    """A committed row-security control database per test (one deployment's whole scope
    inventory per database; fixture writer grants, D-AMEND01-2)."""
    return seed_control_database(pg_cluster, row_security_factory("ops01"))


@pytest.fixture
def operations_connect(
    pg_cluster: PgCluster, operations_db: RowSecurityDb
) -> Iterator[Callable[[], Connection]]:
    """``connect()``: a fresh connection as the test controller role (the validated writer's
    grants plus BYPASSRLS, ADR-119 §7) for tenant t1; all closed at the end."""
    opened: list[Connection] = []

    def connect() -> Connection:
        conn = pg_cluster.connect(operations_db.name, role=controller_role(operations_db))
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        opened.append(conn)
        return conn

    yield connect
    for conn in opened:
        if not conn.closed:
            conn.close()


@pytest.fixture
def operations_world(workbench_mount, operations_session, operations_connect):
    """The operations owner over the real controller, installed on the mounted runtime."""
    return OperationsWorld(workbench_mount, operations_session, operations_connect)
