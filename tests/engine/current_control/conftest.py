"""Fixtures: one committed core-contract database per module and a fresh world per test."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from psycopg import sql

from tests.support.current_control import OPS_SCOPE, Connection, ControlWorld
from tests.support.database.contract_rows import CoreContractRows
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory

@pytest.fixture(scope="module")
def control_db(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    """A row-security database (AM-02 writer-only tenantless path): the controller's G5
    evidence is shared, tenantless evidence. The writer's table grants here are fixture grants
    on a throwaway database; production grants stay with the operational owner (D-AMEND01-2)."""
    database = row_security_factory("ops01")
    writer = sql.Identifier(database.binding.role("validated_writer"))
    with pg_cluster.role_conn(database.name, None) as admin:
        admin.execute(sql.SQL("GRANT USAGE ON SCHEMA g2_contract, j1_contract TO {}").format(writer))
        admin.execute(
            sql.SQL(
                "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA g2_contract, j1_contract TO {}"
            ).format(writer)
        )
        admin.commit()
    with pg_cluster.role_conn(database.name, database.migrator) as conn:
        rows = CoreContractRows(conn, integrated=True)
        rows.scope(OPS_SCOPE)
        conn.execute(
            b"UPDATE g2_contract.control_scope SET control_available=true,"
            b" barrier_installed=false WHERE scope_id=%s",
            (OPS_SCOPE,),
        )
        conn.commit()
    return database


@pytest.fixture
def control_conn(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(control_db.name, control_db.binding.role("validated_writer")) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


@pytest.fixture
def other_conn(pg_cluster: PgCluster, control_db: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(control_db.name, control_db.binding.role("validated_writer")) as conn:
        conn.execute(b"SELECT set_config('app.tenant_id', 't1', false)")
        conn.commit()
        yield conn


@pytest.fixture
def control_world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "s")
