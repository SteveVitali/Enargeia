"""AC1/AC2 in isolated PostgreSQL 18 + PostGIS 3.6: the exact ordered overlay + D201 installation
after J1, its verification, evidence, refusals and whole transactional rollback / reapply.

Installer tests use a fresh target each (J1 installed, PostGIS created, nothing else); the
committed shared ``storage_db`` serves read-only checks. Nothing here is deployment
qualification (HUMAN-H101).
"""

from __future__ import annotations

import dataclasses
import json
import threading
from typing import Any

import psycopg
import pytest
from psycopg import sql

import engine.database.storage as storage
import engine.database.storage.artifacts as artifacts_module
import engine.database.storage.installer as installer_module
from engine.database import migration
from engine.database.catalog_inventory import (
    SchemaObjects,
    catalog_objects,
    declared_objects,
    objects_within,
)
from engine.database.core_contract import INTEGRATED_DEFINITION_SHA256
from engine.database.core_contract import SCHEMAS as J1_SCHEMAS
from engine.database.core_contract import install as install_j1
from engine.database.core_contract import verify_installation as verify_j1
from engine.database.definition import installed_definition
from engine.database.migration import MIGRATION_LOCK_KEY
from engine.database.storage import (
    CORE_CONTRACT_CHANGES,
    D201_HANDLE_REGISTRATION,
    ENGINE_STORAGE,
    NEW_SCHEMAS,
    PLATFORM_OVERLAY,
    STORAGE_DEFINITION_SHA256,
    StorageArtifactIntegrityError,
    StorageInstallationFailedError,
    StorageInstallationRefusedError,
    StorageVerificationError,
    core_contract_change_problems,
    dry_run,
    install,
    load_storage_artifacts,
    require_complete_installation,
    verify_installation,
    verify_installation_evidence,
)
from tests.support.database.seams import replace_packaged_sql
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg

EMPTY = SchemaObjects()


def storage_objects(conn: Conn) -> SchemaObjects:
    objects = objects_within(catalog_objects(conn), NEW_SCHEMAS)
    conn.rollback()
    return objects


def assert_exactly_j1(conn: Conn) -> None:
    """The target holds the complete J1 installation and nothing of the storage schema."""
    report = verify_j1(conn)
    assert report.complete, report.problems
    assert storage_objects(conn) == EMPTY
    catalog = conn.execute(
        "SELECT count(*) FROM g2_contract.schema_catalog WHERE record_type = %s",
        (D201_HANDLE_REGISTRATION.record_type,),
    ).fetchone()
    conn.rollback()
    assert catalog == (0,)


# --- the committed installation and its evidence ----------------------------------------


def test_the_installation_verifies_completely(storage_owner_conn: Conn) -> None:
    report = require_complete_installation(storage_owner_conn)
    assert report.complete and report.definition_sha256 == STORAGE_DEFINITION_SHA256


def test_the_installation_realizes_exactly_the_declared_sql(storage_owner_conn: Conn) -> None:
    declared = declared_objects(tuple(s for a in load_storage_artifacts() for s in a.statements))
    assert storage_objects(storage_owner_conn) == declared
    assert declared.schemas == frozenset(NEW_SCHEMAS)


def test_j1_is_unchanged_except_the_exact_declared_d201_delta(storage_owner_conn: Conn) -> None:
    definition = installed_definition(storage_owner_conn, J1_SCHEMAS)
    assert {k: definition.get(k) for k in CORE_CONTRACT_CHANGES} == {
        k: v[1] for k, v in CORE_CONTRACT_CHANGES.items()
    }
    assert core_contract_change_problems(definition) == []
    # Any other J1 difference is caught: an extra key or an edited inherited definition.
    extra = {**definition, "constraint:g2_contract.tenant.marker": "CHECK (true)"}
    assert "an inherited J1 subject changed" in core_contract_change_problems(extra)[-1]
    edited_key = "constraint:g2_contract.schema_catalog.schema_catalog_semantic_owner_check"
    edited = {**definition, edited_key: "CHECK (true)"}
    assert any(
        "is not its declared post-D201 value" in p for p in core_contract_change_problems(edited)
    )


def test_core_contract_verifier_alone_sees_only_the_declared_delta(
    storage_owner_conn: Conn,
) -> None:
    """Why consumers of the storage objects call the storage verifier (which also proves J1)."""
    problems = verify_j1(storage_owner_conn).problems
    assert len(problems) == 2, problems
    assert "rows differ: missing=[] extra=['D201.SourceRecordHandleV2']" in problems[0]
    assert problems[1].startswith("definition digest ")
    assert INTEGRATED_DEFINITION_SHA256 not in problems[1].split()[2]


def test_evidence_binds_the_exact_artifacts_and_prerequisites(storage_db: Any) -> None:
    evidence = storage_db.evidence
    assert evidence.committed is True
    assert list(evidence.artifacts) == [a.record() for a in load_storage_artifacts()]
    assert evidence.j1_definition_sha256 == INTEGRATED_DEFINITION_SHA256
    assert evidence.definition_sha256 == STORAGE_DEFINITION_SHA256
    assert evidence.postgis_version.startswith("3.6.")
    assert evidence.migration_role == storage_db.migrator
    assert evidence.server_version_num // 10000 == 18
    assert "not deployment qualification" in evidence.layer
    verify_installation_evidence(json.loads(evidence.to_json()))


# The FUND02.1 (pre-AM-01) record of the overlay and its storage digest, as landed in PR #5. A
# historical record: its literal artifact_path is the path the bytes had then (a retained
# reference, ADR-069 §5), and its sequence digest is a deliberate copy of the pre-AM-01 overlay
# sequence that test_artifacts.py re-derives from the unamended design source.
PRE_AM01_OVERLAY = {
    "name": "platform_overlay",
    "artifact_path": "engine/foundation/fund02_1/sql/platform_overlay.sql",
    "source_path": "docs/design/platform_v0_4/storage/platform_overlay.sql",
    "sha256": "6ab3d5b1f9d50ac84e9a14a6e9e1703a77883c66b894fa0d1d90371e0297c4f1",
    "byte_length": 84755,
    "line_count": 1123,
    "statement_count": 313,
    "sequence_sha256": "97a70b250c526c98038683f1c302d132988bb8b21f8ef3f9488fbbc9de54cb16",
    "schema": "platform_contract",
}
PRE_AM01_DEFERRAL = {
    "artifact": "platform_overlay",
    "ordinal": 59,
    "start_line": 535,
    "statement_sha256": "8d14ea9536778ec1071b39b5093971f09204ae6e0e39fcb0b46382eeb9b90229",
    "function": "platform_contract.check_page_tokens()",
    "reason": "unparenthesized CASE",
}


def test_pre_am01_evidence_is_refused(storage_db: Any) -> None:
    """ADR-014: evidence of the FUND02.1 installation (before AM-01) is not current evidence."""
    record = json.loads(storage_db.evidence.to_json())
    pre = {
        **record,
        "artifacts": [PRE_AM01_OVERLAY, record["artifacts"][1]],
        "deferred_body_checks": [PRE_AM01_DEFERRAL],
        "definition_sha256": "56d6d7bcba67778d40a9c1b74dd0e0a3a3f479ce736e1f8587e5669bd8d8c260",
    }
    with pytest.raises(ValueError, match="artifacts do not match"):
        verify_installation_evidence(pre)
    # The same record with its path re-pinned to today's location is still refused: the refusal
    # comes from its content digests, not from the old path alone (ADR-069 §5).
    same_path = {**PRE_AM01_OVERLAY, "artifact_path": PLATFORM_OVERLAY.artifact_path}
    assert same_path["artifact_path"] == record["artifacts"][0]["artifact_path"]
    with pytest.raises(ValueError, match="artifacts do not match"):
        verify_installation_evidence({**pre, "artifacts": [same_path, record["artifacts"][1]]})
    for key in ("deferred_body_checks", "definition_sha256"):  # each alone is refused too
        with pytest.raises(ValueError, match=key):
            verify_installation_evidence({**record, key: pre[key]})


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"committed": False}, "rolled-back rehearsal"),
        ({"definition_sha256": "0" * 64}, "definition_sha256"),
        ({"j1_definition_sha256": "0" * 64}, "j1_definition_sha256"),
        ({"deferred_body_checks": [{"artifact": "platform_overlay"}]}, "deferred_body_checks"),
        ({"artifacts": []}, "artifacts do not match"),
        ({"server_version_num": 170005}, "is not PostgreSQL 18"),
        ({"postgis_version": "3.5.2"}, "is not the supported minor"),
        ({"migration_lock_key": 1}, "singleton migration lock"),
    ],
)
def test_rehearsal_or_foreign_evidence_is_rejected(
    storage_db: Any, change: dict[str, Any], match: str
) -> None:
    record = {**json.loads(storage_db.evidence.to_json()), **change}
    with pytest.raises(ValueError, match=match):
        verify_installation_evidence(record)


def test_malformed_evidence_is_rejected(storage_db: Any) -> None:
    record = json.loads(storage_db.evidence.to_json())
    del record["catalog_registration"]
    with pytest.raises(ValueError, match="malformed"):
        verify_installation_evidence(record)


def test_evidence_is_invalidated_by_changed_artifact_bytes(
    storage_db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    for identity in (PLATFORM_OVERLAY, ENGINE_STORAGE):
        replace_packaged_sql(monkeypatch, storage, identity.resource, lambda _: b"-- changed\n")
    with pytest.raises(StorageArtifactIntegrityError):
        verify_installation_evidence(json.loads(storage_db.evidence.to_json()))


# --- rollback / reapply and "once" -------------------------------------------------------


def test_dry_run_rolls_back_to_exactly_j1_and_install_then_reapplies(
    storage_target_conn: Conn,
) -> None:
    rehearsal = dry_run(storage_target_conn)
    assert rehearsal.committed is False and rehearsal.definition_sha256 == STORAGE_DEFINITION_SHA256
    assert_exactly_j1(storage_target_conn)  # incl. the dropped/re-added g2 semantic_owner check
    evidence = install(storage_target_conn)
    assert evidence.committed is True
    assert require_complete_installation(storage_target_conn).complete


def test_a_second_installation_is_refused_and_changes_nothing(
    pg_cluster: Any, storage_db: Any
) -> None:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        with pytest.raises(StorageInstallationRefusedError, match="schema:engine_p2"):
            install(conn)
        assert require_complete_installation(conn).complete


def test_a_partial_installation_is_refused_and_reported(storage_target_conn: Conn) -> None:
    overlay = load_storage_artifacts()[0]
    storage_target_conn.execute("SELECT set_config('check_function_bodies', 'off', true)")
    for statement in overlay.statements:
        storage_target_conn.execute(statement.text.encode())
    storage_target_conn.commit()
    with pytest.raises(StorageInstallationRefusedError, match="schema:platform_contract"):
        install(storage_target_conn)
    report = verify_installation(storage_target_conn)
    assert not report.complete
    assert any("storage schemas are not installed" in p for p in report.problems)


# --- refusals of incompatible targets ----------------------------------------------------


def test_the_j1_installation_is_required_first(pg_cluster: Any) -> None:
    owner = pg_cluster.role("fund021_noj1")
    name = pg_cluster.database("fund021_noj1", owner=owner)
    with pg_cluster.connect(name) as admin:
        admin.execute("CREATE EXTENSION postgis SCHEMA public")
        admin.commit()
    with pg_cluster.connect(name, role=owner) as conn:
        with pytest.raises(
            StorageInstallationRefusedError, match=r"J1 installation \(core contract\)"
        ):
            install(conn)
        assert storage_objects(conn) == EMPTY


def _j1_only(pg_cluster: Any, prefix: str) -> tuple[str, str]:
    owner = pg_cluster.role(prefix)
    name = pg_cluster.database(prefix, owner=owner)
    with pg_cluster.connect(name, role=owner) as conn:
        install_j1(conn)
    return name, owner


def test_postgis_is_a_prerequisite_the_installer_never_creates(pg_cluster: Any) -> None:
    name, owner = _j1_only(pg_cluster, "fund021_nogis")
    with pg_cluster.connect(name, role=owner) as conn:
        with pytest.raises(StorageInstallationRefusedError, match="PostGIS is a prerequisite"):
            install(conn)
        assert storage_objects(conn) == EMPTY
        ext = conn.execute("SELECT count(*) FROM pg_extension WHERE extname='postgis'").fetchone()
        assert ext == (0,)


def test_postgis_outside_public_is_refused(pg_cluster: Any) -> None:
    name, owner = _j1_only(pg_cluster, "fund021_gis")
    with pg_cluster.connect(name) as admin:
        admin.execute("CREATE SCHEMA gis")
        admin.execute("CREATE EXTENSION postgis SCHEMA gis")
        admin.commit()
    with (
        pg_cluster.connect(name, role=owner) as conn,
        pytest.raises(StorageInstallationRefusedError, match="PostGIS is in schema gis"),
    ):
        install(conn)


@pytest.mark.parametrize("attribute", ["BYPASSRLS", "SUPERUSER"])
def test_superuser_and_bypassrls_roles_are_refused(
    pg_cluster: Any, storage_target_db: Any, attribute: str
) -> None:
    pg_cluster.admin_execute(
        sql.SQL("ALTER ROLE {} " + attribute).format(sql.Identifier(storage_target_db.migrator))
    )
    try:
        with (
            psycopg.connect(
                pg_cluster.dsn(storage_target_db.name)
                + f" options='-c role={storage_target_db.migrator}'"
            ) as conn,
            pytest.raises(StorageInstallationRefusedError, match="NOSUPERUSER NOBYPASSRLS"),
        ):
            install(conn)
    finally:
        pg_cluster.admin_execute(
            sql.SQL("ALTER ROLE {} NOSUPERUSER NOBYPASSRLS").format(
                sql.Identifier(storage_target_db.migrator)
            )
        )
    with pg_cluster.connect(storage_target_db.name, role=storage_target_db.migrator) as conn:
        assert storage_objects(conn) == EMPTY


def test_an_owner_role_with_members_is_refused(
    pg_cluster: Any, storage_target_db: Any, storage_target_conn: Conn
) -> None:
    """A member would inherit owner access to every table (engine_p2 has no RLS)."""
    grant = sql.SQL("GRANT {} TO {}").format(
        sql.Identifier(storage_target_db.migrator), sql.Identifier(storage_target_db.probe)
    )
    pg_cluster.admin_execute(grant)
    with pytest.raises(StorageInstallationRefusedError, match="members of the owner role"):
        install(storage_target_conn)
    assert storage_objects(storage_target_conn) == EMPTY


def test_admin_only_membership_in_the_owner_is_not_owner_access(
    pg_cluster: Any, storage_target_db: Any, storage_target_conn: Conn
) -> None:
    """PostgreSQL 16+ gives a CREATEROLE creator ADMIN-only membership; that grants no access."""
    grant = sql.SQL("GRANT {} TO {} WITH ADMIN TRUE, INHERIT FALSE, SET FALSE").format(
        sql.Identifier(storage_target_db.migrator), sql.Identifier(storage_target_db.probe)
    )
    pg_cluster.admin_execute(grant)
    assert install(storage_target_conn).committed
    assert require_complete_installation(storage_target_conn).complete


def test_a_role_that_does_not_own_j1_is_refused(pg_cluster: Any, storage_target_db: Any) -> None:
    with (
        pg_cluster.connect(storage_target_db.name, role=storage_target_db.probe) as conn,
        pytest.raises(StorageInstallationRefusedError, match="does not own the J1"),
    ):
        install(conn)


def test_default_privileges_that_would_grant_runtime_access_are_refused(
    storage_target_db: Any, storage_target_conn: Conn
) -> None:
    storage_target_conn.execute(
        sql.SQL("ALTER DEFAULT PRIVILEGES GRANT SELECT ON TABLES TO {}").format(
            sql.Identifier(storage_target_db.probe)
        )
    )
    storage_target_conn.commit()
    with pytest.raises(StorageInstallationRefusedError, match="default privilege entries"):
        install(storage_target_conn)


@pytest.mark.parametrize(
    ("marker", "match"),
    [
        ("CREATE SCHEMA engine_p2", "schema:engine_p2"),
        ("CREATE TABLE public.stray (x int)", "relation:public.stray"),
        ("CREATE FUNCTION public.stray() RETURNS int LANGUAGE sql AS 'SELECT 1'", "function:"),
        ("CREATE EXTENSION pg_trgm SCHEMA public", "unsupported extensions present"),
        (
            "CREATE OPERATOR public.=== (LEFTARG = int4, RIGHTARG = int4, FUNCTION = int4eq)",
            "operator:public.===",
        ),
        (
            "CREATE COLLATION public.ci (provider = icu, locale = 'und-u-ks-level2',"
            " deterministic = false)",
            "collation:public.ci",
        ),
        ("CREATE TEXT SEARCH CONFIGURATION public.tsx (COPY = simple)", "text_search:public.tsx"),
    ],
)
def test_stray_objects_outside_j1_are_refused(
    pg_cluster: Any, storage_target_db: Any, storage_target_conn: Conn, marker: str, match: str
) -> None:
    with pg_cluster.connect(storage_target_db.name) as admin:
        admin.execute(marker.encode())
        admin.commit()
    with pytest.raises(StorageInstallationRefusedError, match=match):
        install(storage_target_conn)


# --- failures after SQL ran roll the WHOLE installation back -----------------------------


def _with_failing_statement(name: str, predicate: Any, replacement: str) -> Any:
    real = load_storage_artifacts()
    artifact = next(a for a in real if a.identity.name == name)
    victim = next(s for s in artifact.statements if predicate(s.text))
    patched = dataclasses.replace(
        artifact,
        statements=tuple(
            dataclasses.replace(s, text=replacement) if s is victim else s
            for s in artifact.statements
        ),
    )
    return victim, lambda: tuple(patched if a is artifact else a for a in real)


@pytest.mark.parametrize(
    ("name", "predicate", "replacement"),
    [
        (
            "platform_overlay",
            lambda t: t.startswith("CREATE TABLE platform_contract.mapping_predicate"),
            "CREATE TABLE platform_contract.mapping_predicate (x no_such_type);",
        ),
        (  # after D201 dropped and re-added the g2 schema_catalog owner check
            "d201_schema",
            lambda t: "CREATE TABLE engine_p2.maintenance_operation" in t,
            "CREATE TABLE engine_p2.maintenance_operation (x no_such_type);",
        ),
    ],
)
@pytest.mark.parametrize("entrypoint", [install, dry_run])
def test_a_failed_statement_rolls_back_the_whole_installation(
    storage_target_conn: Conn,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    predicate: Any,
    replacement: str,
    entrypoint: Any,
) -> None:
    victim, failing = _with_failing_statement(name, predicate, replacement)
    monkeypatch.setattr(installer_module, "load_storage_artifacts", failing)
    with pytest.raises(StorageInstallationFailedError, match=f"{name} statement {victim.ordinal} "):
        entrypoint(storage_target_conn)
    assert storage_target_conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert_exactly_j1(storage_target_conn)


def test_a_failed_registration_rolls_back_the_whole_installation(
    storage_target_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad = dataclasses.replace(D201_HANDLE_REGISTRATION, semantic_owner="D202")
    monkeypatch.setattr(installer_module, "D201_HANDLE_REGISTRATION", bad)
    with pytest.raises(StorageInstallationFailedError, match="registration failed"):
        install(storage_target_conn)
    assert_exactly_j1(storage_target_conn)


def test_a_runtime_grant_appearing_during_installation_fails_verification_and_rolls_back(
    storage_target_db: Any, storage_target_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The grant is injected through the statement-executor seam, after the D201 statements."""
    real_execute = migration.execute_statements

    def execute_then_grant(conn: Conn, steps: Any, failed: Any) -> None:
        steps = list(steps)
        real_execute(conn, steps, failed)
        if steps and steps[-1].label.startswith("d201_schema "):
            grant = f'GRANT SELECT ON engine_p2.assertion_version TO "{storage_target_db.probe}"'
            conn.execute(grant.encode())

    monkeypatch.setattr(migration, "execute_statements", execute_then_grant)
    with pytest.raises(
        StorageInstallationFailedError,
        match=(
            f"SELECT on relation engine_p2.assertion_version granted to {storage_target_db.probe}"
        ),
    ):
        install(storage_target_conn)
    assert_exactly_j1(storage_target_conn)


# --- serialization -----------------------------------------------------------------------


def test_the_singleton_migration_lock_is_held_for_the_installation(
    pg_cluster: Any, storage_target_db: Any, storage_target_conn: Conn
) -> None:
    """The same lock the core-contract installer takes: one schema migration at a time."""
    with pg_cluster.connect(storage_target_db.name) as holder:
        holder.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        storage_target_conn.execute("SET lock_timeout = '300ms'")
        storage_target_conn.commit()
        with pytest.raises(psycopg.errors.LockNotAvailable):
            install(storage_target_conn)
        holder.rollback()
    assert storage_objects(storage_target_conn) == EMPTY


@pytest.mark.parametrize("isolation", [None, psycopg.IsolationLevel.REPEATABLE_READ])
def test_concurrent_installers_serialize_and_exactly_one_wins(
    pg_cluster: Any, storage_target_db: Any, isolation: Any
) -> None:
    results: list[object] = []

    def run() -> None:
        with pg_cluster.connect(storage_target_db.name, role=storage_target_db.migrator) as conn:
            conn.isolation_level = isolation
            try:
                results.append(install(conn))
            except StorageInstallationRefusedError as exc:
                results.append(exc)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(type(r).__name__ for r in results) == [
        "StorageEvidence",
        "StorageInstallationRefusedError",
    ]
    (refusal,) = [r for r in results if isinstance(r, StorageInstallationRefusedError)]
    assert "outside J1 that no extension owns" in str(refusal)
    with pg_cluster.connect(storage_target_db.name, role=storage_target_db.migrator) as conn:
        assert require_complete_installation(conn).complete


def test_changed_artifact_bytes_are_refused_before_any_sql(
    storage_target_conn: Conn, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_packaged_sql(
        monkeypatch,
        storage,
        ENGINE_STORAGE.resource,
        lambda data: data.replace(b"CHECK(", b"CHECK (", 1),
    )
    with pytest.raises(StorageArtifactIntegrityError, match="d201_schema bytes changed"):
        install(storage_target_conn)
    assert storage_target_conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert_exactly_j1(storage_target_conn)


# --- verification detects drift (tampered inside a rolled-back transaction) --------------


@pytest.mark.parametrize(
    ("tamper", "match"),
    [
        ('GRANT SELECT ON platform_contract.publication TO "{probe}"', "granted to {probe}"),
        ('GRANT USAGE ON SCHEMA engine_p2 TO "{probe}"', "USAGE on schema engine_p2"),
        ("DROP TRIGGER record_identity ON platform_contract.record_version", "triggers missing"),
        (
            "CREATE OR REPLACE FUNCTION engine_p2.check_release_scope() RETURNS trigger"
            " LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$",
            "check_release_scope is not its final declared definition",
        ),
        ("ALTER TABLE engine_p2.geometry_value DROP CONSTRAINT geometry_value_check", "digest"),
        ("ALTER TABLE platform_contract.publication NO FORCE ROW LEVEL SECURITY", "rls_forced"),
        ("DROP POLICY validated_reader_scope ON g2_contract.validated_record", "J1"),
        (
            "ALTER TABLE g2_contract.native_occurrence"
            " DROP CONSTRAINT native_occurrence_source_record_id_storage_id_key CASCADE",
            "not its declared post-D201 value",
        ),
        ("ALTER TABLE engine_p2.release_scope DISABLE TRIGGER release_known", "is disabled"),
        ("ALTER TABLE engine_p2.repair_run DISABLE TRIGGER ALL", "RI_ConstraintTrigger"),
        ("ALTER TABLE g2_contract.commit_point DISABLE TRIGGER ALL", "commit_point.RI_"),
        ('GRANT "{owner}" TO "{probe}"', "members of the owner role"),
        ('ALTER ROLE "{owner}" BYPASSRLS', "SUPERUSER or BYPASSRLS"),
        (
            "CREATE RULE drop_writes AS ON INSERT TO engine_p2.release_scope DO INSTEAD NOTHING",
            "undeclared rule drop_writes",
        ),
        (
            "CREATE RULE drop_updates AS ON UPDATE TO platform_contract.publication"
            " DO INSTEAD NOTHING",
            "undeclared rule drop_updates",
        ),
        (
            "ALTER TABLE engine_p2.entity_type ALTER COLUMN owner_module TYPE engine_p2.id"
            ' COLLATE "C"',
            "undeclared collation on engine_p2.entity_type.owner_module",
        ),
        ("ALTER TABLE engine_p2.generation SET (fillfactor = 50)", "undeclared relation options"),
        ("ALTER TABLE engine_p2.generation REPLICA IDENTITY FULL", "undeclared replica identity"),
        (
            "CREATE STATISTICS engine_p2.st ON generation_id, state FROM engine_p2.generation",
            "undeclared extended statistics st",
        ),
        (
            "ALTER TABLE engine_p2.generation ALTER COLUMN query_compiler SET STORAGE EXTERNAL",
            "undeclared storage on engine_p2.generation.query_compiler",
        ),
        ("ALTER TABLE g2_contract.tenant SET (fillfactor = 70)", "undeclared relation options"),
        (
            "ALTER TABLE engine_p2.generation ALTER COLUMN query_compiler SET COMPRESSION pglz",
            "undeclared compression on engine_p2.generation.query_compiler",
        ),
        (
            "ALTER TABLE engine_p2.generation ALTER COLUMN state SET STATISTICS 5",
            "undeclared statistics target on engine_p2.generation.state",
        ),
        ("COMMENT ON COLUMN engine_p2.generation.state IS 'x'", "definition digest"),
    ],
)
def test_verification_detects_drift(
    storage_superuser_conn: Conn, storage_db: Any, tamper: str, match: str
) -> None:
    names = {"probe": storage_db.probe, "owner": storage_db.migrator}
    storage_superuser_conn.execute(tamper.format(**names).encode())
    report = verify_installation(storage_superuser_conn)
    assert not report.complete
    assert any(match.format(**names) in p for p in report.problems), report.problems
    with pytest.raises(StorageVerificationError):
        require_complete_installation(storage_superuser_conn)


def test_a_non_compiling_overlay_body_is_named(storage_superuser_conn: Conn) -> None:
    """No deferral is declared, so every body must compile. Reinstalling the pre-AM-01 page
    token guard (an un-upgraded installation, ADR-014) is reported as incomplete."""
    statement = load_storage_artifacts()[0].statements[artifacts_module.AM_01.ordinal - 1]
    original = statement.text.replace(
        "<> (CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END)",
        "<> CASE WHEN NEW.input_token_digest=NEW.output_token_digest THEN 1 ELSE 2 END",
    ).replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    assert original != statement.text
    storage_superuser_conn.execute("SET LOCAL check_function_bodies = off")
    storage_superuser_conn.execute(original.encode())
    report = verify_installation(storage_superuser_conn)
    assert not report.complete
    assert any(
        p.startswith("function platform_contract.check_page_tokens() does not compile")
        for p in report.problems
    ), report.problems
    assert "function platform_contract.check_page_tokens is not its final declared definition" in (
        report.problems
    )


def test_a_role_that_cannot_read_the_schemas_gets_no_verdict(
    pg_cluster: Any, storage_db: Any
) -> None:
    with pg_cluster.role_conn(storage_db.name, storage_db.probe) as conn:
        report = verify_installation(conn)
    assert not report.complete and "verify as the migration owner" in report.problems[0]
