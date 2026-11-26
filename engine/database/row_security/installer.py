"""Apply and verify the AM-02 row security on the exact isolated storage installation (ADR-014).

``apply_row_security(conn, binding)`` and ``dry_run(conn, binding)`` are migration/test
entrypoints:

1. one READ COMMITTED transaction on an idle, non-autocommit connection, under the singleton
   ``MIGRATION_LOCK_KEY``;
2. refuse unless the caller is the non-superuser, non-BYPASSRLS owner of the four schemas, no
   AM-02 object exists yet, and ``isolation.require_isolated_installation`` passes (which
   proves the exact AM-01 storage installation, isolated);
3. execute exactly ``declared_objects(binding)`` (131 policies, 18 ALTER TABLE), verify with
   ``verify_row_security`` and commit only if complete; ``dry_run`` always rolls back and
   re-confirms ``require_isolated_installation``. There is no post-commit uninstall (B8).

``verify_row_security`` is read-only (its changes happen in a rolled-back savepoint) and
composes the isolation verifier instead of forking it:

(a) in a rolled-back savepoint it drops exactly the AM-02 policies, un-forces and disables RLS on
    the nine ``engine_p2`` tables and requires ``verify_isolation`` complete (types and PUBLIC
    USAGE, CONNECT/TEMP, roles, no runtime privilege, the exact storage definition); it then
    re-executes the declared statements there to obtain PostgreSQL's own deparse of them;
(b) the live policy rows of the four schemas equal that pre-state plus exactly the AM-02 rows;
(c) RLS flags differ from the pre-state only on the nine engine tables;
(d) no type in the four schemas has PUBLIC USAGE (new types/functions fail (a));
(e) no bound runtime role and not the schema owner is SUPERUSER or BYPASSRLS;
(f) the AM-02 rows match the pinned ``ROW_SECURITY_POLICY_DIGEST`` (writer name normalized).

It takes ``MIGRATION_LOCK_KEY`` (held until the enclosing transaction ends) and its savepoint's
DROP POLICY / ALTER TABLE statements take ACCESS EXCLUSIVE locks on every amended table until that
savepoint is rolled back: it is a migration-owner tool, never a runtime health check. It also
refuses a default ``app.*`` setting for every role or for the owner (a default tenant context
would silently move "no context" into a tenant scope; ADR-015). Nothing here grants a privilege
or creates a role, type, function or trigger; the writer's table grants belong to the first
writer of each table (D-AMEND01-2).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import psycopg

from engine.database import migration
from engine.database.definition import safe_search_path
from engine.database.isolation import (
    RUNTIME_FUNCTIONS,
    IsolationVerificationError,
    RoleBinding,
    require_isolated_installation,
    verify_isolation,
)
from engine.database.migration import (
    Connection,
    InstallationReport,
    MigrationError,
    SqlStep,
    run_migration,
    take_migration_lock,
)

from .policies import (
    AMENDED_SCHEMAS,
    ENGINE_RLS_TABLES,
    declared_objects,
    policy_keys,
    removal_statements,
)

# SHA-256 over the sorted canonical JSON of the 131 AM-02 pg_policies rows as PostgreSQL 18
# deparses them, roles normalized through the binding (ADR-014).
ROW_SECURITY_POLICY_DIGEST = "5c9b693195a567f334b9a8ab4056182ee8c1d11a08fafdc7c97e90f1d58fa9aa"


class RowSecurityRefusedError(MigrationError, RuntimeError):
    """The target, caller or connection is not acceptable; nothing was changed."""


class RowSecurityFailedError(MigrationError, RuntimeError):
    """A statement or the post-apply verification failed; everything was rolled back."""


class RowSecurityVerificationError(MigrationError, RuntimeError):
    """The connected database is not exactly the AM-02 amended installation."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__("not the exact AM-02 amended installation: " + "; ".join(problems))


@dataclass(frozen=True, slots=True)
class PolicyRow:
    table: str
    name: str
    permissive: str
    command: str
    roles: tuple[str, ...]
    using: str | None
    check: str | None

    def normalized(self, binding: RoleBinding) -> list[object]:
        by_name = {binding.role(f): f for f in RUNTIME_FUNCTIONS}
        roles = sorted(by_name.get(r, r if r == "public" else f"unbound:{r}") for r in self.roles)
        return [self.table, self.name, self.permissive, self.command, roles, self.using, self.check]


def apply_row_security(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Apply, verify and COMMIT AM-02, or roll back and raise."""
    return _run_amendment(conn, binding, commit=True)


def dry_run(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Apply and verify in a transaction that is always rolled back (migration rehearsal)."""
    report = _run_amendment(conn, binding, commit=False)  # already rolled back
    try:
        take_migration_lock(conn)
        require_isolated_installation(conn, binding)
    except IsolationVerificationError as exc:
        raise RowSecurityFailedError(f"rollback did not restore the pre-state: {exc}") from exc
    finally:
        conn.rollback()
    return report


def verify_row_security(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Read-only proof of the exact AM-02 amended installation (run as the migration owner)."""
    with conn.transaction():
        take_migration_lock(conn)
        with safe_search_path(conn):
            if not _owns_schemas(conn):
                return InstallationReport("", ("verify the amendment as the migration owner",))
            live = _policies(conn)
            live_rls = _rls(conn)
            problems = _attribute_problems(conn, binding) + _public_type_problems(conn)
            try:
                pre = _pre_state(conn, binding)
            except _PreStateUnavailableError as exc:
                return InstallationReport("", (*problems, str(exc)))
        pre_policies, pre_rls = pre.policies, pre.rls
        expected, expected_rls = pre.expected_policies, pre.expected_rls
        problems += [f"pre-amendment state: {p}" for p in pre.isolation.problems]
        problems += _difference("policy", live, expected)
        problems += _difference("RLS flags of", live_rls, expected_rls)
        changed = sorted(t for t in expected_rls if expected_rls[t] != pre_rls.get(t))
        if changed != sorted(ENGINE_RLS_TABLES):
            problems.append(f"the declared statements change RLS flags on {changed}")
        added = sorted(set(expected) - set(pre_policies))
        declared = sorted((p.table, p.name) for p in declared_objects(binding)[0])
        if added != declared or any(pre_policies[k] != expected[k] for k in pre_policies):
            problems.append("the declared statements do not add exactly the AM-02 policies")
        digest = policy_digest([live[k] for k in declared if k in live], binding)
        if digest != ROW_SECURITY_POLICY_DIGEST:
            problems.append(
                f"AM-02 policy digest {digest} is not the pinned {ROW_SECURITY_POLICY_DIGEST}"
            )
    return InstallationReport(digest, tuple(problems))


def require_row_security(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """``verify_row_security`` that raises ``RowSecurityVerificationError``.

    Consumers of an amended database call this instead of ``require_isolated_installation``
    (which, by design, reports the AM-02 policies). It proves structure only: no grant, writer
    authority, current-control readiness or deployment qualification follows from it.
    """
    report = verify_row_security(conn, binding)
    if not report.complete:
        raise RowSecurityVerificationError(report.problems)
    return report


def policy_digest(rows: list[PolicyRow], binding: RoleBinding) -> str:
    payload = sorted(r.normalized(binding) for r in rows)
    text = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- internals ---------------------------------------------------------------------------


def _run_amendment(conn: Connection, binding: RoleBinding, *, commit: bool) -> InstallationReport:
    """The amendment as one migration step (``run_migration``: READ COMMITTED, the lock).

    The declared statements are generated before any SQL runs.
    """
    return run_migration(
        conn,
        lambda: declared_objects(binding)[1],
        lambda statements: _apply(conn, binding, statements),
        commit=commit,
        refused=RowSecurityRefusedError,
        connection_refusal="needs an idle, non-autocommit connection (one transaction)",
    )


def _apply(
    conn: Connection, binding: RoleBinding, statements: tuple[str, ...]
) -> InstallationReport:
    with safe_search_path(conn):
        _refuse_unsafe_target(conn, binding)
        steps = (SqlStep(statement, statement) for statement in statements)
        migration.execute_statements(conn, steps, RowSecurityFailedError)
    report = verify_row_security(conn, binding)
    if not report.complete:
        raise RowSecurityFailedError(
            "post-amendment verification failed; rolled back: " + "; ".join(report.problems)
        )
    return report


def _refuse_unsafe_target(conn: Connection, binding: RoleBinding) -> None:
    row = conn.execute(
        "SELECT current_setting('is_superuser') = 'on', rolbypassrls FROM pg_roles"
        " WHERE rolname = current_user"
    ).fetchone()
    if row is None or row[0] or row[1] or not _owns_schemas(conn):
        raise RowSecurityRefusedError("run as the non-superuser, non-BYPASSRLS schema owner")
    present = _amendment_objects(conn)
    if present:
        raise RowSecurityRefusedError(f"AM-02 objects already exist: {present}")
    try:
        require_isolated_installation(conn, binding)
    except IsolationVerificationError as exc:
        raise RowSecurityRefusedError(
            "the exact AM-01 isolated storage installation is required first: " + str(exc)
        ) from exc


def _owns_schemas(conn: Connection) -> bool:
    row = conn.execute(
        "SELECT count(*) = %(n)s AND bool_and(nspowner = current_user::regrole::oid)"
        " FROM pg_namespace WHERE nspname = ANY(%(s)s)",
        {"s": list(AMENDED_SCHEMAS), "n": len(AMENDED_SCHEMAS)},
    ).fetchone()
    return bool(row and row[0])


def _amendment_objects(conn: Connection) -> list[str]:
    keys = {(p.table, p.name) for p in policy_keys()}
    found = [f"policy {t}.{n}" for t, n in sorted(keys & set(_policies(conn)))]
    found += [f"RLS on {t}" for t, flags in sorted(_rls(conn).items())
              if t in ENGINE_RLS_TABLES and flags != "enabled=False forced=False"]  # fmt: skip
    return found


_POLICIES = """SELECT schemaname||'.'||tablename, policyname, permissive, cmd,
  roles::text[], qual, with_check FROM pg_policies WHERE schemaname = ANY(%s)"""


def _policies(conn: Connection) -> dict[tuple[str, str], PolicyRow]:
    rows = conn.execute(_POLICIES, (list(AMENDED_SCHEMAS),)).fetchall()
    return {
        (t, n): PolicyRow(t, n, perm, cmd, tuple(sorted(roles)), using, check)
        for t, n, perm, cmd, roles, using, check in rows
    }


def _rls(conn: Connection) -> dict[str, str]:
    rows = conn.execute(
        "SELECT n.nspname||'.'||c.relname, c.relrowsecurity, c.relforcerowsecurity"
        " FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace"
        " WHERE c.relkind IN ('r','p') AND n.nspname = ANY(%s)",
        (list(AMENDED_SCHEMAS),),
    ).fetchall()
    return {t: f"enabled={e} forced={f}" for t, e, f in rows}


@dataclass(frozen=True, slots=True)
class _PreState:
    """The pre-amendment state and the declared statements' deparse on it."""

    isolation: InstallationReport  # ``verify_isolation`` of the pre-amendment state
    policies: dict[tuple[str, str], PolicyRow]
    rls: dict[str, str]
    expected_policies: dict[tuple[str, str], PolicyRow]  # after the declared statements
    expected_rls: dict[str, str]


class _PreStateUnavailableError(MigrationError, RuntimeError):
    """The pre-amendment state cannot be read; the message is the verifier's problem."""


def _pre_state(conn: Connection, binding: RoleBinding) -> _PreState:
    """The pre-amendment state and the declared deparse, both read in a rolled-back savepoint.

    Raises ``_PreStateUnavailableError`` when the caller is not the owner or the declared
    statements do not apply.
    """
    holder: list[_PreState] = []
    _, statements = declared_objects(binding)
    try:
        with conn.transaction():
            for statement in removal_statements():
                conn.execute(statement.encode())
            isolation = verify_isolation(conn, binding)
            with safe_search_path(conn):
                pre_policies, pre_rls = _policies(conn), _rls(conn)
                for statement in statements:
                    conn.execute(statement.encode())
                holder.append(
                    _PreState(isolation, pre_policies, pre_rls, _policies(conn), _rls(conn))
                )
            raise psycopg.Rollback()
    except psycopg.errors.InsufficientPrivilege as exc:
        raise _PreStateUnavailableError("verify the amendment as the migration owner") from exc
    except psycopg.Error as exc:
        raise _PreStateUnavailableError(
            f"the declared AM-02 statements do not apply to the pre-amendment state: {exc}"
        ) from exc
    return holder[0]


def _difference(kind: str, live: dict[Any, Any], expected: dict[Any, Any]) -> list[str]:
    problems = [f"extra {kind} {k}" for k in sorted(live.keys() - expected.keys())]
    problems += [f"missing {kind} {k}" for k in sorted(expected.keys() - live.keys())]
    problems += [
        f"changed {kind} {k}: {live[k]} is not {expected[k]}"
        for k in sorted(live.keys() & expected.keys())
        if live[k] != expected[k]
    ]
    return problems


def _attribute_problems(conn: Connection, binding: RoleBinding) -> list[str]:
    rows = conn.execute(
        "SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = ANY(%s)"
        " OR oid = (SELECT nspowner FROM pg_namespace WHERE nspname = 'j1_contract')",
        ([binding.role(f) for f in RUNTIME_FUNCTIONS],),
    ).fetchall()
    problems = [
        f"role {name} is SUPERUSER or BYPASSRLS" for name, sup, bypass in rows if sup or bypass
    ]
    # The isolation verifier checks the bound roles' own settings and the per-database default
    # for every role;
    # a cluster-wide default (ALTER ROLE ALL SET) or an owner default is checked here.
    settings = conn.execute(
        "SELECT CASE WHEN s.setrole = 0 THEN 'every role' ELSE s.setrole::regrole::text END,"
        " CASE WHEN s.setdatabase = 0 THEN 'cluster-wide' ELSE 'this database' END, c"
        " FROM pg_db_role_setting s CROSS JOIN LATERAL unnest(s.setconfig) c"
        " WHERE c LIKE 'app.%%' AND s.setdatabase IN (0, (SELECT oid FROM pg_database"
        "   WHERE datname = current_database()))"
        " AND s.setrole IN (0, (SELECT nspowner FROM pg_namespace WHERE nspname = 'j1_contract'))"
        " ORDER BY 1, 2, 3"
    ).fetchall()
    problems += [f"default {c} for {who} ({where})" for who, where, c in settings]
    return problems


def _public_type_problems(conn: Connection) -> list[str]:
    rows = conn.execute(
        "SELECT t.oid::regtype::text FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace"
        " WHERE n.nspname = ANY(%s) AND has_type_privilege('public', t.oid, 'USAGE') ORDER BY 1",
        (list(AMENDED_SCHEMAS),),
    ).fetchall()
    return [f"PUBLIC can use type {r[0]}" for r in rows]


__all__ = [
    "ROW_SECURITY_POLICY_DIGEST",
    "PolicyRow",
    "RowSecurityFailedError",
    "RowSecurityRefusedError",
    "RowSecurityVerificationError",
    "apply_row_security",
    "dry_run",
    "policy_digest",
    "require_row_security",
    "verify_row_security",
]
