"""Fixtures: one committed core-contract database per module and a fresh world per test."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from tests.support.current_control import (
    Connection,
    ControlWorld,
    controller_role,
    seed_control_database,
)
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory


@pytest.fixture(scope="module")
def control_db_factory(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> Callable[[], RowSecurityDb]:
    """``factory() -> RowSecurityDb``: a row-security database (AM-02 writer-only tenantless
    path; the controller's G5 evidence is shared, tenantless evidence) seeded with tenant t1 and
    the controller's operations scope. Its writer table grants are fixture grants on a throwaway
    database; production grants stay with the operational owner (D-AMEND01-2)."""
    return lambda: seed_control_database(pg_cluster, row_security_factory("ops01"))


@pytest.fixture(scope="module")
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    return control_db_factory()


@pytest.fixture
def control_conn(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(control_db.name, controller_role(control_db)) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


@pytest.fixture
def other_conn(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(control_db.name, controller_role(control_db)) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


@pytest.fixture
def control_world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "s")


@pytest.fixture
def connect_writer(
    pg_cluster: PgCluster, control_db: RowSecurityDb
) -> Iterator[Callable[[], Connection]]:
    """``connect()``: a fresh connection as the test controller role (a member of the validated
    writer with BYPASSRLS, ADR-119 §7) for tenant t1 (all closed at the end; closing one loses
    the session it holds)."""
    opened: list[Connection] = []

    def connect() -> Connection:
        conn = pg_cluster.connect(control_db.name, role=controller_role(control_db))
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        opened.append(conn)
        return conn

    yield connect
    for conn in opened:
        if not conn.closed:
            conn.close()
