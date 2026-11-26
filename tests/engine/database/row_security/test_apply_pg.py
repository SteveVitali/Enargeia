"""AC4/AC7 in isolated PostgreSQL 18 + PostGIS 3.6: catalog-derived table sets, the locked
one-transaction apply/dry-run with its refusals, and the composing verifier with every tampering
case. Databases here are grant-free (the behavioural grants live only in test_rls_pg's world).

Fixture evidence only (D-AMEND01-1, HUMAN-H101).
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from psycopg import sql

import engine.database.row_security.installer as installer_module
from engine.database import migration
from engine.database.isolation import IsolationVerificationError, require_isolated_installation
from engine.database.migration import MIGRATION_LOCK_KEY
from engine.database.row_security import (
    ENGINE_CHILD_TABLES,
    ENGINE_RLS_TABLES,
    ENGINE_TENANT_TABLES,
    ROW_SECURITY_POLICY_DIGEST,
    SHARED_WRITER_NULLABLE_TENANT,
    SHARED_WRITER_TENANTLESS,
    RowSecurityFailedError,
    RowSecurityRefusedError,
    RowSecurityVerificationError,
    apply_row_security,
    declared_objects,
    dry_run,
    require_row_security,
    verify_row_security,
)
from engine.database.storage import SOURCE_AMENDMENTS, load_storage_artifacts
from tests.engine.database.row_security.support import DECLARED_POLICY_COUNT
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg


@pytest.fixture(scope="module")
def isolated(row_security_factory: Any) -> Any:
    """The exact AM-01 isolated pre-amendment state; tests here never commit to it."""
    return row_security_factory("amend_pre", with_policies=False)


@pytest.fixture
def pre_conn(pg_cluster: Any, isolated: Any) -> Iterator[Conn]:
    """Idle owner connection to the module's pre-amendment database; rolled back."""
    with pg_cluster.role_conn(isolated.name, isolated.migrator) as conn:
        yield conn


@pytest.fixture
def amended_conn(pg_cluster: Any, row_security_db: Any) -> Iterator[Conn]:
    """Owner connection to the shared row-security database; rolled back."""
    with pg_cluster.role_conn(row_security_db.name, row_security_db.migrator) as conn:
        yield conn


def assert_pre_state(conn: Conn, binding: Any) -> None:
    require_isolated_installation(conn, binding)
    assert installer_module._amendment_objects(conn) == []
    conn.rollback()


# --- AC4: table sets equal their catalog-derived rules ------------------------------------


def test_the_declared_table_sets_equal_their_catalog_rules(pre_conn: Conn) -> None:
    def tables(query: str) -> tuple[str, ...]:
        return tuple(r[0] for r in pre_conn.execute(query.encode()).fetchall())

    base = """SELECT n.nspname||'.'||c.relname FROM pg_class c JOIN pg_namespace n
      ON n.oid=c.relnamespace WHERE c.relkind IN ('r','p') AND {} ORDER BY 1"""
    tenant_col = "EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid=c.oid AND"
    tenant_col += " a.attname='tenant_id' AND NOT a.attisdropped{})"
    no_policy = "NOT EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid=c.oid)"
    assert tables(base.format(
        f"n.nspname IN ('g2_contract','j1_contract') AND c.relforcerowsecurity"
        f" AND {tenant_col.format(' AND NOT a.attnotnull')}"
    )) == SHARED_WRITER_NULLABLE_TENANT  # fmt: skip
    assert tables(base.format(
        f"n.nspname = 'platform_contract' AND c.relforcerowsecurity AND NOT"
        f" {tenant_col.format('')} AND {no_policy}"
    )) == SHARED_WRITER_TENANTLESS  # fmt: skip
    assert tables(base.format(f"n.nspname = 'engine_p2' AND {tenant_col.format('')}")) == (
        ENGINE_TENANT_TABLES
    )
    # Children: engine_p2 tables without tenant_id reachable by FK from a tenant table's rows.
    fks = pre_conn.execute(
        "SELECT c.conrelid::regclass::text, c.confrelid::regclass::text, a.attname, f.attname"
        " FROM pg_constraint c CROSS JOIN LATERAL unnest(c.conkey, c.confkey) k(col, fcol)"
        " JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.col"
        " JOIN pg_attribute f ON f.attrelid=c.confrelid AND f.attnum=k.fcol"
        " WHERE c.contype='f' AND c.connamespace='engine_p2'::regnamespace"
    ).fetchall()
    tenantful = set(ENGINE_TENANT_TABLES)
    found: set[str] = set()
    grew = True
    while grew:
        new = {child for child, parent, *_ in fks if parent in tenantful | found}
        new -= tenantful
        grew = not new <= found
        found |= new
    assert found == {c.table for c in ENGINE_CHILD_TABLES}
    for child in ENGINE_CHILD_TABLES:  # each declared join is an actual foreign-key column pair
        assert (child.table, child.parent, child.column, child.parent_column) in fks, child
    rls = tables(base.format("n.nspname = 'engine_p2' AND c.relrowsecurity"))
    assert rls == ()  # today no engine_p2 table has RLS
    pre_conn.rollback()


# --- AC7: apply / dry_run ------------------------------------------------------------------


def test_apply_commits_exactly_the_amendment_and_the_verifier_proves_it(
    pg_cluster: Any, row_security_factory: Any
) -> None:
    target = row_security_factory("amend_apply", with_policies=False)
    with pg_cluster.connect(target.name, role=target.migrator) as conn:
        report = apply_row_security(conn, target.binding)
        assert report.complete and report.definition_sha256 == ROW_SECURITY_POLICY_DIGEST
        again = require_row_security(conn, target.binding)
        assert again.definition_sha256 == ROW_SECURITY_POLICY_DIGEST
        live = installer_module._policies(conn)
        declared = {(p.table, p.name) for p in declared_objects(target.binding)[0]}
        assert declared <= live.keys() and len(declared) == DECLARED_POLICY_COUNT
        rls = installer_module._rls(conn)
        assert all(rls[t] == "enabled=True forced=True" for t in ENGINE_RLS_TABLES)
        # The isolation verifier is unchanged: with row security it reports the AM-02 objects.
        with pytest.raises(IsolationVerificationError):
            require_isolated_installation(conn, target.binding)
        conn.rollback()
        with pytest.raises(RowSecurityRefusedError, match="already exist"):
            apply_row_security(conn, target.binding)


def test_dry_run_verifies_and_leaves_the_pre_state(pre_conn: Conn, isolated: Any) -> None:
    report = dry_run(pre_conn, isolated.binding)
    assert report.complete and report.definition_sha256 == ROW_SECURITY_POLICY_DIGEST
    assert_pre_state(pre_conn, isolated.binding)


def test_a_failing_verification_rolls_everything_back(
    pre_conn: Conn, isolated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(installer_module, "ROW_SECURITY_POLICY_DIGEST", "0" * 64)
    with pytest.raises(RowSecurityFailedError, match="policy digest"):
        apply_row_security(pre_conn, isolated.binding)
    assert_pre_state(pre_conn, isolated.binding)


def test_a_failing_statement_rolls_everything_back(
    pre_conn: Conn, isolated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    policies, statements = declared_objects(isolated.binding)
    broken = (*statements[:-1], "CREATE POLICY broken ON engine_p2.no_such_table USING (true);")
    monkeypatch.setattr(installer_module, "declared_objects", lambda b: (policies, broken))
    with pytest.raises(RowSecurityFailedError, match="failed; rolled back"):
        apply_row_security(pre_conn, isolated.binding)
    assert_pre_state(pre_conn, isolated.binding)


def test_every_declared_statement_runs_through_the_executor_seam(
    pre_conn: Conn, isolated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The amendment executes exactly its declared statements, in order, through the one
    statement executor, so a patch of ``migration.execute_statements`` intercepts it (ADR-080)."""
    real = migration.execute_statements
    seen: list[str] = []

    def recording(conn: Conn, steps: Any, failed: Any) -> None:
        steps = list(steps)
        seen.extend(step.sql for step in steps)
        real(conn, steps, failed)

    monkeypatch.setattr(migration, "execute_statements", recording)
    dry_run(pre_conn, isolated.binding)
    assert seen == list(declared_objects(isolated.binding)[1])
    assert_pre_state(pre_conn, isolated.binding)


def test_apply_waits_for_the_migration_lock(
    pg_cluster: Any, pre_conn: Conn, isolated: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The amendment runs through the one migration runner: while another session holds the
    migration lock it waits before executing any declared statement (here: until its
    lock_timeout) and changes nothing (ADR-080)."""
    executed: list[object] = []
    monkeypatch.setattr(migration, "execute_statements", lambda *args: executed.append(args))
    with pg_cluster.role_conn(isolated.name, None) as holder:
        holder.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        pre_conn.execute("SET lock_timeout = '300ms'")
        pre_conn.commit()
        with pytest.raises(psycopg.errors.LockNotAvailable):
            apply_row_security(pre_conn, isolated.binding)
        holder.rollback()
    assert executed == []
    assert_pre_state(pre_conn, isolated.binding)


def test_apply_refuses_autocommit_and_busy_connections(pre_conn: Conn, isolated: Any) -> None:
    pre_conn.execute("SELECT 1")  # now INTRANS
    with pytest.raises(RowSecurityRefusedError, match="idle"):
        apply_row_security(pre_conn, isolated.binding)
    pre_conn.rollback()
    pre_conn.autocommit = True
    with pytest.raises(RowSecurityRefusedError, match="idle"):
        dry_run(pre_conn, isolated.binding)
    pre_conn.autocommit = False
    assert_pre_state(pre_conn, isolated.binding)


@pytest.mark.parametrize("who", ["superuser", "probe", "writer"])
def test_apply_refuses_a_superuser_or_non_owner_caller(
    pg_cluster: Any, isolated: Any, pre_conn: Conn, who: str
) -> None:
    role = {"superuser": None, "probe": isolated.probe,
            "writer": isolated.binding.role("validated_writer")}[who]  # fmt: skip
    with (
        pg_cluster.role_conn(isolated.name, role) as conn,
        pytest.raises(RowSecurityRefusedError, match="schema owner"),
    ):
        apply_row_security(conn, isolated.binding)
    assert_pre_state(pre_conn, isolated.binding)


def test_apply_refuses_an_already_amended_target(amended_conn: Conn, row_security_db: Any) -> None:
    with pytest.raises(RowSecurityRefusedError, match="already exist"):
        apply_row_security(amended_conn, row_security_db.binding)
    require_row_security(amended_conn, row_security_db.binding)


def test_apply_refuses_a_non_isolated_target(
    pg_cluster: Any, storage_db: Any, isolated: Any
) -> None:
    with (
        pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn,
        pytest.raises(RowSecurityRefusedError, match="AM-01 isolated storage installation"),
    ):
        apply_row_security(conn, isolated.binding)  # roles exist, PUBLIC defaults not revoked


def test_apply_refuses_a_pre_am01_installation(pg_cluster: Any, row_security_factory: Any) -> None:
    """An isolated installation whose page-token guard is the pre-AM-01 body (ADR-014)."""
    target = row_security_factory("amend_pream01", with_policies=False)
    (amendment,) = SOURCE_AMENDMENTS  # AM-01: the page-token guard statement
    statement = load_storage_artifacts()[0].statements[amendment.ordinal - 1].text
    original = statement.replace("<> (CASE", "<> CASE").replace("END)\n", "END\n", 1)
    original = original.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    assert "<> CASE WHEN" in original and original != statement
    with pg_cluster.connect(target.name, role=target.migrator) as conn:
        conn.execute("SET LOCAL check_function_bodies = off")
        conn.execute(original.encode())
        conn.commit()
        with pytest.raises(RowSecurityRefusedError, match="check_page_tokens"):
            apply_row_security(conn, target.binding)
        with pytest.raises(RowSecurityRefusedError):
            dry_run(conn, target.binding)


# --- AC7: the composing verifier ------------------------------------------------------------


def test_the_amended_installation_verifies_and_the_pre_state_does_not(
    amended_conn: Conn, row_security_db: Any, pre_conn: Conn, isolated: Any
) -> None:
    report = verify_row_security(amended_conn, row_security_db.binding)
    assert report.complete and report.definition_sha256 == ROW_SECURITY_POLICY_DIGEST
    missing = verify_row_security(pre_conn, isolated.binding)
    assert not missing.complete
    assert sum(p.startswith("missing policy") for p in missing.problems) == DECLARED_POLICY_COUNT
    flags = [p for p in missing.problems if p.startswith("changed RLS flags of")]
    assert len(flags) == len(ENGINE_RLS_TABLES)


def test_the_verifier_takes_the_migration_lock_and_reads_as_the_owner_only(
    pg_cluster: Any, amended_conn: Conn, row_security_db: Any
) -> None:
    amended_conn.execute("SELECT 1")
    verify_row_security(amended_conn, row_security_db.binding)  # inside the caller's txn
    held = amended_conn.execute(
        "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND pid=pg_backend_pid()"
        " AND objid = %s",
        (MIGRATION_LOCK_KEY & 0xFFFFFFFF,),
    ).fetchone()
    assert held == (1,)
    amended_conn.rollback()
    with pg_cluster.role_conn(row_security_db.name, row_security_db.probe) as probe:
        report = verify_row_security(probe, row_security_db.binding)
        assert report.problems == ("verify the amendment as the migration owner",)


TAMPERING = [
    # Outside the AM-02 objects, drift is caught by the composed pre-state (isolation -> storage).
    ("CREATE POLICY extra ON platform_contract.scope_head FOR SELECT USING (true)",
     "pre-amendment state: storage catalog objects differ from the declared SQL: policies"
     " missing=[] extra=['platform_contract.scope_head.extra']"),
    ("CREATE POLICY shared_writer_select ON engine_p2.generation FOR SELECT USING (true)",
     "extra=['engine_p2.generation.shared_writer_select']"),
    ("DROP POLICY shared_writer_insert ON j1_contract.document",
     "missing policy ('j1_contract.document', 'shared_writer_insert')"),
    ("ALTER POLICY shared_writer_select ON j1_contract.document USING (true)",
     "changed policy ('j1_contract.document', 'shared_writer_select')"),
    ("ALTER POLICY shared_writer_select ON j1_contract.document TO {probe}",
     "changed policy ('j1_contract.document', 'shared_writer_select')"),
    ("ALTER POLICY shared_writer_update ON platform_contract.record_version TO PUBLIC",
     "changed policy ('platform_contract.record_version', 'shared_writer_update')"),
    ("ALTER POLICY parent_tenant_isolation ON engine_p2.query_scope USING (true)",
     "changed policy ('engine_p2.query_scope', 'parent_tenant_isolation')"),
    ("DROP POLICY shared_writer_delete_scope ON engine_p2.engine_result_part",
     "missing policy ('engine_p2.engine_result_part', 'shared_writer_delete_scope')"),
    ("ALTER TABLE engine_p2.query_session NO FORCE ROW LEVEL SECURITY",
     "changed RLS flags of engine_p2.query_session"),
    ("ALTER TABLE engine_p2.engine_delivery_receipt DISABLE ROW LEVEL SECURITY",
     "changed RLS flags of engine_p2.engine_delivery_receipt"),
    ("ALTER TABLE platform_contract.scope_head NO FORCE ROW LEVEL SECURITY",
     "rls_forced missing=['platform_contract.scope_head']"),
    ("GRANT SELECT ON j1_contract.document TO {writer}",
     "runtime role {writer} holds a privilege on or owns j1_contract.document"),
    ("CREATE TYPE engine_p2.tamper AS ENUM ('x')", "PUBLIC can use type engine_p2.tamper"),
    ("CREATE FUNCTION engine_p2.tamper() RETURNS int LANGUAGE sql AS 'SELECT 1'",
     "function engine_p2.tamper is not declared"),
]  # fmt: skip


@pytest.mark.parametrize(("tamper", "match"), TAMPERING, ids=[t[0][:48] for t in TAMPERING])
def test_the_verifier_reports_each_tampering(
    amended_conn: Conn, row_security_db: Any, tamper: str, match: str
) -> None:
    names = {
        "probe": row_security_db.probe,
        "writer": row_security_db.binding.role("validated_writer"),
    }
    amended_conn.execute(tamper.format(**names).encode())
    report = verify_row_security(amended_conn, row_security_db.binding)
    assert not report.complete
    assert any(match.format(**names) in p for p in report.problems), report.problems
    with pytest.raises(RowSecurityVerificationError):
        require_row_security(amended_conn, row_security_db.binding)


def test_the_verifier_reports_a_bypassrls_writer(pg_cluster: Any, row_security_db: Any) -> None:
    writer = row_security_db.binding.role("validated_writer")
    # only the superuser can set BYPASSRLS
    with pg_cluster.role_conn(row_security_db.name, None) as admin:
        admin.execute(sql.SQL("ALTER ROLE {} BYPASSRLS").format(sql.Identifier(writer)))
        admin.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(row_security_db.migrator)))
        assert admin.execute("SELECT current_setting('is_superuser')").fetchone() == ("off",)
        report = verify_row_security(admin, row_security_db.binding)
        assert f"role {writer} is SUPERUSER or BYPASSRLS" in report.problems
        admin.rollback()


@pytest.mark.parametrize(
    ("setting", "match"),
    [
        ("ALTER ROLE ALL SET app.tenant_id = 't1'", "for every role (cluster-wide)"),
        ("ALTER ROLE {owner} IN DATABASE {db} SET app.tenant_id = 't1'", "(this database)"),
        ("ALTER ROLE {owner} SET app.tenant_id = 't1'", "(cluster-wide)"),
    ],
    ids=["every role, cluster-wide", "owner, this database", "owner, cluster-wide"],
)
def test_the_verifier_reports_a_default_tenant_context(
    pg_cluster: Any, row_security_db: Any, setting: str, match: str
) -> None:
    """A default app.tenant_id would turn "no context" into a tenant scope (review finding)."""
    owner, db = sql.Identifier(row_security_db.migrator), sql.Identifier(row_security_db.name)
    # the superuser sets the default, rolled back
    with pg_cluster.role_conn(row_security_db.name, None) as admin:
        admin.execute(sql.SQL(setting).format(owner=owner, db=db))
        admin.execute(sql.SQL("SET LOCAL ROLE {}").format(owner))
        report = verify_row_security(admin, row_security_db.binding)
        assert any(p.startswith("default app.tenant_id=t1") and match in p for p in report.problems)
        admin.rollback()
