"""The policy-registry schema (operator decision B71, ADR-219): installed once beside the exact
row-security installation without changing it, its pinned definition, its own forced row
security for the validated writer, append-only rows and the installer's refusals."""

from __future__ import annotations

import secrets
from collections.abc import Iterator

import psycopg
import pytest

from engine.database import pinned_sql
from engine.database.policy_registry import (
    JOURNAL,
    POLICY_REGISTRY_DEFINITION_DIGEST,
    PolicyRegistryFailedError,
    PolicyRegistryRefusedError,
    install_policy_registry,
    verify_policy_registry,
)
from engine.database.row_security import ROW_SECURITY_POLICY_DIGEST, require_row_security
from tests.support.database.contract_rows import CoreContractRows
from tests.support.postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory

pytestmark = pytest.mark.pg

_ROW = (
    f"INSERT INTO {JOURNAL} (scope_id, epoch, previous_epoch, record_kind, object_id,"
    " version_key, body, body_sha256, storage_id, knowledge_sequence, actor, recorded_at)"
    " VALUES (%s, 1, NULL, 'registry.SourceIdentity', 'R1', 'S1', '{}'::jsonb, %s, NULL, NULL,"
    " 'worker', now())"
)


@pytest.fixture(scope="module")
def installed(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    db = row_security_factory("policy_registry")
    with pg_cluster.role_conn(db.name, db.migrator) as owner:
        report = install_policy_registry(owner, db.binding)
    assert report.complete, report.problems
    return db


@pytest.fixture
def owner(pg_cluster: PgCluster, installed: RowSecurityDb) -> Iterator[Connection]:
    with pg_cluster.role_conn(installed.name, installed.migrator) as conn:
        yield conn


def test_the_installed_schema_is_the_pinned_definition(
    owner: Connection, installed: RowSecurityDb
) -> None:
    report = verify_policy_registry(owner, installed.binding)
    assert report.problems == ()
    assert report.definition_sha256 == POLICY_REGISTRY_DEFINITION_DIGEST


def test_the_row_security_installation_is_unchanged(
    owner: Connection, installed: RowSecurityDb
) -> None:
    """The core, storage, isolation and AM-02 verifiers still pass with the schema beside them:
    no core byte, digest or policy changed (B71)."""
    assert require_row_security(owner, installed.binding).definition_sha256 == (
        ROW_SECURITY_POLICY_DIGEST
    )


def test_a_second_installation_is_refused(owner: Connection, installed: RowSecurityDb) -> None:
    with pytest.raises(PolicyRegistryRefusedError, match="already exists"):
        install_policy_registry(owner, installed.binding)


def test_the_installation_needs_the_row_security_step_first(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> None:
    bare = row_security_factory("policy_registry_bare", with_policies=False)
    with (
        pg_cluster.role_conn(bare.name, bare.migrator) as conn,
        pytest.raises(PolicyRegistryRefusedError, match="row-security installation"),
    ):
        install_policy_registry(conn, bare.binding)
    with pg_cluster.role_conn(bare.name, bare.migrator) as conn:
        (exists,) = conn.execute("SELECT to_regnamespace('policy_registry') IS NOT NULL").fetchone()
        assert exists is False


def test_the_installation_is_refused_to_another_role(
    pg_cluster: PgCluster, installed: RowSecurityDb
) -> None:
    with (
        pg_cluster.role_conn(installed.name, None) as superuser,
        pytest.raises(PolicyRegistryRefusedError, match="schema owner"),
    ):
        install_policy_registry(superuser, installed.binding)


def test_changed_sql_bytes_are_refused_before_any_sql(
    owner: Connection, installed: RowSecurityDb, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = pinned_sql.packaged_bytes
    monkeypatch.setattr(
        "engine.database.policy_registry.installer.packaged_bytes",
        lambda package, resource: original(package, resource).replace(b"append-only", b"mutable"),
    )
    with pytest.raises(PolicyRegistryFailedError, match="bytes changed"):
        install_policy_registry(owner, installed.binding)


@pytest.mark.parametrize(
    "tamper",
    [
        "DROP TRIGGER registry_write_append_only ON policy_registry.registry_write",
        "ALTER TABLE policy_registry.registry_write NO FORCE ROW LEVEL SECURITY",
        "DROP POLICY registry_write_writer_select ON policy_registry.registry_write",
        "ALTER TABLE policy_registry.registry_write DROP CONSTRAINT"
        " registry_write_scope_id_previous_epoch_fkey",
    ],
)
def test_the_verifier_reports_a_changed_definition(
    owner: Connection, installed: RowSecurityDb, tamper: str
) -> None:
    owner.execute(tamper.encode())
    report = verify_policy_registry(owner, installed.binding)
    assert any("definition digest" in p for p in report.problems), report.problems


def test_the_verifier_reports_a_grant(owner: Connection, installed: RowSecurityDb) -> None:
    owner.execute(f"GRANT SELECT ON {JOURNAL} TO PUBLIC".encode())
    report = verify_policy_registry(owner, installed.binding)
    assert any("runtime privilege SELECT" in p for p in report.problems), report.problems


def test_the_verifier_reports_a_disabled_trigger(
    owner: Connection, installed: RowSecurityDb
) -> None:
    owner.execute(f"ALTER TABLE {JOURNAL} DISABLE TRIGGER registry_write_append_only".encode())
    report = verify_policy_registry(owner, installed.binding)
    assert any("is disabled" in p for p in report.problems), report.problems


def test_the_verifier_reports_a_missing_schema(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> None:
    db = row_security_factory("policy_registry_absent")
    with pg_cluster.role_conn(db.name, db.migrator) as conn:
        report = verify_policy_registry(conn, db.binding)
    assert "schema policy_registry is not installed" in report.problems


def _granted_writer(pg_cluster: PgCluster, db: RowSecurityDb) -> str:
    """Test-only grants in this throwaway database (F-018: no runtime grant ships)."""
    writer = db.binding.role("validated_writer")
    with pg_cluster.role_conn(db.name, None) as admin:
        admin.execute(f'GRANT USAGE ON SCHEMA policy_registry TO "{writer}"'.encode())
        admin.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE ON {JOURNAL} TO "{writer}"'.encode())
        admin.commit()
    return writer


@pytest.fixture
def journal_world(
    pg_cluster: PgCluster, installed: RowSecurityDb
) -> Iterator[tuple[Connection, str]]:
    """The writer (with test-only grants, UPDATE and DELETE included) and a fresh committed
    scope with one commit point; the writer's connection is rolled back at the end."""
    writer = _granted_writer(pg_cluster, installed)
    scope = f"journal-scope-{secrets.token_hex(4)}"
    with pg_cluster.role_conn(installed.name, None) as admin:
        rows = CoreContractRows(admin, integrated=True, seed=False)
        rows.scope(scope)
        rows.commit_point(scope, 1)
        admin.commit()
    with pg_cluster.role_conn(installed.name, writer) as conn:
        yield conn, scope


def test_the_writer_appends_and_reads_tenantless_rows(
    journal_world: tuple[Connection, str],
) -> None:
    conn, scope = journal_world
    conn.execute(_ROW, (scope, "0" * 64))
    assert conn.execute(f"SELECT count(*) FROM {JOURNAL}").fetchone() == (1,)


def test_the_writer_neither_reads_nor_appends_under_a_tenant_context(
    journal_world: tuple[Connection, str],
) -> None:
    conn, scope = journal_world
    conn.execute(_ROW, (scope, "0" * 64))
    conn.execute("SELECT set_config('app.tenant_id', 'tenant-a', true)")
    assert conn.execute(f"SELECT count(*) FROM {JOURNAL}").fetchone() == (0,)
    with pytest.raises(psycopg.errors.InsufficientPrivilege, match="row-level security"):
        conn.execute(_ROW.replace("'R1'", "'R2'"), (scope, "0" * 64))


def test_no_policy_lets_the_writer_change_or_remove_a_row(
    journal_world: tuple[Connection, str],
) -> None:
    """Even with UPDATE and DELETE granted, row security has no policy for them: nothing is
    visible to change."""
    conn, scope = journal_world
    conn.execute(_ROW, (scope, "0" * 64))
    assert conn.execute(f"UPDATE {JOURNAL} SET actor = 'other'").rowcount == 0
    assert conn.execute(f"DELETE FROM {JOURNAL}").rowcount == 0
    assert conn.execute(f"SELECT actor FROM {JOURNAL}").fetchone() == ("worker",)


@pytest.mark.parametrize(
    "change",
    [f"UPDATE {JOURNAL} SET actor = 'other'", f"DELETE FROM {JOURNAL}", f"TRUNCATE {JOURNAL}"],
)
def test_rows_are_append_only_even_for_the_superuser(
    pg_cluster: PgCluster, installed: RowSecurityDb, change: str
) -> None:
    with pg_cluster.role_conn(installed.name, None) as admin:
        rows = CoreContractRows(admin, integrated=True, seed=False)
        rows.scope("append-only-scope")
        rows.commit_point("append-only-scope", 1)
        admin.execute(_ROW, ("append-only-scope", "0" * 64))
        with pytest.raises(psycopg.errors.RestrictViolation, match="append-only"):
            admin.execute(change.encode())


@pytest.mark.parametrize(
    ("epoch", "previous"),
    [(2, None), (1, 0), (3, 1)],
    ids=["no-previous", "first-names-one", "gap"],
)
def test_the_journal_is_contiguous(
    pg_cluster: PgCluster, installed: RowSecurityDb, epoch: int, previous: int | None
) -> None:
    with pg_cluster.role_conn(installed.name, None) as admin:
        rows = CoreContractRows(admin, integrated=True, seed=False)
        rows.scope("contiguous-scope")
        rows.commit_point("contiguous-scope", 1)
        with pytest.raises(psycopg.errors.IntegrityError):
            admin.execute(
                _ROW.replace("VALUES (%s, 1, NULL,", "VALUES (%s, %s, %s,"),
                ("contiguous-scope", epoch, previous, "0" * 64),
            )
