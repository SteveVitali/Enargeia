"""Database privilege isolation on a real PostgreSQL 18 storage installation (AC4, F-001/F-007).

Disposable-container fixture evidence (G3-SEC-13/15/16): actual role attributes, grants,
CONNECT/TEMP, SET ROLE and spoofed-GUC behaviour, and pooled-connection tenant context. It is
not deployed role/pool/egress qualification (OPS04, HUMAN-H101; D-FUND03-1).
"""

from __future__ import annotations

import dataclasses
import secrets
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

from engine.database.isolation import (
    DATABASE_FUNCTIONS,
    RUNTIME_FUNCTIONS,
    IsolationRefusedError,
    IsolationVerificationError,
    RoleBinding,
    TenantContextError,
    apply_isolation,
    require_isolated_installation,
    tenant_transaction,
    verify_isolation,
)
from engine.database.migration import MIGRATION_LOCK_KEY
from engine.database.storage import verify_installation as verify_storage
from engine.security import DigestKey, IdentityAuthority, ReleaseRequest

# Security-test helpers stay in the security tests' conftest until they move to a support module
# (D-CODEORG02-1).
from tests.engine.security.identity.support import make_owner
from tests.engine.security.support import ORIGIN, T0, AlwaysAvailable, later
from tests.support.postgres import create_runtime_roles, runtime_binding

pytestmark = pytest.mark.pg


@dataclass
class Isolated:
    db: Any
    binding: RoleBinding
    passwords: dict[str, str]


@pytest.fixture(scope="module")
def isolated(pg_cluster: Any, storage_factory: Any) -> Isolated:
    db = storage_factory("iso")
    binding = runtime_binding("iso")
    create_runtime_roles(pg_cluster, db.name, binding)
    with pg_cluster.connect(db.name, role=db.migrator) as conn:
        apply_isolation(conn, binding)
    passwords: dict[str, str] = {}
    with psycopg.connect(pg_cluster.dsn(db.name), autocommit=True) as admin:
        for function in RUNTIME_FUNCTIONS:  # LOGIN is the deployment's choice; tests add it
            pw = secrets.token_urlsafe(18)
            passwords[function] = pw
            admin.execute(
                sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(binding.role(function)), sql.Literal(pw)
                )
            )
    return Isolated(db, binding, passwords)


def _login(pg_cluster: Any, iso: Isolated, function: str) -> psycopg.Connection[Any]:
    dsn = make_conninfo(
        pg_cluster.dsn(iso.db.name), user=iso.binding.role(function),
        password=iso.passwords[function],
    )  # fmt: skip
    return psycopg.connect(dsn, autocommit=False)


@pytest.fixture
def isolated_owner_conn(pg_cluster: Any, isolated: Isolated) -> Iterator[psycopg.Connection[Any]]:
    """Idle connection to the module's isolated database as its owner; rolled back."""
    with pg_cluster.role_conn(isolated.db.name, isolated.db.migrator) as conn:
        yield conn


def test_isolated_installation_verifies_and_older_verifiers_see_the_delta(
    isolated_owner_conn: Any, isolated: Isolated
) -> None:
    report = require_isolated_installation(isolated_owner_conn, isolated.binding)
    assert report.complete and report.definition_sha256
    # The storage verifier now reports the revoked PUBLIC type defaults (by design).
    assert not verify_storage(isolated_owner_conn).complete


def test_public_type_usage_is_revoked_f001(isolated_owner_conn: Any) -> None:
    rows = isolated_owner_conn.execute(
        "SELECT t.oid::regtype::text FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace"
        " WHERE n.nspname IN ('g2_contract','j1_contract','platform_contract','engine_p2')"
        " AND has_type_privilege('public', t.oid, 'USAGE')"
    ).fetchall()
    assert rows == []
    count = isolated_owner_conn.execute(
        "SELECT count(*) FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace"
        " WHERE n.nspname IN ('g2_contract','platform_contract') AND t.typtype IN ('d','e')"
    ).fetchone()
    assert count[0] > 0  # the check covered real domains/enums


def test_role_attributes_memberships_and_connect_boundary(
    isolated_owner_conn: Any, isolated: Isolated
) -> None:
    for function in RUNTIME_FUNCTIONS:
        row = isolated_owner_conn.execute(
            "SELECT rolsuper, rolbypassrls, rolinherit, rolcreaterole, rolcreatedb,"
            " has_database_privilege(rolname, current_database(), 'CONNECT'),"
            " has_database_privilege(rolname, current_database(), 'TEMP')"
            " FROM pg_roles WHERE rolname = %s",
            (isolated.binding.role(function),),
        ).fetchone()
        assert row[:5] == (False, False, False, False, False)
        assert row[5] == (function in DATABASE_FUNCTIONS) and row[6] is False


@pytest.mark.threat("G3-SEC-08")
@pytest.mark.parametrize("function", ["collector", "parser", "agent_sandbox"])
def test_no_database_functions_cannot_connect(
    pg_cluster: Any, isolated: Isolated, function: str
) -> None:
    with pytest.raises(psycopg.OperationalError, match="permission denied for database"):
        _login(pg_cluster, isolated, function).close()


@pytest.mark.threat("G3-SEC-13", "G3-SEC-16")
def test_connected_gateway_cannot_escalate_or_touch_storage(
    pg_cluster: Any, isolated: Isolated
) -> None:
    """G3-SEC-16: HTTP cannot supply SQL, and a direct gateway session is still contained."""
    with _login(pg_cluster, isolated, "serving_gateway") as gw:
        denied = [
            "SELECT * FROM j1_contract.document",
            "SELECT * FROM g2_contract.validated_record",
            "SELECT * FROM engine_p2.source_record_handle",
            "INSERT INTO g2_contract.tenant VALUES ('t','0','0','active')",
            "SELECT NULL::g2_contract.nonempty",
            "CREATE TEMP TABLE t(x int)",
            "CREATE FUNCTION public.f() RETURNS int LANGUAGE sql AS 'SELECT 1'",
            "CREATE SCHEMA s",
            f"SET ROLE {isolated.db.migrator}",
            f"SET ROLE {isolated.binding.role('validated_writer')}",
            "SET SESSION AUTHORIZATION postgres",
        ]
        for stmt in denied:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                gw.execute(stmt.encode())
            gw.rollback()
        # Spoofed GUC: a direct SET succeeds (declared trusted-service residual), but this
        # session still has no granted projection, so nothing is exposed today.
        gw.execute("SELECT set_config('app.tenant_id', 'tenant-other', true)")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            gw.execute("SELECT count(*) FROM g2_contract.usage_period")
        gw.rollback()
        path = gw.execute("SHOW search_path").fetchone()
        assert path[0] == "pg_catalog, pg_temp"


def test_apply_waits_for_the_migration_lock(pg_cluster: Any, storage_factory: Any) -> None:
    """Isolation runs through the one migration runner: while another session holds the
    migration lock it waits (here: until its lock_timeout) and revokes nothing (ADR-080)."""
    db = storage_factory("isolock")
    binding = runtime_binding("lck")
    create_runtime_roles(pg_cluster, db.name, binding)
    with (
        pg_cluster.connect(db.name) as holder,
        pg_cluster.connect(db.name, role=db.migrator) as conn,
    ):
        holder.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        conn.execute("SET lock_timeout = '300ms'")
        conn.commit()
        with pytest.raises(psycopg.errors.LockNotAvailable):
            apply_isolation(conn, binding)
        holder.rollback()
        assert verify_storage(conn).complete  # the PUBLIC defaults are still in place
        conn.rollback()


@pytest.mark.threat("G3-SEC-13")
def test_apply_refuses_unsafe_roles_and_non_exact_targets(
    pg_cluster: Any, storage_factory: Any
) -> None:
    db = storage_factory("isoref")
    binding = runtime_binding("ref")
    with (
        pg_cluster.connect(db.name, role=db.migrator) as conn,
        pytest.raises(IsolationRefusedError, match="does not exist"),
    ):
        apply_isolation(conn, binding)
    for role in (None, db.probe):  # the superuser and a non-owner are both refused
        with (
            pg_cluster.connect(db.name, role=role) as conn,
            pytest.raises(IsolationRefusedError, match="non-superuser schema owner"),
        ):
            apply_isolation(conn, binding)
    create_runtime_roles(pg_cluster, db.name, binding)
    with psycopg.connect(pg_cluster.dsn(db.name), autocommit=True) as admin:
        admin.execute(sql.SQL("ALTER ROLE {} BYPASSRLS").format(
            sql.Identifier(binding.role("serving_gateway"))))  # fmt: skip
        # pg_read_all_data would bypass every grant: any membership is a SET ROLE escape.
        admin.execute(sql.SQL("GRANT pg_read_all_data TO {}").format(
            sql.Identifier(binding.role("parser"))))  # fmt: skip
        admin.execute(sql.SQL("ALTER ROLE {} INHERIT").format(
            sql.Identifier(binding.role("collector"))))  # fmt: skip
        admin.execute(sql.SQL("ALTER ROLE {} SET app.tenant_id = 'tenant-x'").format(
            sql.Identifier(binding.role("policy_controller"))))  # fmt: skip
        admin.execute(sql.SQL("ALTER ROLE {} IN DATABASE {} RESET search_path").format(
            sql.Identifier(binding.role("audit_reader")), sql.Identifier(db.name)))  # fmt: skip
    with pg_cluster.connect(db.name, role=db.migrator) as conn:
        with pytest.raises(IsolationRefusedError) as info:
            apply_isolation(conn, binding)
        message = str(info.value)
        for needle in ("serving_gateway role has a privileged", "parser role is a member",
                       "collector role has a privileged attribute or INHERIT",
                       "audit_reader role search_path",
                       "policy_controller role has cluster-wide settings"):  # fmt: skip
            assert needle in message
        # Nothing changed: the storage installation is still exact.
        assert verify_storage(conn).complete
    # A J1-only database (no storage schema) is refused before any change.
    j1_only = storage_factory("isoj1", storage=False)
    other = runtime_binding("j1o")
    create_runtime_roles(pg_cluster, j1_only.name, other)
    with (
        pg_cluster.connect(j1_only.name, role=j1_only.migrator) as conn,
        pytest.raises(Exception, match=r"storage|not the complete"),
    ):
        apply_isolation(conn, other)


@pytest.mark.threat("G3-SEC-16")
def test_isolation_is_not_reapplied_and_drift_is_reported(
    isolated_owner_conn: Any, isolated: Isolated
) -> None:
    with pytest.raises(Exception, match=r"not the complete|storage"):
        apply_isolation(
            isolated_owner_conn, isolated.binding
        )  # already applied: refused, no change
    gw = isolated.binding.role("serving_gateway")
    with isolated_owner_conn.transaction():
        grant = sql.SQL("GRANT SELECT ON g2_contract.usage_period TO {}")
        isolated_owner_conn.execute(grant.format(sql.Identifier(gw)))
        isolated_owner_conn.execute("GRANT USAGE ON TYPE g2_contract.sha256 TO PUBLIC")
        report = verify_isolation(isolated_owner_conn, isolated.binding)
        joined = "; ".join(report.problems)
        assert f"runtime role {gw} holds a privilege on or owns g2_contract.usage_period" in joined
        assert "PUBLIC still has USAGE on type g2_contract.sha256" in joined
        with pytest.raises(IsolationVerificationError):
            require_isolated_installation(isolated_owner_conn, isolated.binding)
        raise psycopg.Rollback()
    assert require_isolated_installation(isolated_owner_conn, isolated.binding).complete


def _contexts(n: int) -> list[Any]:
    authority = IdentityAuthority(DigestKey.generate(), origin=ORIGIN, control=AlwaysAvailable())
    owners = [make_owner(authority, tag=str(i)) for i in range(n)]
    decisions = []
    for o in owners:
        ctx = authority.authenticate_session(o.session, T0)
        request = ReleaseRequest(o.tenant_id, current_policy="allowed", lineage_complete=True,
                                 retention_allowed=True)  # fmt: skip
        decision = authority.authorize(ctx, "getUsage", request, T0)
        assert decision.allowed
        decisions.append(decision)
    return decisions


def _seed(conn: Any, tenants: list[str]) -> None:
    for t in tenants:
        conn.execute("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (t,))
        conn.execute("SELECT set_config('app.tenant_id', %s, true)", (t,))
        conn.execute(
            "INSERT INTO g2_contract.usage_period VALUES (%s,'p1',now(),now()+interval '1 day',"
            "'plan',10,0,0)",
            (t,),
        )
    conn.commit()


@pytest.mark.threat("G3-SEC-15")
def test_pooled_connection_context_a_then_b_and_abort_then_anonymous(
    pg_cluster: Any, storage_factory: Any
) -> None:
    """G3-SEC-15 mechanics on the real J1 RLS policy.

    Runs as the schema owner (NOSUPERUSER NOBYPASSRLS, bound by FORCE RLS) because no runtime
    role has any granted projection yet; the owner is never a request-pool role. The same check
    under a granted gateway role is owed when fixed serving functions land (D-FUND03-1).
    """
    db = storage_factory("isopool")
    a, b = _contexts(2)
    with ExitStack() as connections:
        conn = connections.enter_context(pg_cluster.role_conn(db.name, db.migrator))
        _seed(conn, [a.tenant_id, b.tenant_id])
        count = "SELECT tenant_id FROM g2_contract.usage_period"
        with tenant_transaction(conn, a, T0):
            assert conn.execute(count).fetchall() == [(a.tenant_id,)]
        with tenant_transaction(conn, b, T0):
            assert conn.execute(count).fetchall() == [(b.tenant_id,)]
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),  # WITH CHECK: no cross write
                conn.transaction(),
            ):
                conn.execute(
                    "INSERT INTO g2_contract.usage_period VALUES (%s,'p2',now(),"
                    "now()+interval '1 day','plan',1,0,0)",
                    (a.tenant_id,),
                )
        assert conn.execute("SELECT current_setting('app.tenant_id', true)").fetchone()[0] in (
            "",
            None,
        )
        assert conn.execute(count).fetchall() == []  # absent context denies
        conn.rollback()
        with pytest.raises(RuntimeError, match="boom"), tenant_transaction(conn, a, T0):
            raise RuntimeError("boom")
        assert conn.closed  # an aborted A transaction discards the connection
        fresh = connections.enter_context(pg_cluster.role_conn(db.name, db.migrator))
        assert fresh.execute(count).fetchall() == []  # anonymous sees nothing
        fresh.rollback()
        fresh.execute(sql.SQL("SET app.tenant_id = {}").format(sql.Literal(a.tenant_id)))
        fresh.commit()  # a stale session-wide SET survives on this pooled connection
        with pytest.raises(TenantContextError, match="stale"), tenant_transaction(fresh, b, T0):
            pass
        assert fresh.closed
        other = connections.enter_context(pg_cluster.role_conn(db.name, db.migrator))
        forged = dataclasses.replace(a)  # an unsealed copy of a real allowed decision
        with (
            pytest.raises(TenantContextError, match="allowed"),
            tenant_transaction(other, forged, T0),
        ):
            pass
        with (
            pytest.raises(TenantContextError, match="stale"),
            tenant_transaction(other, a, later(6)),
        ):
            pass
