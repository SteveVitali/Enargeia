"""The harness's public connection and cleanup API: ``PgCluster.role_conn`` always rolls back,
and ``adopt_roles`` and ``admin_execute`` replace the harness's private attributes."""

from __future__ import annotations

import secrets
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql

from tests.support import postgres
from tests.support.postgres import PgCluster

pytestmark = pytest.mark.pg


@pytest.fixture
def scratch_db(pg_cluster: PgCluster) -> tuple[str, str]:
    """A fresh database with one table its NOSUPERUSER owner may write."""
    owner = pg_cluster.role("harness_owner")
    name = pg_cluster.database("harness_rollback", owner=owner)
    with pg_cluster.role_conn(name, owner) as conn:
        conn.execute("CREATE TABLE probe (id int)")
        conn.commit()
    return name, owner


def committed_rows(cluster: PgCluster, dbname: str) -> int:
    with psycopg.connect(cluster.dsn(dbname), autocommit=True) as conn:
        row = conn.execute("SELECT count(*) FROM probe").fetchone()
    assert row is not None
    return int(row[0])


def test_a_write_through_role_conn_is_rolled_back(
    pg_cluster: PgCluster, scratch_db: tuple[str, str]
) -> None:
    name, owner = scratch_db
    with pg_cluster.role_conn(name, owner) as conn:
        conn.execute("INSERT INTO probe VALUES (1)")
        assert conn.execute("SELECT count(*) FROM probe").fetchone() == (1,)
    assert committed_rows(pg_cluster, name) == 0


def test_a_write_the_block_commits_is_seen_control(
    pg_cluster: PgCluster, scratch_db: tuple[str, str]
) -> None:
    """Control for the rollback test: the read-back sees a committed write."""
    name, owner = scratch_db
    with pg_cluster.role_conn(name, owner) as conn:
        conn.execute("INSERT INTO probe VALUES (1)")
        conn.commit()
    assert committed_rows(pg_cluster, name) == 1


def test_role_conn_rolls_back_and_closes_when_the_block_raises(
    pg_cluster: PgCluster, scratch_db: tuple[str, str]
) -> None:
    name, owner = scratch_db
    with pytest.raises(RuntimeError, match="boom"), pg_cluster.role_conn(name, owner) as conn:
        conn.execute("INSERT INTO probe VALUES (1)")
        raise RuntimeError("boom")
    assert conn.closed
    assert committed_rows(pg_cluster, name) == 0


def test_role_conn_accepts_a_block_that_closes_the_connection(
    pg_cluster: PgCluster, scratch_db: tuple[str, str]
) -> None:
    name, owner = scratch_db
    with pg_cluster.role_conn(name, owner) as conn:
        conn.close()
    assert conn.closed


def test_role_conn_acts_as_the_role_or_the_superuser_login(
    pg_cluster: PgCluster, scratch_db: tuple[str, str]
) -> None:
    name, owner = scratch_db
    with pg_cluster.role_conn(name, owner) as conn:
        assert conn.execute("SELECT current_user, current_setting('is_superuser')").fetchone() == (
            owner,
            "off",
        )
    with pg_cluster.role_conn(name, None) as admin:
        assert admin.execute("SELECT current_setting('is_superuser')").fetchone() == ("on",)


def role_exists(cluster: PgCluster, role: str) -> bool:
    with psycopg.connect(cluster.admin_dsn, autocommit=True) as conn:
        row = conn.execute("SELECT count(*) FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
    return row == (1,)


@pytest.fixture
def own_cluster(pg_dsn: str) -> Iterator[PgCluster]:
    """A second handle on the session server, so its ``drop_all`` can be observed."""
    yield from postgres.open_cluster(pg_dsn)


def test_admin_execute_runs_at_once_as_the_superuser(
    pg_cluster: PgCluster, own_cluster: PgCluster
) -> None:
    role = f"harness_admin_probe_{secrets.token_hex(4)}"  # unique: a killed run may leave one
    own_cluster.admin_execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
    own_cluster.adopt_roles([role])
    assert role_exists(pg_cluster, role)  # committed: visible to another session


@pytest.mark.parametrize("adopted", [True, False], ids=["adopted", "not-adopted-control"])
def test_adopted_roles_are_dropped_with_the_cluster(
    pg_cluster: PgCluster, own_cluster: PgCluster, adopted: bool
) -> None:
    role = f"harness_adopted_{'yes' if adopted else 'no'}_{secrets.token_hex(4)}"
    own_cluster.admin_execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(sql.Identifier(role)))
    if adopted:
        own_cluster.adopt_roles([role])
    own_cluster.drop_all()
    try:
        assert role_exists(pg_cluster, role) is not adopted
    finally:
        pg_cluster.admin_execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))
