"""The complete integrated J1 installation: one atomic transaction, verified before it commits.

``install(conn)`` and ``dry_run(conn)`` are migration/test entrypoints, not runtime APIs. Both:

1. assemble and verify the manifest (core-contract base + tail = the original SHA-256) before
   touching the database, so a missing or changed base or tail is refused up front;
2. open one transaction on an idle, non-autocommit connection, take the singleton migration
   lock and refuse an incompatible target: not PostgreSQL 18, not a UTF8 database, a superuser
   or BYPASSRLS role, no CREATE privilege, default privileges that would grant on new objects,
   or any existing object (a prior, partial or base-only installation, a stray marker);
3. execute every statement in original order under a fixed ``search_path``;
4. verify the result (``verify_installation``: declared objects, completeness guards, final
   function bodies, typed guards, schema-catalog rows, no runtime grants, pinned definition
   digest) and call ``refuse_incomplete_installation``;
5. ``install`` commits only when every check passed; ``dry_run`` always rolls back and confirms
   the database is empty again. Any failure rolls the whole installation back and raises.

The installation grants nothing: unsupported source/customer/payment/provider/runtime
operations stay denied. Passing these checks proves a fixture-level installation in an isolated
PostgreSQL 18; it is not deployment qualification (OPS04, HUMAN-H101). There is deliberately no
post-commit uninstall: dropping the installed schemas is an irreversible custodian decision
under G5 section 4, not an automatic reverse migration (ADR-003).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

from engine.database import migration
from engine.database.catalog_inventory import (
    SchemaObjects,
    catalog_interface,
    catalog_objects,
    declared_objects,
    missing_completeness_guards,
    object_difference,
    objects_within,
    refuse_incomplete_installation,
)
from engine.database.definition import (
    SAFE_SEARCH_PATH,
    definition_digest,
    function_body_problems,
    installed_definition,
    safe_search_path,
    unreadable_schemas,
)
from engine.database.hygiene import privilege_problems, uninventoried_objects
from engine.database.migration import (
    MIGRATION_LOCK_KEY,
    Connection,
    InstallationEvidenceError,
    InstallationReport,
    MigrationError,
    numbered_steps,
    one_row,
    run_migration,
)

from .base import verify_assembly_binding
from .definition import (
    INTEGRATED_DEFINITION_SHA256,
    SCHEMAS,
    TYPED_GUARD_TGTYPE,
    contract_typed_projections,
    installed_typed_projections,
)
from .manifest import INTEGRATED, InstallationManifest, assemble


class InstallationRefusedError(MigrationError, RuntimeError):
    """The target is incompatible or not empty; nothing was executed."""


class InstallationFailedError(MigrationError, RuntimeError):
    """A statement or a post-install check failed; the whole installation was rolled back."""


class InstallationVerificationError(MigrationError, RuntimeError):
    """The connected database is not exactly the complete integrated installation."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__("not the complete integrated J1 installation: " + "; ".join(problems))


@dataclass(frozen=True, slots=True)
class InstallationEvidence:
    """What an installation run did and proved. Store ``to_json()`` with the release record."""

    manifest: dict[str, Any]  # identities + the base's assembly_binding()
    committed: bool
    database: str
    migration_role: str
    server_version: str
    server_version_num: int
    transaction_started_at: str  # PostgreSQL now() of the installation transaction
    migration_lock_key: int
    definition_sha256: str
    later_guards_missing_after_base: tuple[str, ...]
    later_guards_missing_after_tail: tuple[str, ...]
    interface_changes: dict[str, tuple[str, ...]] = field(default_factory=dict)
    layer: str = "fixture-verified (isolated PostgreSQL 18; not deployment qualification)"

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, indent=2)


def install(conn: Connection) -> InstallationEvidence:
    """Install, verify and COMMIT the complete integrated J1 schema, or roll back and raise."""
    return _run_installation(conn, commit=True)


def dry_run(conn: Connection) -> InstallationEvidence:
    """Install and verify in a transaction that is always rolled back (migration rehearsal)."""
    evidence = _run_installation(conn, commit=False)  # already rolled back
    try:
        leftover = catalog_objects(conn)
    finally:
        conn.rollback()
    if leftover != _EMPTY:
        raise InstallationFailedError(f"rollback left objects behind: {leftover}")
    return evidence


def verify_installation(conn: Connection) -> InstallationReport:
    """Read-only check that the database holds exactly the complete integrated installation.

    Runs in a savepoint inside the caller's open transaction, or in its own short read-only
    transaction otherwise (an idle connection stays idle afterwards), so a failing read never
    leaves the caller's transaction aborted. Run it as the migration owner: a role that cannot
    read both schemas gets a report naming that problem instead of a verdict.
    """
    manifest = assemble()
    with conn.transaction():
        unreadable = unreadable_schemas(conn, SCHEMAS)
        if unreadable:
            return InstallationReport(
                "", (f"role cannot read schemas {unreadable}; verify as the migration owner",)
            )
        return _verify(conn, manifest)


def require_complete_installation(conn: Connection) -> InstallationReport:
    """``verify_installation`` that raises ``InstallationVerificationError`` on any problem.

    Consumers call this before relying on the integrated schema. It proves structure only:
    current actor/remedy/root/G5 authority and every runtime guard still govern each use.
    On a database that also holds the storage objects this fails by design (D201 adds declared
    J1 constraints and a catalog row): call ``require_complete_installation`` of
    ``engine.database.storage``.
    """
    report = verify_installation(conn)
    if not report.complete:
        raise InstallationVerificationError(report.problems)
    return report


def verify_installation_evidence(evidence: Mapping[str, Any]) -> None:
    """Accept only evidence of a committed complete installation of the current exact bytes.

    Raises ``BaseIntegrityError`` when the base changed, ``ManifestIntegrityError``
    when the tail changed, ``InstallationEvidenceError`` (a ``ValueError``) when the record is
    malformed, a rolled-back rehearsal, incomplete or names other bytes.
    """
    manifest = assemble()
    try:
        recorded, binding = evidence["manifest"], evidence["manifest"]["base_binding"]
        committed, missing = evidence["committed"], evidence["later_guards_missing_after_tail"]
    except (KeyError, TypeError) as exc:
        raise InstallationEvidenceError(f"malformed installation evidence: missing {exc}") from exc
    if committed is not True:
        raise InstallationEvidenceError(
            "evidence is from a rolled-back rehearsal, not a committed installation"
        )
    if list(missing):
        raise InstallationEvidenceError(
            f"evidence records missing later guards after the tail: {missing}"
        )
    verify_assembly_binding(binding)
    if recorded != manifest.record():
        raise InstallationEvidenceError(
            "evidence manifest does not match the current integrated SQL"
        )
    if evidence["definition_sha256"] != INTEGRATED_DEFINITION_SHA256:
        raise InstallationEvidenceError(
            "evidence definition digest is not the pinned integrated definition"
        )


# --- internals ---------------------------------------------------------------------------

_EMPTY = SchemaObjects()  # no object in any user schema


def _run_installation(conn: Connection, *, commit: bool) -> InstallationEvidence:
    """The installation as one migration step (``run_migration``: READ COMMITTED, the lock).

    The manifest is assembled before any SQL runs, so a missing or changed base or tail raises
    first.
    """
    return run_migration(
        conn,
        assemble,
        lambda manifest: _install_in_transaction(conn, manifest, commit=commit),
        commit=commit,
        refused=InstallationRefusedError,
    )


def _install_in_transaction(
    conn: Connection, manifest: InstallationManifest, *, commit: bool
) -> InstallationEvidence:
    conn.execute("SELECT set_config('search_path', %s, true)", (SAFE_SEARCH_PATH,))
    facts = _preflight(conn)
    migration.execute_statements(
        conn, numbered_steps(manifest.base_statements), InstallationFailedError
    )
    missing_after_base = missing_completeness_guards(conn)
    interface_after_base = catalog_interface(conn)
    migration.execute_statements(
        conn, numbered_steps(manifest.tail_statements), InstallationFailedError
    )
    interface_after_tail = catalog_interface(conn)
    report = _verify(conn, manifest)
    if not report.complete:
        raise InstallationFailedError(
            "post-install verification failed; rolled back: " + "; ".join(report.problems)
        )
    refuse_incomplete_installation(conn)  # the base's fail-closed probe, called explicitly
    missing_after_tail = missing_completeness_guards(conn)  # () here; recorded as measured
    return InstallationEvidence(
        manifest=manifest.record(),
        committed=commit,
        database=facts.database,
        migration_role=facts.role,
        server_version=facts.server_version,
        server_version_num=facts.server_version_num,
        transaction_started_at=facts.transaction_started_at,
        migration_lock_key=MIGRATION_LOCK_KEY,
        definition_sha256=report.definition_sha256,
        later_guards_missing_after_base=tuple(f"{g.kind}:{g.name}" for g in missing_after_base),
        later_guards_missing_after_tail=tuple(f"{g.kind}:{g.name}" for g in missing_after_tail),
        interface_changes=_interface_changes(interface_after_base, interface_after_tail),
    )


@dataclass(frozen=True, slots=True)
class PreflightFacts:
    """What the installer reads about the target before executing anything."""

    database: str
    role: str
    server_version: str
    server_version_num: int
    transaction_started_at: str
    encoding: str
    superuser: bool
    bypass_rls: bool
    can_create: bool
    default_acl_entries: int
    existing_objects: SchemaObjects
    other_objects: tuple[str, ...] = ()  # sequences, standalone types, extensions, event triggers


def preflight_problems(facts: PreflightFacts) -> list[str]:
    """Every reason the target is incompatible with the installation (empty = compatible)."""
    problems = []
    if facts.server_version_num // 10000 != INTEGRATED.postgres_major:
        problems.append(
            f"PostgreSQL {facts.server_version} is not major {INTEGRATED.postgres_major}"
        )
    if facts.encoding != "UTF8":
        problems.append(f"database encoding {facts.encoding} is not UTF8")
    if facts.superuser or facts.bypass_rls:
        problems.append(f"migration role {facts.role} must be NOSUPERUSER NOBYPASSRLS")
    if not facts.can_create:
        problems.append(f"migration role {facts.role} lacks CREATE on database {facts.database}")
    if facts.default_acl_entries:
        problems.append(
            f"{facts.default_acl_entries} default privilege entries would grant on installed "
            "objects"
        )
    if facts.existing_objects != _EMPTY or facts.other_objects:
        found = facts.existing_objects if facts.existing_objects != _EMPTY else ""
        problems.append(
            f"database is not empty (prior, partial or marker objects): {found} "
            f"{list(facts.other_objects)}".strip()
        )
    return problems


def _preflight(conn: Connection) -> PreflightFacts:
    row = one_row(
        conn,
        "SELECT current_database(), current_user, current_setting('server_version'),"
        " current_setting('server_version_num')::int, now()::text,"
        " pg_encoding_to_char(d.encoding), r.rolsuper, r.rolbypassrls,"
        " has_database_privilege(current_database(), 'CREATE'),"
        " (SELECT count(*) FROM pg_default_acl)"
        " FROM pg_database d, pg_roles r"
        " WHERE d.datname = current_database() AND r.rolname = current_user",
    )
    database, role, version, version_num, started, encoding, superuser, bypass, create, acls = row
    facts = PreflightFacts(
        database=database,
        role=role,
        server_version=version,
        server_version_num=version_num,
        transaction_started_at=started,
        encoding=encoding,
        superuser=superuser,
        bypass_rls=bypass,
        can_create=create,
        default_acl_entries=acls,
        existing_objects=catalog_objects(conn),
        other_objects=uninventoried_objects(conn),
    )
    problems = preflight_problems(facts)
    if problems:
        raise InstallationRefusedError("; ".join(problems))
    return facts


def _verify(conn: Connection, manifest: InstallationManifest) -> InstallationReport:
    problems: list[str] = []
    major = conn.info.server_version // 10000
    if major != INTEGRATED.postgres_major:
        problems.append(f"PostgreSQL {major} is not {INTEGRATED.postgres_major}")
    with safe_search_path(conn):
        # Objects in other schemas are not inventoried here; an additive schema that alters J1
        # (the storage installer's D201) is verified by its own installer (ADR-005).
        objects = objects_within(catalog_objects(conn), SCHEMAS)
        declared = declared_objects(manifest.statements)
        if objects != declared:
            problems.append(object_difference(declared, objects, subject="catalog objects"))
        missing = missing_completeness_guards(conn)
        if missing:
            names = ", ".join(f"{g.kind}:{g.name}" for g in missing)
            problems.append(f"later guards missing: {names}")
        if not set(SCHEMAS) <= objects.schemas:
            return InstallationReport("", (*problems, "J1 schemas are not installed"))
        problems += function_body_problems(
            conn, manifest.statements, SCHEMAS, report_undeclared=False
        )
        problems += _typed_guard_problems(conn, objects)
        problems += _catalog_row_problems(conn, manifest, objects)
        definition = installed_definition(conn, SCHEMAS)
        problems += privilege_problems(
            conn,
            definition,
            SCHEMAS,
            owners_problem="installed objects have {count} owners, expected one migration role",
            check_owner_role=False,
        )
    digest = definition_digest(definition)
    if digest != INTEGRATED_DEFINITION_SHA256:
        problems.append(f"definition digest {digest} is not the pinned integrated definition")
    return InstallationReport(digest, tuple(problems))


def _typed_guard_problems(conn: Connection, objects: SchemaObjects) -> list[str]:
    expected = contract_typed_projections()
    installed = installed_typed_projections(conn)
    problems = [f"typed guard missing: {p}" for p in sorted(expected - installed.keys())]
    problems += [f"typed guard not in contract: {p}" for p in sorted(installed.keys() - expected)]
    problems += [
        f"typed guard {p} is not an enabled BEFORE INSERT OR UPDATE row trigger"
        for p, tgtype in sorted(installed.items())
        if p in expected and tgtype != TYPED_GUARD_TGTYPE
    ]
    if "j1_contract.schema_catalog" not in objects.tables:
        return [*problems, "j1_contract.schema_catalog is missing"]
    catalog = {r[0] for r in conn.execute("SELECT record_type FROM j1_contract.schema_catalog")}
    problems += [
        f"typed guard record type {record_type} has no j1_contract.schema_catalog row"
        for record_type in sorted({p[2] for p in expected} - catalog)
    ]
    return problems


def _catalog_row_problems(
    conn: Connection, manifest: InstallationManifest, objects: SchemaObjects
) -> list[str]:
    problems = []
    for schema in SCHEMAS:
        if f"{schema}.schema_catalog" not in objects.tables:
            continue  # already reported as a missing declared table
        prefix = f"INSERT INTO {schema}.schema_catalog VALUES ('"
        declared = {
            s.text.split(prefix, 1)[1].split("'", 1)[0]
            for s in manifest.statements
            if prefix in s.text
        }
        stored = {
            r[0] for r in conn.execute(f"SELECT record_type FROM {schema}.schema_catalog".encode())
        }
        if stored != declared:
            problems.append(
                f"{schema}.schema_catalog rows differ: missing={sorted(declared - stored)} "
                f"extra={sorted(stored - declared)}"
            )
    return problems


def _interface_changes(before: dict[str, str], after: dict[str, str]) -> dict[str, tuple[str, ...]]:
    return {
        "added": tuple(sorted(after.keys() - before.keys())),
        "changed": tuple(sorted(k for k in before.keys() & after.keys() if before[k] != after[k])),
        "removed": tuple(sorted(before.keys() - after.keys())),
    }
