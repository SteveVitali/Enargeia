"""Install and verify the policy-registry schema on the exact row-security installation (ADR-219).

``install_policy_registry(conn, binding)`` is a migration/test entrypoint (``run_migration``: one
READ COMMITTED transaction on an idle, non-autocommit connection, under ``MIGRATION_LOCK_KEY``):

1. the pinned packaged SQL (``POLICY_REGISTRY_SQL``) is loaded and verified before any SQL runs;
2. it refuses unless the caller is the non-superuser, non-BYPASSRLS owner of the core schemas, no
   ``policy_registry`` schema exists yet and ``require_row_security`` passes (the exact AM-02
   installation, which composes the isolation, storage and core verifiers);
3. it executes the pinned statements, then ``declared_policies(binding)`` (the validated writer's
   tenantless SELECT and INSERT policies), verifies with ``verify_policy_registry`` and commits
   only when complete. There is no uninstall.

``verify_policy_registry`` is read-only: the row-security verifier still passes (the new schema
changes no core object, byte or digest), the schema's definition snapshot equals the pinned
``POLICY_REGISTRY_DEFINITION_DIGEST`` with the writer's name normalized, nothing but the owner
holds a privilege in it, every trigger fires and no undeclared property is set. Nothing here
grants a privilege, creates a role or starts a writer (F-018, D-OPS02-1): the writer's grants
belong to the first operational writer. Fixture verification is not deployment qualification.
"""

from __future__ import annotations

from typing import Final

from psycopg import sql

from engine.database import migration
from engine.database.definition import definition_digest, installed_definition, safe_search_path
from engine.database.hygiene import (
    disabled_trigger_problems,
    privilege_problems,
    undeclared_property_problems,
)
from engine.database.isolation import RoleBinding
from engine.database.migration import (
    Connection,
    InstallationReport,
    MigrationError,
    SqlStep,
    one_row,
    run_migration,
    take_migration_lock,
)
from engine.database.pinned_sql import SqlPin, packaged_bytes, verify_pinned_sql
from engine.database.row_security import (
    WRITER_FUNCTION,
    RowSecurityVerificationError,
    require_row_security,
    verify_row_security,
)
from engine.database.sql_script import Statement

SCHEMA: Final = "policy_registry"
JOURNAL: Final = "policy_registry.registry_write"
POLICY_REGISTRY_SQL: Final = SqlPin(
    sha256="3e9f0766c5f36594c3b295248cadadc1f765ba6734af966af54e3ed64fe47e68",
    byte_length=3597,
    line_count=57,
    statement_count=11,
    sequence_sha256="ba23da2f1358798503d0317c1915b2158fc18d36ebc58895dccd714e2cd9a0cc",
)
# SHA-256 of the installed definition snapshot of the schema (``definition_digest``) with the
# bound writer's role name replaced by ``{writer}`` (PostgreSQL 18 deparse; ADR-219).
POLICY_REGISTRY_DEFINITION_DIGEST: Final = (
    "55ee09e1f1519b3a15e092dbbe3fe5953492d5ed5b2c14736840fdf24dffbe4e"
)
TENANT_CONTEXT: Final = "nullif(current_setting('app.tenant_id', true), '')"
_CORE_SCHEMAS: Final = ("g2_contract", "j1_contract")


class PolicyRegistryRefusedError(MigrationError, RuntimeError):
    """The target is not the exact row-security installation, or the schema exists already."""


class PolicyRegistryFailedError(MigrationError, RuntimeError):
    """A statement or the post-installation verification failed (rolled back)."""


class PolicyRegistryVerificationError(MigrationError, RuntimeError):
    def __init__(self, problems: tuple[str, ...]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def declared_policies(binding: RoleBinding) -> tuple[str, ...]:
    """The validated writer's two journal policies: read and append, outside a tenant context
    (every journal row is tenantless). No policy permits UPDATE or DELETE."""
    writer = sql.Identifier(binding.role(WRITER_FUNCTION)).as_string(None)
    return (
        f"CREATE POLICY registry_write_writer_select ON {JOURNAL} AS PERMISSIVE FOR SELECT"
        f" TO {writer} USING ({TENANT_CONTEXT} IS NULL)",
        f"CREATE POLICY registry_write_writer_insert ON {JOURNAL} AS PERMISSIVE FOR INSERT"
        f" TO {writer} WITH CHECK ({TENANT_CONTEXT} IS NULL)",
    )


def load_statements() -> tuple[Statement, ...]:
    """The pinned packaged statements (``PolicyRegistryFailedError`` if the bytes changed)."""
    data = packaged_bytes("engine.database.policy_registry", "sql/policy_registry.sql")
    return verify_pinned_sql(
        data, POLICY_REGISTRY_SQL, label="policy_registry.sql", error=PolicyRegistryFailedError
    )


def install_policy_registry(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Install, verify and COMMIT the schema, or roll back and raise."""
    return run_migration(
        conn,
        load_statements,
        lambda statements: _apply(conn, binding, statements),
        commit=True,
        refused=PolicyRegistryRefusedError,
        connection_refusal="needs an idle, non-autocommit connection (one transaction)",
    )


def verify_policy_registry(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Read-only proof of the exact policy-registry installation (run as the migration owner)."""
    with conn.transaction():
        take_migration_lock(conn)
        lower = verify_row_security(conn, binding)
        problems = [f"row security: {p}" for p in lower.problems]
        with safe_search_path(conn):
            if not _owns(conn, _CORE_SCHEMAS):
                return InstallationReport("", (*problems, "the schema owner verifies it"))
            definition = installed_definition(conn, [SCHEMA])
            if not definition:
                return InstallationReport("", (*problems, f"schema {SCHEMA} is not installed"))
            if not _owns(conn, (SCHEMA,)):
                problems.append(f"schema {SCHEMA} is not owned by the core schemas' owner")
            problems += disabled_trigger_problems(conn, [SCHEMA])
            problems += undeclared_property_problems(conn, [SCHEMA])
            # No runtime privilege, one non-SUPERUSER/BYPASSRLS owner without members, no default
            # privileges. (The journal's array type keeps PostgreSQL's default PUBLIC USAGE: an
            # array follows its element, whose PUBLIC USAGE the SQL revokes; the pinned digest
            # covers every ACL entry.)
            problems += privilege_problems(
                conn, definition, [SCHEMA],
                owners_problem=f"{SCHEMA} objects have {{count}} owners, not one",
                check_owner_role=True,
            )  # fmt: skip
    digest = definition_digest(normalized_definition(definition, binding))
    if digest != POLICY_REGISTRY_DEFINITION_DIGEST:
        problems.append(
            f"{SCHEMA} definition digest {digest} is not the pinned"
            f" {POLICY_REGISTRY_DEFINITION_DIGEST}"
        )
    return InstallationReport(digest, tuple(problems))


def require_policy_registry(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """``verify_policy_registry`` that raises ``PolicyRegistryVerificationError``. It proves
    structure only: no grant, writer authority or deployment qualification follows."""
    report = verify_policy_registry(conn, binding)
    if not report.complete:
        raise PolicyRegistryVerificationError(report.problems)
    return report


def normalized_definition(definition: dict[str, str], binding: RoleBinding) -> dict[str, str]:
    """The snapshot with the bound writer's role name replaced by ``{writer}``."""
    writer = binding.role(WRITER_FUNCTION)
    return {
        k.replace(writer, "{writer}"): v.replace(writer, "{writer}") for k, v in definition.items()
    }


def _apply(
    conn: Connection, binding: RoleBinding, statements: tuple[Statement, ...]
) -> InstallationReport:
    with safe_search_path(conn):
        _refuse_unsafe_target(conn, binding)
        steps = [SqlStep(f"policy_registry {s.ordinal}", s.text) for s in statements]
        steps += [SqlStep(f"policy {i}", text) for i, text in enumerate(declared_policies(binding))]
        migration.execute_statements(conn, steps, PolicyRegistryFailedError)
    report = verify_policy_registry(conn, binding)
    if not report.complete:
        raise PolicyRegistryFailedError(
            "post-installation verification failed; rolled back: " + "; ".join(report.problems)
        )
    return report


def _refuse_unsafe_target(conn: Connection, binding: RoleBinding) -> None:
    superuser, bypass = one_row(
        conn,
        "SELECT current_setting('is_superuser') = 'on', rolbypassrls FROM pg_roles"
        " WHERE rolname = current_user",
    )
    if superuser or bypass or not _owns(conn, _CORE_SCHEMAS):
        raise PolicyRegistryRefusedError("run as the non-superuser, non-BYPASSRLS schema owner")
    (present,) = one_row(conn, "SELECT to_regnamespace(%s) IS NOT NULL", (SCHEMA,))
    if present:
        raise PolicyRegistryRefusedError(f"schema {SCHEMA} already exists")
    try:
        require_row_security(conn, binding)
    except RowSecurityVerificationError as exc:
        raise PolicyRegistryRefusedError(
            "the exact row-security installation is required first: " + str(exc)
        ) from exc


def _owns(conn: Connection, schemas: tuple[str, ...]) -> bool:
    (owned,) = one_row(
        conn,
        "SELECT count(*) = %(n)s AND bool_and(nspowner = current_user::regrole::oid)"
        " FROM pg_namespace WHERE nspname = ANY(%(s)s)",
        {"s": list(schemas), "n": len(schemas)},
    )
    return bool(owned)


__all__ = [
    "JOURNAL",
    "POLICY_REGISTRY_DEFINITION_DIGEST",
    "POLICY_REGISTRY_SQL",
    "SCHEMA",
    "PolicyRegistryFailedError",
    "PolicyRegistryRefusedError",
    "PolicyRegistryVerificationError",
    "declared_policies",
    "install_policy_registry",
    "load_statements",
    "normalized_definition",
    "require_policy_registry",
    "verify_policy_registry",
]
