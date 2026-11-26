"""AC1/AC3 in isolated PostgreSQL 18: complete atomic installation, verification and refusals.

Installer tests use a fresh empty database each (``empty_db``); behaviour tests share the
committed ``core_contract_db`` installation. Nothing here is deployment qualification (HUMAN-H101).
"""

from __future__ import annotations

import dataclasses
import json
import threading
from typing import Any

import psycopg
import pytest

import engine.database.core_contract as core_contract
import engine.database.core_contract.installer as install_module
from engine.database import migration
from engine.database.catalog_inventory import (
    COMPLETENESS_GUARDS,
    SchemaObjects,
    catalog_objects,
    declared_objects,
    missing_completeness_guards,
    refuse_incomplete_installation,
)
from engine.database.core_contract import (
    INTEGRATED,
    INTEGRATED_DEFINITION_SHA256,
    BaseIntegrityError,
    InstallationFailedError,
    InstallationRefusedError,
    InstallationVerificationError,
    ManifestIntegrityError,
    assemble,
    dry_run,
    install,
    require_complete_installation,
    verify_installation,
    verify_installation_evidence,
)
from engine.database.core_contract.base import ARTIFACT_RESOURCE
from engine.database.core_contract.manifest import TAIL_RESOURCE
from engine.database.migration import MIGRATION_LOCK_KEY
from tests.support.database.base_fragment import apply_base_fragment
from tests.support.database.seams import replace_packaged_sql
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg

EMPTY = SchemaObjects()


def j1_schemas(conn: Conn) -> list[str]:
    rows = conn.execute(
        "SELECT nspname FROM pg_namespace WHERE nspname IN ('g2_contract','j1_contract')"
    ).fetchall()
    conn.rollback()
    return [r[0] for r in rows]


# --- the committed installation and its evidence ----------------------------------------


def test_installation_realizes_exactly_the_complete_declared_sql(core_contract_conn: Conn) -> None:
    """D-FUND01.1-2: catalog_objects equals declared_objects of ALL 645 statements."""
    assert catalog_objects(core_contract_conn) == declared_objects(assemble().statements)
    assert missing_completeness_guards(core_contract_conn) == ()
    refuse_incomplete_installation(core_contract_conn)  # the base's fail-closed probe now passes


def test_installation_verifies_completely(core_contract_conn: Conn) -> None:
    report = require_complete_installation(core_contract_conn)
    assert report.complete and report.definition_sha256 == INTEGRATED_DEFINITION_SHA256


def test_evidence_binds_the_exact_base_and_original_sha(core_contract_db: Any) -> None:
    evidence = core_contract_db.evidence
    assert evidence.committed
    assert evidence.migration_role == core_contract_db.migrator
    assert evidence.server_version_num // 10000 == 18
    assert evidence.migration_lock_key == MIGRATION_LOCK_KEY
    assert evidence.manifest == assemble().record()
    assert evidence.manifest["sha256"] == INTEGRATED.sha256
    assert evidence.later_guards_missing_after_base == tuple(
        f"{g.kind}:{g.name}" for g in COMPLETENESS_GUARDS
    )
    assert evidence.later_guards_missing_after_tail == ()
    stored = json.loads(evidence.to_json())
    verify_installation_evidence(stored)


def test_evidence_is_invalidated_by_changed_base_bytes(
    core_contract_db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored = json.loads(core_contract_db.evidence.to_json())
    replace_packaged_sql(
        monkeypatch, core_contract, ARTIFACT_RESOURCE, lambda b: b.replace(b";", b" ;", 1)
    )
    with pytest.raises(BaseIntegrityError):
        verify_installation_evidence(stored)


def test_rehearsal_or_malformed_evidence_is_not_installation_evidence(
    empty_db_conn: Conn, core_contract_db: Any
) -> None:
    rehearsal = json.loads(dry_run(empty_db_conn).to_json())
    with pytest.raises(ValueError, match="rolled-back rehearsal"):
        verify_installation_evidence(rehearsal)
    incomplete = json.loads(core_contract_db.evidence.to_json())
    incomplete["later_guards_missing_after_tail"] = ["tables:j1_contract.schema_catalog"]
    with pytest.raises(ValueError, match="missing later guards"):
        verify_installation_evidence(incomplete)
    with pytest.raises(ValueError, match="malformed"):
        verify_installation_evidence({"committed": True})


def test_evidence_naming_other_bytes_is_rejected(core_contract_db: Any) -> None:
    stored = json.loads(core_contract_db.evidence.to_json())
    stored["manifest"]["base_binding"]["statement_count"] = 250
    with pytest.raises(BaseIntegrityError, match="statement_count"):
        verify_installation_evidence(stored)
    stored = json.loads(core_contract_db.evidence.to_json())
    stored["manifest"]["sequence_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="manifest"):
        verify_installation_evidence(stored)


def test_tail_diff_against_the_base_interface_is_additive_except_one_drop_not_null(
    core_contract_db: Any,
) -> None:
    """Canonical tail line 1828 (`invoice.provider_charge_id DROP NOT NULL`) is its only
    change to the base type/constraint interface; everything else the tail adds."""
    changes = core_contract_db.evidence.interface_changes
    assert changes["changed"] == ("column:j1_contract.invoice.provider_charge_id",)
    assert changes["removed"] == (
        "constraint:j1_contract.invoice.invoice_provider_charge_id_not_null",
    )
    assert "column:j1_contract.invoice.reconciliation_unit_id" in changes["added"]
    assert all(not key.startswith("column:g2_contract.") for key in changes["added"])


# --- AC1: dry run (install then roll back) -----------------------------------------------


def test_dry_run_installs_verifies_and_rolls_back_to_an_empty_database(
    empty_db_conn: Conn,
) -> None:
    evidence = dry_run(empty_db_conn)
    assert not evidence.committed
    assert evidence.definition_sha256 == INTEGRATED_DEFINITION_SHA256
    assert catalog_objects(empty_db_conn) == EMPTY
    empty_db_conn.rollback()
    install(empty_db_conn)  # the rehearsal left nothing that blocks the real installation
    assert verify_installation(empty_db_conn).complete


# --- AC3: refusals before anything runs ---------------------------------------------------


def test_reinstalling_onto_a_complete_installation_is_refused(
    pg_cluster: Any, core_contract_db: Any
) -> None:
    with pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn:
        with pytest.raises(InstallationRefusedError, match="not empty"):
            install(conn)
        assert verify_installation(conn).complete


def test_a_base_only_partial_installation_is_refused_and_reported(empty_db_conn: Conn) -> None:
    apply_base_fragment(empty_db_conn)
    empty_db_conn.commit()
    with pytest.raises(InstallationRefusedError, match="not empty"):
        install(empty_db_conn)
    report = verify_installation(empty_db_conn)
    assert any("later guards missing" in p for p in report.problems)
    with pytest.raises(InstallationVerificationError):
        require_complete_installation(empty_db_conn)


@pytest.mark.parametrize(
    "marker",
    [
        "CREATE TABLE public.installation_complete (ok boolean)",
        "CREATE SEQUENCE public.installation_marker",
        "CREATE TYPE public.installation_state AS ENUM ('complete')",
        "CREATE TYPE public.installation_record AS (ok boolean)",
    ],
)
def test_a_stray_marker_object_is_refused(empty_db_conn: Conn, marker: str) -> None:
    empty_db_conn.execute(marker.encode())
    empty_db_conn.commit()
    with pytest.raises(InstallationRefusedError, match="not empty"):
        install(empty_db_conn)


def test_default_privileges_that_would_grant_runtime_access_are_refused(
    pg_cluster: Any, empty_db: Any, empty_db_conn: Conn
) -> None:
    probe = pg_cluster.role("fund012_probe")
    empty_db_conn.execute(f'ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO "{probe}"'.encode())
    empty_db_conn.commit()
    with pytest.raises(InstallationRefusedError, match="default privilege"):
        install(empty_db_conn)
    assert j1_schemas(empty_db_conn) == []


def test_superuser_and_bypassrls_roles_are_refused(pg_cluster: Any, empty_db: Any) -> None:
    with (
        pg_cluster.connect(empty_db.name) as superuser,  # the harness login is a superuser
        pytest.raises(InstallationRefusedError, match="NOSUPERUSER NOBYPASSRLS"),
    ):
        install(superuser)
    bypass = pg_cluster.role("fund012_bypass", attributes="NOLOGIN NOSUPERUSER BYPASSRLS")
    with pg_cluster.connect(empty_db.name) as admin:
        admin.execute(f'GRANT CREATE ON DATABASE "{empty_db.name}" TO "{bypass}"'.encode())
        admin.commit()
    with pg_cluster.connect(empty_db.name, role=bypass) as conn:
        with pytest.raises(InstallationRefusedError, match="NOSUPERUSER NOBYPASSRLS"):
            install(conn)
        assert j1_schemas(conn) == []


def test_a_role_without_create_on_the_database_is_refused(pg_cluster: Any, empty_db: Any) -> None:
    outsider = pg_cluster.role("fund012_outsider")
    with (
        pg_cluster.connect(empty_db.name, role=outsider) as conn,
        pytest.raises(InstallationRefusedError, match="lacks CREATE"),
    ):
        install(conn)


def test_a_non_utf8_database_is_refused(pg_cluster: Any) -> None:
    owner = pg_cluster.role("fund012_latin1")
    name = pg_cluster.database("fund012_latin1", owner=owner, encoding="LATIN1")
    with (
        pg_cluster.connect(name, role=owner) as conn,
        pytest.raises(InstallationRefusedError, match="encoding LATIN1"),
    ):
        install(conn)


def test_changed_or_missing_base_is_refused_before_any_sql(
    empty_db_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_packaged_sql(
        monkeypatch, core_contract, ARTIFACT_RESOURCE, lambda b: b + b"-- marker\n"
    )
    with pytest.raises(BaseIntegrityError):
        install(empty_db_conn)
    monkeypatch.undo()
    replace_packaged_sql(monkeypatch, core_contract, ARTIFACT_RESOURCE, lambda _: b"")
    with pytest.raises(BaseIntegrityError):
        install(empty_db_conn)
    assert empty_db_conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert j1_schemas(empty_db_conn) == []


def test_missing_tail_is_refused_before_any_sql(
    empty_db_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_packaged_sql(monkeypatch, core_contract, TAIL_RESOURCE, lambda _: b"")
    with pytest.raises(ManifestIntegrityError, match="missing tail"):
        install(empty_db_conn)
    assert j1_schemas(empty_db_conn) == []


def test_the_singleton_migration_lock_is_held_for_the_installation(
    pg_cluster: Any, empty_db: Any, empty_db_conn: Conn
) -> None:
    """A second installer waits on the same advisory lock (here: until its lock_timeout)."""
    with pg_cluster.connect(empty_db.name) as holder:
        holder.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        empty_db_conn.execute("SET lock_timeout = '300ms'")
        empty_db_conn.commit()
        with pytest.raises(psycopg.errors.LockNotAvailable):
            install(empty_db_conn)
        holder.rollback()
    assert j1_schemas(empty_db_conn) == []


@pytest.mark.parametrize("isolation", [None, psycopg.IsolationLevel.REPEATABLE_READ])
def test_concurrent_installers_serialize_and_exactly_one_wins(
    pg_cluster: Any, empty_db: Any, isolation: Any
) -> None:
    """Even a caller asking for REPEATABLE READ gets the refusal, not a duplicate-schema error."""
    results: list[object] = []

    def run() -> None:
        with pg_cluster.connect(empty_db.name, role=empty_db.owner) as conn:
            conn.isolation_level = isolation
            try:
                results.append(install(conn))
            except InstallationRefusedError as exc:
                results.append(exc)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(type(r).__name__ for r in results) == [
        "InstallationEvidence",
        "InstallationRefusedError",
    ]


# --- AC3: failures after SQL ran roll the WHOLE installation back -------------------------


def _with_failing_statement(predicate: Any, replacement: str) -> Any:
    """``assemble`` whose first statement matching ``predicate`` really fails on the server."""
    real = assemble()
    target = next(s for s in real.statements if predicate(s.text))
    statements = tuple(
        dataclasses.replace(s, text=replacement) if s is target else s for s in real.statements
    )
    return target, lambda: dataclasses.replace(real, statements=statements)


@pytest.mark.parametrize(
    ("label", "predicate", "replacement"),
    [
        (
            "first tail statement",
            lambda t: t.startswith("CREATE TABLE j1_contract.schema_catalog"),
            "CREATE TABLE j1_contract.schema_catalog (record_type no_such_type);",
        ),
        (
            "final dispatch function",
            lambda t: t.startswith("CREATE FUNCTION j1_contract.assert_refund_dispatch"),
            "CREATE FUNCTION j1_contract.assert_refund_dispatch(p text) RETURNS void"
            " LANGUAGE plpgsql AS $$ BEGIN this is not plpgsql; END $$;",
        ),
    ],
)
@pytest.mark.parametrize("entrypoint", [install, dry_run])
def test_a_failed_statement_rolls_back_the_whole_installation(
    empty_db_conn: Conn,
    monkeypatch: pytest.MonkeyPatch,
    label: str,
    predicate: Any,
    replacement: str,
    entrypoint: Any,
) -> None:
    target, failing = _with_failing_statement(predicate, replacement)
    monkeypatch.setattr(install_module, "assemble", failing)
    with pytest.raises(InstallationFailedError, match=f"statement {target.ordinal} "):
        entrypoint(empty_db_conn)
    assert empty_db_conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert catalog_objects(empty_db_conn) == EMPTY, label  # base statements were undone too


def test_a_runtime_grant_appearing_during_installation_fails_verification_and_rolls_back(
    pg_cluster: Any, empty_db_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A partial successor that grants runtime access is refused before commit (the grant is
    injected through the statement-executor seam, after the last statement)."""
    probe = pg_cluster.role("fund012_runtime")
    real_execute = migration.execute_statements
    last = f"statement {INTEGRATED.statement_count} "

    def execute_then_grant(conn: Conn, steps: Any, failed: Any) -> None:
        steps = list(steps)
        real_execute(conn, steps, failed)
        if steps and steps[-1].label.startswith(last):
            conn.execute(f'GRANT SELECT ON j1_contract.invoice TO "{probe}"'.encode())

    monkeypatch.setattr(migration, "execute_statements", execute_then_grant)
    with pytest.raises(
        InstallationFailedError, match=f"SELECT on relation j1_contract.invoice granted to {probe}"
    ):
        install(empty_db_conn)
    assert catalog_objects(empty_db_conn) == EMPTY
