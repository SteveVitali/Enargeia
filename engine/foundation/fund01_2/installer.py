"""The complete integrated J1 installation: one atomic transaction, verified before it commits.

``install(conn)`` and ``dry_run(conn)`` are migration/test entrypoints, not runtime APIs. Both:

1. assemble and verify the manifest (FUND01.1 base + tail = the original SHA-256) before
   touching the database, so a missing or changed base or tail is refused up front;
2. open one transaction on an idle, non-autocommit connection, take the singleton migration
   lock and refuse an incompatible target: not PostgreSQL 18, not a UTF8 database, a superuser
   or BYPASSRLS role, no CREATE privilege, default privileges that would grant on new objects,
   or any existing object (a prior, partial or base-only installation, a stray marker);
3. execute every statement in original order under a fixed ``search_path``;
4. verify the result (``verify_installation``: declared objects, FUND01.1 later guards, final
   function bodies, typed guards, schema-catalog rows, no runtime grants, pinned definition
   digest) and call FUND01.1's ``refuse_incomplete_installation``;
5. ``install`` commits only when every check passed; ``dry_run`` always rolls back and confirms
   the database is empty again. Any failure rolls the whole installation back and raises.

The installation grants nothing: unsupported source/customer/payment/provider/runtime
operations stay denied. Passing these checks proves a fixture-level installation in an isolated
PostgreSQL 18; it is not deployment qualification (OPS04, HUMAN-H101). There is deliberately no
post-commit uninstall: dropping the installed schemas is an irreversible custodian decision
under G5 section 4, not an automatic reverse migration (ADR-003).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from typing import Any

import psycopg
from psycopg.pq import TransactionStatus

from engine.foundation.fund01_1 import (
    SchemaObjects,
    Statement,
    catalog_interface,
    catalog_objects,
    declared_objects,
    missing_later_guards,
    refuse_incomplete_installation,
    verify_assembly_binding,
)

from .definition import (
    INTEGRATED_DEFINITION_SHA256,
    SAFE_SEARCH_PATH,
    SCHEMAS,
    TYPED_GUARD_TGTYPE,
    contract_typed_projections,
    declared_function_bodies,
    definition_digest,
    installed_definition,
    installed_function_bodies,
    installed_typed_projections,
    non_owner_privileges,
    safe_search_path,
)
from .manifest import INTEGRATED, InstallationManifest, assemble

# Singleton migration lock (G5 section 4 "Expand"): a transaction-scoped advisory lock, so a
# concurrent installer waits, then finds the database non-empty and is refused.
MIGRATION_LOCK_KEY = int.from_bytes(
    hashlib.sha256(b"enargeia:fund01.2:j1-integrated-installation").digest()[:8],
    "big",
    signed=True,
)

# The only non-owner privilege the canonical SQL leaves: PostgreSQL's default PUBLIC USAGE on
# the types it creates. It is unreachable while schema USAGE is revoked (finding F-001; the
# privilege-isolation owner, FUND03, decides; the canonical bytes are not changed here).
ALLOWED_NON_OWNER_PRIVILEGE = ("type", "PUBLIC", "USAGE")


class InstallationRefusedError(RuntimeError):
    """The target is incompatible or not empty; nothing was executed."""


class InstallationFailedError(RuntimeError):
    """A statement or a post-install check failed; the whole installation was rolled back."""


class InstallationVerificationError(RuntimeError):
    """The connected database is not exactly the complete integrated installation."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__("not the complete integrated J1 installation: " + "; ".join(problems))


@dataclass(frozen=True, slots=True)
class InstallationReport:
    """Result of ``verify_installation``: no problems means every check passed."""

    definition_sha256: str
    problems: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not self.problems


@dataclass(frozen=True, slots=True)
class InstallationEvidence:
    """What an installation run did and proved. Store ``to_json()`` with the release record."""

    manifest: dict[str, Any]  # identities + FUND01.1 assembly_binding()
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


def install(conn: psycopg.Connection[Any]) -> InstallationEvidence:
    """Install, verify and COMMIT the complete integrated J1 schema, or roll back and raise."""
    return _run(conn, commit=True)


def dry_run(conn: psycopg.Connection[Any]) -> InstallationEvidence:
    """Install and verify in a transaction that is always rolled back (migration rehearsal)."""
    evidence = _run(conn, commit=False)  # already rolled back
    try:
        leftover = catalog_objects(conn)
    finally:
        conn.rollback()
    if leftover != _EMPTY:
        raise InstallationFailedError(f"rollback left objects behind: {leftover}")
    return evidence


def verify_installation(conn: psycopg.Connection[Any]) -> InstallationReport:
    """Read-only check that the database holds exactly the complete integrated installation.

    Runs in a savepoint inside the caller's open transaction, or in its own short read-only
    transaction otherwise (an idle connection stays idle afterwards), so a failing read never
    leaves the caller's transaction aborted. Run it as the migration owner: a role that cannot
    read both schemas gets a report naming that problem instead of a verdict.
    """
    manifest = assemble()
    with conn.transaction():
        unreadable = _unreadable_schemas(conn)
        if unreadable:
            return InstallationReport(
                "", (f"role cannot read schemas {unreadable}; verify as the migration owner",)
            )
        return _verify(conn, manifest)


def require_complete_installation(conn: psycopg.Connection[Any]) -> InstallationReport:
    """``verify_installation`` that raises ``InstallationVerificationError`` on any problem.

    Consumers call this before relying on the integrated schema. It proves structure only:
    current actor/remedy/root/G5 authority and every runtime guard still govern each use.
    On a database that also holds the FUND02.1 storage schema this fails by design (D201 adds
    declared J1 constraints and a catalog row): call ``fund02_1.require_complete_installation``.
    """
    report = verify_installation(conn)
    if not report.complete:
        raise InstallationVerificationError(report.problems)
    return report


def verify_installation_evidence(evidence: Mapping[str, Any]) -> None:
    """Accept only evidence of a committed complete installation of the current exact bytes.

    Raises FUND01.1 ``BaseIntegrityError`` when the base changed, ``ManifestIntegrityError``
    when the tail changed, ``ValueError`` when the record is malformed, a rolled-back rehearsal,
    incomplete or names other bytes.
    """
    manifest = assemble()
    try:
        recorded, binding = evidence["manifest"], evidence["manifest"]["base_binding"]
        committed, missing = evidence["committed"], evidence["later_guards_missing_after_tail"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"malformed installation evidence: missing {exc}") from exc
    if committed is not True:
        raise ValueError("evidence is from a rolled-back rehearsal, not a committed installation")
    if list(missing):
        raise ValueError(f"evidence records missing later guards after the tail: {missing}")
    verify_assembly_binding(binding)
    if recorded != manifest.record():
        raise ValueError("evidence manifest does not match the current integrated SQL")
    if evidence["definition_sha256"] != INTEGRATED_DEFINITION_SHA256:
        raise ValueError("evidence definition digest is not the pinned integrated definition")


# --- internals ---------------------------------------------------------------------------

Conn = psycopg.Connection[Any]

_EMPTY = SchemaObjects()  # no object in any user schema


def _run(conn: psycopg.Connection[Any], *, commit: bool) -> InstallationEvidence:
    if conn.autocommit:
        raise InstallationRefusedError("refusing autocommit: the installation is one transaction")
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise InstallationRefusedError(
            "connection must be idle so the installation is its own transaction "
            f"(status {conn.info.transaction_status.name})"
        )
    manifest = assemble()  # missing/changed base or tail raises here, before any SQL runs
    try:
        evidence = _install_in_transaction(conn, manifest, commit=commit)
    except BaseException:
        conn.rollback()
        raise
    if commit:
        conn.commit()
    else:
        conn.rollback()
    return evidence


def _install_in_transaction(
    conn: psycopg.Connection[Any], manifest: InstallationManifest, *, commit: bool
) -> InstallationEvidence:
    # READ COMMITTED: each statement takes a fresh snapshot, so the emptiness check after the
    # lock wait sees a concurrent installer's commit (a REPEATABLE READ snapshot would not).
    conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
    conn.execute("SELECT set_config('search_path', %s, true)", (SAFE_SEARCH_PATH,))
    facts = _preflight(conn)
    _execute(conn, manifest.base_statements)
    missing_after_base = missing_later_guards(conn)
    interface_after_base = catalog_interface(conn)
    _execute(conn, manifest.tail_statements)
    interface_after_tail = catalog_interface(conn)
    report = _verify(conn, manifest)
    if not report.complete:
        raise InstallationFailedError(
            "post-install verification failed; rolled back: " + "; ".join(report.problems)
        )
    refuse_incomplete_installation(conn)  # FUND01.1's fail-closed probe, called explicitly
    missing_after_tail = missing_later_guards(conn)  # () here; recorded as measured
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


def _preflight(conn: psycopg.Connection[Any]) -> PreflightFacts:
    row = conn.execute(
        "SELECT current_database(), current_user, current_setting('server_version'),"
        " current_setting('server_version_num')::int, now()::text,"
        " pg_encoding_to_char(d.encoding), r.rolsuper, r.rolbypassrls,"
        " has_database_privilege(current_database(), 'CREATE'),"
        " (SELECT count(*) FROM pg_default_acl)"
        " FROM pg_database d, pg_roles r"
        " WHERE d.datname = current_database() AND r.rolname = current_user"
    ).fetchone()
    assert row is not None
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
        other_objects=tuple(r[0] for r in conn.execute(_OTHER_OBJECTS).fetchall()),
    )
    problems = preflight_problems(facts)
    if problems:
        raise InstallationRefusedError("; ".join(problems))
    return facts


# Objects FUND01.1's catalog_objects does not inventory, so a marker cannot hide in them.
# (Row types of tables/views and array types come with their relation and are not listed.)
_OTHER_OBJECTS = """
SELECT 'relation:'||n.nspname||'.'||c.relname FROM pg_class c
  JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE c.relkind IN ('S','c','f')
    AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname<>'information_schema'
UNION ALL SELECT 'type:'||n.nspname||'.'||t.typname FROM pg_type t
  JOIN pg_namespace n ON n.oid=t.typnamespace
  WHERE t.typtype IN ('b','e','r','m') AND t.typelem=0
    AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname<>'information_schema'
UNION ALL SELECT 'extension:'||extname FROM pg_extension WHERE extname<>'plpgsql'
UNION ALL SELECT 'event_trigger:'||evtname FROM pg_event_trigger
"""


def _unreadable_schemas(conn: Conn) -> list[str]:
    return [
        schema
        for schema in SCHEMAS
        if conn.execute(
            "SELECT n.oid IS NOT NULL AND NOT has_schema_privilege(n.oid, 'USAGE')"
            " FROM (SELECT 1) one LEFT JOIN pg_namespace n ON n.nspname = %s",
            (schema,),
        ).fetchone()
        == (True,)
    ]


def _execute(conn: psycopg.Connection[Any], statements: tuple[Statement, ...]) -> None:
    with conn.cursor() as cur:
        for statement in statements:
            try:
                cur.execute(statement.text.encode("utf-8"))
            except psycopg.Error as exc:
                raise InstallationFailedError(
                    f"statement {statement.ordinal} (line {statement.start_line}) failed; "
                    f"rolled back: {exc}"
                ) from exc


def _verify(conn: psycopg.Connection[Any], manifest: InstallationManifest) -> InstallationReport:
    problems: list[str] = []
    major = conn.info.server_version // 10000
    if major != INTEGRATED.postgres_major:
        problems.append(f"PostgreSQL {major} is not {INTEGRATED.postgres_major}")
    with safe_search_path(conn):
        # Objects in other schemas are not inventoried here; an additive schema that alters J1
        # (FUND02.1's D201) is verified by its own installer (ADR-005).
        objects = _within_j1_schemas(catalog_objects(conn))
        declared = declared_objects(manifest.statements)
        if objects != declared:
            problems.append(_object_difference(declared, objects))
        missing = missing_later_guards(conn)
        if missing:
            names = ", ".join(f"{g.kind}:{g.name}" for g in missing)
            problems.append(f"later guards missing: {names}")
        if not set(SCHEMAS) <= objects.schemas:
            return InstallationReport("", (*problems, "J1 schemas are not installed"))
        problems += _function_body_problems(conn, manifest)
        problems += _typed_guard_problems(conn, objects)
        problems += _catalog_row_problems(conn, manifest, objects)
        definition = installed_definition(conn)
        problems += _privilege_problems(conn, definition)
    digest = definition_digest(definition)
    if digest != INTEGRATED_DEFINITION_SHA256:
        problems.append(f"definition digest {digest} is not the pinned integrated definition")
    return InstallationReport(digest, tuple(problems))


def _within_j1_schemas(objects: SchemaObjects) -> SchemaObjects:
    def keep(name: str) -> bool:
        return name.split(".", 1)[0] in SCHEMAS

    return SchemaObjects(
        **{
            kind: frozenset(n for n in getattr(objects, kind) if keep(n))
            for kind in SchemaObjects.__dataclass_fields__
        }
    )


def _object_difference(declared: SchemaObjects, found: SchemaObjects) -> str:
    parts = []
    for kind in declared.__dataclass_fields__:
        want, have = getattr(declared, kind), getattr(found, kind)
        if want != have:
            parts.append(f"{kind} missing={sorted(want - have)} extra={sorted(have - want)}")
    return "catalog objects differ from the declared SQL: " + "; ".join(parts)


def _function_body_problems(conn: Conn, manifest: InstallationManifest) -> list[str]:
    declared = declared_function_bodies(manifest.statements)
    installed = installed_function_bodies(conn)
    return [
        f"function {name} is not its final declared definition"
        for name, body in sorted(declared.items())
        if installed.get(name) != body
    ]


def _typed_guard_problems(conn: Conn, objects: SchemaObjects) -> list[str]:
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
    conn: Conn, manifest: InstallationManifest, objects: SchemaObjects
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


def _privilege_problems(conn: psycopg.Connection[Any], definition: dict[str, str]) -> list[str]:
    problems = [
        f"runtime privilege {privilege} on {kind} {name} granted to {grantee}"
        for kind, name, grantee, privilege in non_owner_privileges(definition)
        if (kind, grantee, privilege) != ALLOWED_NON_OWNER_PRIVILEGE
    ]
    owners = conn.execute(
        "SELECT DISTINCT r FROM (SELECT nspowner AS r FROM pg_namespace WHERE nspname = ANY(%(s)s)"
        " UNION SELECT relowner FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
        "  WHERE n.nspname = ANY(%(s)s)"
        " UNION SELECT proowner FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace"
        "  WHERE n.nspname = ANY(%(s)s)"
        " UNION SELECT typowner FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace"
        "  WHERE n.nspname = ANY(%(s)s)) o",
        {"s": list(SCHEMAS)},
    ).fetchall()
    if len(owners) != 1:
        problems.append(f"installed objects have {len(owners)} owners, expected one migration role")
    (default_acls,) = conn.execute("SELECT count(*) FROM pg_default_acl").fetchone() or (0,)
    if default_acls:
        problems.append(f"{default_acls} default privilege entries exist")
    return problems


def _interface_changes(before: dict[str, str], after: dict[str, str]) -> dict[str, tuple[str, ...]]:
    return {
        "added": tuple(sorted(after.keys() - before.keys())),
        "changed": tuple(sorted(k for k in before.keys() & after.keys() if before[k] != after[k])),
        "removed": tuple(sorted(before.keys() - after.keys())),
    }
