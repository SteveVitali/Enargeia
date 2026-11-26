"""The additive platform + engine storage schema: one atomic transaction after J1, verified.

``install(conn)`` and ``dry_run(conn)`` are migration/test entrypoints, not runtime APIs. Both:

1. load and verify both packaged successor artifacts (``load_storage_artifacts``) before
   touching the database, so a missing, changed or reordered artifact is refused up front;
2. open one READ COMMITTED transaction on an idle, non-autocommit connection, take the
   singleton migration lock (one lock for every schema migration) and refuse an incompatible
   target: not PostgreSQL 18; not exactly the complete integrated J1 installation (the core
   contract's ``verify_installation``); a superuser, BYPASSRLS or non-J1-owner role; default
   privileges; PostGIS missing, outside ``public``, unusable or not the supported 3.6 minor; any
   other extension; or any object outside J1 that no extension owns (a prior, partial or marker
   installation of this schema included);
3. execute the overlay, then D201, every statement in original order (``check_function_bodies``
   would be off only for a declared ``DEFERRED_BODY_CHECKS`` statement; none since AM-01, so every
   body is checked), then the declared D201 handle registration row;
4. verify the result (``verify_installation``: J1 unchanged except the declared delta, declared
   objects, final function bodies, compiled bodies, pinned definition digest, no runtime grants,
   one owner, PostGIS);
5. ``install`` commits only when every check passed; ``dry_run`` always rolls back and confirms
   that exactly the complete J1 installation remains. Any failure rolls everything back.

Nothing is granted: every new table stays unreachable to any runtime role, and installation
admits no source, query, publication, delivery or control operation. Passing these checks
proves a fixture-level installation in an isolated PostgreSQL 18 + PostGIS 3.6; it is not
deployment qualification (OPS04, HUMAN-H101). As in ADR-003 there is no post-commit uninstall:
"rollback" is the transactional rollback of an unfinished or rehearsed installation (ADR-005).
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass
from typing import Any

import psycopg

from engine.database import migration
from engine.database.catalog_inventory import (
    SchemaObjects,
    catalog_objects,
    declared_objects,
    missing_completeness_guards,
    object_difference,
    objects_within,
)
from engine.database.core_contract import INTEGRATED, INTEGRATED_DEFINITION_SHA256, assemble
from engine.database.core_contract import SCHEMAS as J1_SCHEMAS
from engine.database.core_contract import (
    verify_installation as verify_j1_installation,
)
from engine.database.definition import (
    SAFE_SEARCH_PATH,
    definition_digest,
    function_body_problems,
    installed_definition,
    safe_search_path,
    unreadable_schemas,
)
from engine.database.hygiene import (
    disabled_trigger_problems,
    foreign_objects,
    privilege_problems,
    undeclared_property_problems,
)
from engine.database.migration import (
    MIGRATION_LOCK_KEY,
    Connection,
    InstallationEvidenceError,
    InstallationReport,
    MigrationError,
    SqlStep,
    numbered_steps,
    one_row,
    run_migration,
    take_migration_lock,
)
from engine.database.sql_script import Statement

from .artifacts import (
    D201_HANDLE_REGISTRATION,
    DEFERRED_BODY_CHECKS,
    NEW_SCHEMAS,
    POSTGIS_EXTENSION,
    POSTGIS_SCHEMA,
    POSTGIS_SUPPORTED_MINOR,
    StorageArtifact,
    deferred_body_check,
    load_storage_artifacts,
)
from .definition import (
    CORE_CONTRACT_CHANGES,
    D201_SEARCH_PATH,
    OVERLAY_SEARCH_PATH,
    STORAGE_DEFINITION_SHA256,
    core_contract_change_problems,
)

_SEARCH_PATHS = {"platform_overlay": OVERLAY_SEARCH_PATH, "d201_schema": D201_SEARCH_PATH}
_ALLOWED_EXTENSIONS = ("plpgsql", POSTGIS_EXTENSION)
_ALL_SCHEMAS = (*J1_SCHEMAS, *NEW_SCHEMAS)


class StorageInstallationRefusedError(MigrationError, RuntimeError):
    """The target is incompatible, lacks the exact J1 installation or is not clean."""


class StorageInstallationFailedError(MigrationError, RuntimeError):
    """A statement or a post-install check failed; the whole installation was rolled back."""


class StorageVerificationError(MigrationError, RuntimeError):
    """The connected database is not exactly the complete storage-schema installation."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__("not the complete storage-schema installation: " + "; ".join(problems))


@dataclass(frozen=True, slots=True)
class StorageEvidence:
    """What an installation run did and proved. Store ``to_json()`` with the release record."""

    artifacts: tuple[dict[str, str | int], ...]
    j1_definition_sha256: str  # the exact prerequisite J1 core-contract installation
    j1_source_sha256: str
    catalog_registration: dict[str, str | bool]
    deferred_body_checks: tuple[dict[str, str | int], ...]
    j1_delta_keys: tuple[str, ...]
    committed: bool
    database: str
    migration_role: str
    server_version: str
    server_version_num: int
    postgis_version: str
    transaction_started_at: str  # PostgreSQL now() of the installation transaction
    migration_lock_key: int
    definition_sha256: str
    layer: str = (
        "fixture-verified (isolated PostgreSQL 18 + PostGIS 3.6; not deployment qualification)"
    )

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, indent=2)


@dataclass(frozen=True, slots=True)
class StoragePreflightFacts:
    """What the installer reads about the target before executing anything."""

    database: str
    role: str
    server_version: str
    server_version_num: int
    transaction_started_at: str
    superuser: bool
    bypass_rls: bool
    owns_j1: bool
    # Roles that can act as the owner (INHERIT or SET membership). ADMIN-only membership, which
    # PostgreSQL 16+ gives a CREATEROLE creator, grants no access by itself and is not counted.
    owner_members: int
    default_acl_entries: int
    j1_problems: tuple[str, ...]
    j1_definition_sha256: str  # measured by the core contract's verifier before any SQL ran
    postgis_version: str | None
    postgis_schema: str | None
    postgis_usable: bool
    foreign_objects: tuple[str, ...] = ()  # outside J1 and not owned by an extension
    other_extensions: tuple[str, ...] = ()


def install(conn: Connection) -> StorageEvidence:
    """Install, verify and COMMIT the overlay + D201 storage schema, or roll back and raise."""
    return _run_installation(conn, commit=True)


def dry_run(conn: Connection) -> StorageEvidence:
    """Install and verify in a transaction that is always rolled back (migration rehearsal)."""
    evidence = _run_installation(conn, commit=False)  # already rolled back
    try:
        # Under the migration lock, so a concurrent installer cannot commit between the checks.
        take_migration_lock(conn)
        leftover = objects_within(catalog_objects(conn), NEW_SCHEMAS)
        j1 = verify_j1_installation(conn)
    finally:
        conn.rollback()
    if leftover != SchemaObjects() or not j1.complete:
        raise StorageInstallationFailedError(
            f"rollback did not restore exactly the J1 installation: {leftover} {j1.problems}"
        )
    return evidence


def verify_installation(conn: Connection) -> InstallationReport:
    """Read-only check that the database holds exactly the complete storage installation.

    Runs in a savepoint inside the caller's open transaction, or in its own short transaction
    otherwise, so a failing read never aborts the caller's transaction. Run it as the migration
    owner: a role that cannot read the schemas gets a report naming that problem.
    """
    artifacts = load_storage_artifacts()
    with conn.transaction():
        unreadable = unreadable_schemas(conn, _ALL_SCHEMAS)
        if unreadable:
            return InstallationReport(
                "", (f"role cannot read schemas {unreadable}; verify as the migration owner",)
            )
        return _verify(conn, artifacts)


def require_complete_installation(conn: Connection) -> InstallationReport:
    """``verify_installation`` that raises ``StorageVerificationError`` on any problem.

    Consumers of the platform/engine storage schema call this before relying on it (it also
    proves the J1 schema). It proves structure only: no admission, current-control readiness,
    writer authority or deployment qualification follows from it.
    """
    report = verify_installation(conn)
    if not report.complete:
        raise StorageVerificationError(report.problems)
    return report


def verify_installation_evidence(evidence: Mapping[str, Any]) -> None:
    """Accept only evidence of a committed complete installation of the current exact bytes.

    Raises ``StorageArtifactIntegrityError`` when a packaged artifact changed and
    ``InstallationEvidenceError`` (a ``ValueError``) when the record is malformed, a rolled-back
    rehearsal or names other bytes or definitions.
    """
    artifacts = load_storage_artifacts()
    try:
        committed = evidence["committed"]
        recorded = [dict(a) for a in evidence["artifacts"]]
        expected = {
            "j1_definition_sha256": INTEGRATED_DEFINITION_SHA256,
            "j1_source_sha256": INTEGRATED.sha256,
            "catalog_registration": asdict(D201_HANDLE_REGISTRATION),
            "deferred_body_checks": [asdict(c) for c in DEFERRED_BODY_CHECKS],
            "j1_delta_keys": sorted(CORE_CONTRACT_CHANGES),
            "definition_sha256": STORAGE_DEFINITION_SHA256,
        }
        found = {key: evidence[key] for key in expected}
    except (KeyError, TypeError) as exc:
        raise InstallationEvidenceError(
            f"malformed storage installation evidence: missing {exc}"
        ) from exc
    if committed is not True:
        raise InstallationEvidenceError(
            "evidence is from a rolled-back rehearsal, not a committed installation"
        )
    if recorded != [a.record() for a in artifacts]:
        raise InstallationEvidenceError(
            "evidence artifacts do not match the current packaged successor SQL"
        )
    for key, value in expected.items():
        normalized = json.loads(json.dumps(found[key]))  # tuples and lists compare equal
        if normalized != json.loads(json.dumps(value)):
            raise InstallationEvidenceError(
                f"evidence {key} does not match the current installation definition"
            )
    try:
        version_num, postgis = evidence["server_version_num"], evidence["postgis_version"]
        lock_key = evidence["migration_lock_key"]
    except KeyError as exc:
        raise InstallationEvidenceError(
            f"malformed storage installation evidence: missing {exc}"
        ) from exc
    if not isinstance(version_num, int) or version_num // 10000 != INTEGRATED.postgres_major:
        raise InstallationEvidenceError(
            f"evidence server version {version_num} is not PostgreSQL 18"
        )
    if not str(postgis).startswith(f"{POSTGIS_SUPPORTED_MINOR}."):
        raise InstallationEvidenceError(f"evidence PostGIS {postgis} is not the supported minor")
    if lock_key != MIGRATION_LOCK_KEY:
        raise InstallationEvidenceError(
            "evidence migration lock key is not the singleton migration lock"
        )


# --- internals ---------------------------------------------------------------------------


def _run_installation(conn: Connection, *, commit: bool) -> StorageEvidence:
    """The installation as one migration step (``run_migration``: READ COMMITTED, the lock).

    Both artifacts are loaded and verified before any SQL runs, so changed or missing bytes
    raise first.
    """
    return run_migration(
        conn,
        load_storage_artifacts,
        lambda artifacts: _install_in_transaction(conn, artifacts, commit=commit),
        commit=commit,
        refused=StorageInstallationRefusedError,
    )


def _install_in_transaction(
    conn: Connection, artifacts: tuple[StorageArtifact, ...], *, commit: bool
) -> StorageEvidence:
    _set_search_path(conn, SAFE_SEARCH_PATH)
    facts = _preflight(conn)
    for artifact in artifacts:
        _set_search_path(conn, _SEARCH_PATHS[artifact.identity.name])
        steps = _artifact_steps(artifact)
        migration.execute_statements(conn, steps, StorageInstallationFailedError)
    _set_search_path(conn, SAFE_SEARCH_PATH)
    registration = SqlStep("D201 handle registration", D201_HANDLE_REGISTRATION.insert_statement())
    migration.execute_statements(conn, (registration,), StorageInstallationFailedError)
    report = _verify(conn, artifacts)
    if not report.complete:
        raise StorageInstallationFailedError(
            "post-install verification failed; rolled back: " + "; ".join(report.problems)
        )
    return StorageEvidence(
        artifacts=tuple(a.record() for a in artifacts),
        j1_definition_sha256=facts.j1_definition_sha256,
        j1_source_sha256=INTEGRATED.sha256,
        catalog_registration=asdict(D201_HANDLE_REGISTRATION),
        deferred_body_checks=tuple(asdict(c) for c in DEFERRED_BODY_CHECKS),
        j1_delta_keys=tuple(sorted(CORE_CONTRACT_CHANGES)),
        committed=commit,
        database=facts.database,
        migration_role=facts.role,
        server_version=facts.server_version,
        server_version_num=facts.server_version_num,
        postgis_version=facts.postgis_version or "",
        transaction_started_at=facts.transaction_started_at,
        migration_lock_key=MIGRATION_LOCK_KEY,
        definition_sha256=report.definition_sha256,
    )


def preflight_problems(facts: StoragePreflightFacts) -> list[str]:
    """Every reason the target cannot take the installation (empty = compatible)."""
    problems = []
    if facts.server_version_num // 10000 != INTEGRATED.postgres_major:
        problems.append(
            f"PostgreSQL {facts.server_version} is not major {INTEGRATED.postgres_major}"
        )
    if facts.superuser or facts.bypass_rls:
        problems.append(f"migration role {facts.role} must be NOSUPERUSER NOBYPASSRLS")
    if not facts.owns_j1:
        problems.append(f"migration role {facts.role} does not own the J1 installation")
    if facts.owner_members:
        problems.append(
            f"{facts.owner_members} roles are members of the owner role {facts.role} with INHERIT "
            "or SET and would act with owner access on every installed table"
        )
    if facts.j1_problems:
        problems.append(
            "the complete integrated J1 installation (core contract) is required first: "
            + "; ".join(facts.j1_problems)
        )
    if facts.default_acl_entries:
        problems.append(
            f"{facts.default_acl_entries} default privilege entries would grant on installed "
            "objects"
        )
    if facts.postgis_version is None:
        problems.append(
            "PostGIS is a prerequisite: an administrator must CREATE EXTENSION postgis "
            f"(schema {POSTGIS_SCHEMA}) first"
        )
    else:
        if facts.postgis_schema != POSTGIS_SCHEMA:
            problems.append(f"PostGIS is in schema {facts.postgis_schema}, not {POSTGIS_SCHEMA}")
        if not facts.postgis_version.startswith(f"{POSTGIS_SUPPORTED_MINOR}."):
            problems.append(
                f"PostGIS {facts.postgis_version} is not the supported {POSTGIS_SUPPORTED_MINOR}"
            )
        if not facts.postgis_usable:
            problems.append(f"migration role {facts.role} cannot use the PostGIS geometry type")
    if facts.other_extensions:
        problems.append(f"unsupported extensions present: {list(facts.other_extensions)}")
    if facts.foreign_objects:
        problems.append(
            "database holds objects outside J1 that no extension owns (prior, partial or "
            f"marker objects): {list(facts.foreign_objects)}"
        )
    return problems


def _preflight(conn: Connection) -> StoragePreflightFacts:
    row = one_row(
        conn,
        "SELECT current_database(), current_user, current_setting('server_version'),"
        " current_setting('server_version_num')::int, now()::text, r.rolsuper, r.rolbypassrls,"
        " (SELECT count(*) FROM pg_default_acl),"
        " (SELECT count(*) = 2 AND bool_and(nspowner = r.oid) FROM pg_namespace"
        "   WHERE nspname = ANY(%s)),"
        " (SELECT count(*) FROM pg_auth_members m WHERE m.roleid = r.oid"
        "   AND (m.inherit_option OR m.set_option))"
        " FROM pg_roles r WHERE r.rolname = current_user",
        (list(J1_SCHEMAS),),
    )
    (database, role, version, version_num, started, superuser, bypass, acls, owns_j1, members) = row
    j1 = verify_j1_installation(conn)  # savepoint inside this transaction
    ext = conn.execute(
        "SELECT e.extversion, n.nspname FROM pg_extension e"
        " JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname = %s",
        (POSTGIS_EXTENSION,),
    ).fetchone()
    usable = False
    if ext is not None:
        privileges = conn.execute(
            "SELECT has_schema_privilege(%s, 'USAGE')"
            " AND has_type_privilege(to_regtype(%s), 'USAGE')",
            (ext[1], f"{ext[1]}.geometry"),
        ).fetchone()
        usable = privileges == (True,)
    facts = StoragePreflightFacts(
        database=database,
        role=role,
        server_version=version,
        server_version_num=version_num,
        transaction_started_at=started,
        superuser=superuser,
        bypass_rls=bypass,
        owns_j1=bool(owns_j1),
        owner_members=members,
        default_acl_entries=acls,
        j1_problems=j1.problems,
        j1_definition_sha256=j1.definition_sha256,
        postgis_version=ext[0] if ext else None,
        postgis_schema=ext[1] if ext else None,
        postgis_usable=usable,
        foreign_objects=foreign_objects(conn, J1_SCHEMAS),
        other_extensions=tuple(
            r[0]
            for r in conn.execute(
                "SELECT extname FROM pg_extension WHERE NOT extname = ANY(%s) ORDER BY 1",
                (list(_ALLOWED_EXTENSIONS),),
            ).fetchall()
        ),
    )
    problems = preflight_problems(facts)
    if problems:
        raise StorageInstallationRefusedError("; ".join(problems))
    return facts


def _set_search_path(conn: Connection, path: str) -> None:
    conn.execute("SELECT set_config('search_path', %s, true)", (path,))


def _artifact_steps(artifact: StorageArtifact) -> Iterator[SqlStep]:
    """The artifact's statements in order; a declared deferred body is created with
    ``check_function_bodies`` off for exactly that statement."""
    name = artifact.identity.name
    labelled = numbered_steps(artifact.statements, f"{name} ")
    for step, statement in zip(labelled, artifact.statements, strict=True):
        deferred = deferred_body_check(name, statement)
        if deferred is not None:
            yield SqlStep(step.label, "SELECT set_config('check_function_bodies', 'off', true)")
        yield step
        if deferred is not None:
            yield SqlStep(step.label, "SELECT set_config('check_function_bodies', 'on', true)")


def _verify(conn: Connection, artifacts: tuple[StorageArtifact, ...]) -> InstallationReport:
    problems: list[str] = []
    major = conn.info.server_version // 10000
    if major != INTEGRATED.postgres_major:
        problems.append(f"PostgreSQL {major} is not {INTEGRATED.postgres_major}")
    statements: tuple[Statement, ...] = tuple(s for a in artifacts for s in a.statements)
    with safe_search_path(conn):
        objects = catalog_objects(conn)
        j1_declared = declared_objects(assemble().statements)
        if objects_within(objects, J1_SCHEMAS) != j1_declared:
            problems.append("J1 catalog objects differ from the integrated J1 SQL")
        missing = missing_completeness_guards(conn)
        if missing:
            problems.append("J1 later guards missing: " + ", ".join(g.name for g in missing))
        problems += core_contract_change_problems(installed_definition(conn, J1_SCHEMAS))
        declared = declared_objects(statements)
        found = objects_within(objects, NEW_SCHEMAS)
        if found != declared:
            problems.append(object_difference(declared, found, subject="storage catalog objects"))
        if not set(NEW_SCHEMAS) <= found.schemas:
            return InstallationReport("", (*problems, "storage schemas are not installed"))
        problems += function_body_problems(conn, statements, NEW_SCHEMAS, report_undeclared=True)
        problems += _compile_problems(conn)
        definition = installed_definition(conn, NEW_SCHEMAS)
        problems += privilege_problems(
            conn,
            definition,
            _ALL_SCHEMAS,
            owners_problem="J1 and storage objects have {count} owners, expected one",
            check_owner_role=True,
        )
        problems += disabled_trigger_problems(conn, _ALL_SCHEMAS)
        problems += undeclared_property_problems(conn, _ALL_SCHEMAS)
        problems += _postgis_problems(conn)
    digest = definition_digest(definition)
    if digest != STORAGE_DEFINITION_SHA256:
        problems.append(f"definition digest {digest} is not the pinned storage definition")
    return InstallationReport(digest, tuple(problems))


def _compile_problems(conn: Connection) -> list[str]:
    """Compile every PL/pgSQL body; exactly the declared deferred bodies must fail."""
    deferred = {c.function for c in DEFERRED_BODY_CHECKS}
    functions = conn.execute(
        "SELECT p.oid, p.oid::regprocedure::text FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang"
        " WHERE n.nspname = ANY(%s) AND l.lanname='plpgsql' ORDER BY 2",
        (list(NEW_SCHEMAS),),
    ).fetchall()
    problems = []
    for oid, name in functions:
        error = None
        try:
            with conn.transaction():
                conn.execute("SELECT set_config('check_function_bodies', 'on', true)")
                conn.execute("SELECT plpgsql_validator(%s)", (oid,))
        except psycopg.Error as exc:
            error = str(exc).splitlines()[0]
        if name in deferred and error is None:
            problems.append(f"deferred body {name} now compiles; update DEFERRED_BODY_CHECKS")
        elif name not in deferred and error is not None:
            problems.append(f"function {name} does not compile: {error}")
    missing = deferred - {name for _, name in functions}
    problems += [f"deferred body {name} is not installed" for name in sorted(missing)]
    return problems


def _postgis_problems(conn: Connection) -> list[str]:
    row = conn.execute(
        "SELECT e.extversion, n.nspname FROM pg_extension e"
        " JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname = %s",
        (POSTGIS_EXTENSION,),
    ).fetchone()
    if row is None:
        return ["PostGIS is not installed"]
    version, schema = row
    if schema != POSTGIS_SCHEMA or not version.startswith(f"{POSTGIS_SUPPORTED_MINOR}."):
        return [f"PostGIS {version} in schema {schema} is not the supported installation"]
    return []
