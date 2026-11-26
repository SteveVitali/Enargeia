"""Setup step 4: privilege isolation of the storage installation (G3 section 3, REQ-SEC-0002).

Owned here: the declared per-function runtime roles and their attributes, the PUBLIC-default
revocations (finding F-001), the database CONNECT/TEMP boundary, and the transaction-local
tenant context used by every tenant-serving database call. Grants to fixed serving functions
belong to the owners of those functions; until they land no runtime role has any privilege on
any J1/storage object (AC-DISABLED).

Steps and roles:

* ``administrator_statements`` (run by the actual administrator, like PostGIS; H101/OPS04
  choose LOGIN/authentication): one role per runtime function, NOSUPERUSER NOCREATEDB
  NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS, no memberships, a fixed safe search_path;
* ``apply_isolation`` (migration owner, one transaction under the shared migration lock):
  refuses anything but the exact complete storage installation and correctly declared roles,
  then revokes PUBLIC USAGE on every J1/storage type, domain and row type, revokes PUBLIC
  CONNECT/TEMP on the database and grants CONNECT only to the database-reaching functions
  (never collector, parser or agent sandbox), then verifies;
* ``verify_isolation`` / ``require_isolated_installation``: proves the storage installation is
  exact except for this declared ACL delta (the storage verifier is re-run in a rolled-back
  savepoint with the revoked defaults restored) plus every isolation property.

After ``apply_isolation``, the core-contract and storage verifiers report the changed ACL by
design; consumers of an isolated database call ``require_isolated_installation``.

The writer-only shared/null-tenant path and the ``engine_p2`` tenant RLS (F-003, F-007) are not
created here: operator amendment AM-02 adds them as declared policies in
``engine.database.row_security`` (setup step 5, ADR-014), whose ``require_row_security`` composes
this verifier; on a database with row security ``verify_isolation`` reports those policies by
design. Fixture verification here is not deployment qualification (OPS04, HUMAN-H101).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final

import psycopg
from psycopg import sql
from psycopg.pq import TransactionStatus

from engine.database.definition import safe_search_path
from engine.database.migration import (
    Connection,
    InstallationReport,
    MigrationError,
    one_row,
    run_migration,
)
from engine.database.storage import NEW_SCHEMAS, require_complete_installation
from engine.database.storage import verify_installation as verify_storage
from engine.foundation.fund03 import Decision

ISOLATED_SCHEMAS: Final = ("g2_contract", "j1_contract", *NEW_SCHEMAS)
RUNTIME_FUNCTIONS: Final = (
    "serving_gateway", "collector", "parser", "validated_writer", "policy_controller",
    "billing_notice_worker", "support_operator", "agent_sandbox", "audit_reader",
)  # fmt: skip
# Functions that may open a database session at all. Collector (no production DB), parser (no
# canonical writes) and the agent sandbox (no production keys) never get CONNECT.
DATABASE_FUNCTIONS: Final = frozenset(
    {"serving_gateway", "validated_writer", "policy_controller", "billing_notice_worker",
     "support_operator", "audit_reader"}
)  # fmt: skip
ROLE_ATTRIBUTES: Final = "NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS"
RUNTIME_SEARCH_PATH: Final = "pg_catalog, pg_temp"
TENANT_SETTING: Final = "app.tenant_id"
DECISION_TTL: Final = timedelta(seconds=5)  # a decision is used immediately, never cached
_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class IsolationRefusedError(MigrationError, RuntimeError):
    """The target or role binding is not acceptable; nothing was changed."""


class IsolationVerificationError(MigrationError, RuntimeError):
    """The connected database is not exactly the isolated storage installation."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__("not an isolated storage installation: " + "; ".join(problems))


class TenantContextError(MigrationError, RuntimeError):
    """A pooled connection carried stale tenant context or was not idle; it was discarded."""


class RoleBindingError(MigrationError, ValueError):
    """A role binding does not name exactly every runtime function with distinct safe names."""


@dataclass(frozen=True)
class RoleBinding:
    """The deployment's actual role name for each runtime function (all distinct)."""

    names: Mapping[str, str]

    def __post_init__(self) -> None:
        if set(self.names) != set(RUNTIME_FUNCTIONS):
            raise RoleBindingError("bind exactly every runtime function")
        values = list(self.names.values())
        if len(set(values)) != len(values) or not all(_IDENT.match(v) for v in values):
            raise RoleBindingError("role names must be distinct lower-case identifiers")

    def role(self, function: str) -> str:
        return self.names[function]


def administrator_statements(binding: RoleBinding, database: str) -> list[sql.Composed]:
    """Role creation for the actual administrator (CREATEROLE is never the migration owner's)."""
    out: list[sql.Composed] = []
    for function in RUNTIME_FUNCTIONS:
        role = sql.Identifier(binding.role(function))
        out.append(sql.SQL("CREATE ROLE {} NOLOGIN " + ROLE_ATTRIBUTES).format(role))
        out.append(
            sql.SQL(
                "ALTER ROLE {} IN DATABASE {} SET search_path TO " + RUNTIME_SEARCH_PATH
            ).format(role, sql.Identifier(database))
        )
    return out


def apply_isolation(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Apply and verify the isolation configuration; commit only if every check passes.

    One migration step (``run_migration``) that keeps the connection's isolation level.
    """
    return run_migration(
        conn,
        lambda: None,
        lambda _: _apply(conn, binding),
        commit=True,
        refused=IsolationRefusedError,
        connection_refusal="needs an idle, non-autocommit connection",
        read_committed=False,
    )


def _apply(conn: Connection, binding: RoleBinding) -> InstallationReport:
    row = conn.execute(
        "SELECT current_setting('is_superuser') = 'on' OR rolbypassrls OR"
        " current_user::regrole::oid <> (SELECT nspowner FROM pg_namespace"
        " WHERE nspname = 'j1_contract') FROM pg_roles WHERE rolname = current_user"
    ).fetchone()
    if row is None or row[0] is not False:
        raise IsolationRefusedError("run as the non-superuser schema owner")
    require_complete_installation(conn)
    problems = _role_problems(conn, binding)
    if problems:
        raise IsolationRefusedError("; ".join(problems))
    with safe_search_path(conn):
        for name in _public_usage_types(conn):
            conn.execute(sql.SQL("REVOKE USAGE ON TYPE {} FROM PUBLIC").format(sql.SQL(name)))
        db = sql.Identifier(_database(conn))
        conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(db))
        for function in sorted(DATABASE_FUNCTIONS):
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    db, sql.Identifier(binding.role(function))
                )
            )
    report = verify_isolation(conn, binding)
    if not report.complete:
        raise IsolationVerificationError(report.problems)
    return report


def verify_isolation(conn: Connection, binding: RoleBinding) -> InstallationReport:
    """Read-only (savepoint-rolled-back) proof of the isolated storage installation."""
    with conn.transaction():
        problems = _role_problems(conn, binding)
        with safe_search_path(conn):
            problems += _type_problems(conn)
            problems += _database_problems(conn, binding)
            problems += _runtime_privilege_problems(conn, binding)
            revoked = _revoked_types(conn)
        storage = _storage_report(conn, revoked)
    return InstallationReport(storage.definition_sha256, (*problems, *storage.problems))


def require_isolated_installation(conn: Connection, binding: RoleBinding) -> InstallationReport:
    report = verify_isolation(conn, binding)
    if not report.complete:
        raise IsolationVerificationError(report.problems)
    return report


def _storage_report(conn: Connection, revoked: list[str]) -> InstallationReport:
    """The storage verifier with the revoked PUBLIC type defaults restored, then rolled back."""
    holder: list[InstallationReport] = []
    try:
        with conn.transaction():
            with safe_search_path(conn):
                for name in revoked:
                    conn.execute(sql.SQL("GRANT USAGE ON TYPE {} TO PUBLIC").format(sql.SQL(name)))
            holder.append(verify_storage(conn))
            raise psycopg.Rollback()
    except psycopg.errors.InsufficientPrivilege:
        return InstallationReport("", ("verify isolation as the migration owner",))
    return holder[0]


def _database(conn: Connection) -> str:
    (database,) = one_row(conn, "SELECT current_database()")
    return str(database)


_TYPES = """SELECT t.oid::regtype::text FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
 WHERE n.nspname = ANY(%(s)s)
   AND NOT (t.typelem <> 0 AND t.typsubscript = 'array_subscript_handler'::regproc)
"""


def _public_usage_types(conn: Connection) -> list[str]:
    rows = conn.execute(
        _TYPES + " AND EXISTS (SELECT 1 FROM aclexplode(coalesce(t.typacl,"
        " acldefault('T', t.typowner))) a WHERE a.grantee = 0) ORDER BY 1",
        {"s": list(ISOLATED_SCHEMAS)},
    ).fetchall()
    return [r[0] for r in rows]


def _revoked_types(conn: Connection) -> list[str]:
    rows = conn.execute(_TYPES + " ORDER BY 1", {"s": list(ISOLATED_SCHEMAS)}).fetchall()
    return [r[0] for r in rows]


def _type_problems(conn: Connection) -> list[str]:
    """No PUBLIC USAGE on any type, domain or row type (array types follow their element)."""
    problems = [f"PUBLIC still has USAGE on type {n}" for n in _public_usage_types(conn)]
    rows = conn.execute(
        "SELECT t.oid::regtype::text FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace"
        " WHERE n.nspname = ANY(%(s)s) AND has_type_privilege('public', t.oid, 'USAGE')",
        {"s": list(ISOLATED_SCHEMAS)},
    ).fetchall()
    problems += [f"PUBLIC can use type {r[0]}" for r in rows]
    return problems


def _database_problems(conn: Connection, binding: RoleBinding) -> list[str]:
    problems = []
    row = one_row(
        conn,
        "SELECT has_database_privilege('public', current_database(), 'CONNECT'),"
        " has_database_privilege('public', current_database(), 'TEMP'),"
        " has_database_privilege('public', current_database(), 'CREATE')",
    )
    if any(row):
        problems.append("PUBLIC keeps CONNECT/TEMP/CREATE on the database")
    for function in RUNTIME_FUNCTIONS:
        role = binding.role(function)
        connect, temp, create, owns = one_row(
            conn,
            "SELECT has_database_privilege(%(r)s, current_database(), 'CONNECT'),"
            " has_database_privilege(%(r)s, current_database(), 'TEMP'),"
            " has_database_privilege(%(r)s, current_database(), 'CREATE'),"
            " (SELECT datdba = (SELECT oid FROM pg_roles WHERE rolname=%(r)s) FROM pg_database"
            "   WHERE datname = current_database())",
            {"r": role},
        )
        if connect != (function in DATABASE_FUNCTIONS):
            problems.append(f"{function} CONNECT is {connect}")
        if temp or create or owns:
            problems.append(f"{function} has TEMP/CREATE or owns the database")
    return problems


def _runtime_privilege_problems(conn: Connection, binding: RoleBinding) -> list[str]:
    """No runtime role holds or owns anything in the J1/storage schemas (no fixed grants yet)."""
    roles = [binding.role(f) for f in RUNTIME_FUNCTIONS]
    rows = conn.execute(
        """WITH r AS (SELECT oid, rolname FROM pg_roles WHERE rolname = ANY(%(r)s)),
        objs AS (
          SELECT nspacl AS acl, nspowner AS owner, nspname::text AS name FROM pg_namespace
            WHERE nspname = ANY(%(s)s)
          UNION ALL SELECT relacl, relowner, c.oid::regclass::text FROM pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname = ANY(%(s)s)
          UNION ALL SELECT proacl, proowner, p.oid::regprocedure::text FROM pg_proc p
            JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%(s)s)
          UNION ALL SELECT typacl, typowner, t.oid::regtype::text FROM pg_type t
            JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname = ANY(%(s)s)
          UNION ALL SELECT a.attacl, c.relowner, c.oid::regclass::text||'.'||a.attname
            FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname = ANY(%(s)s)
              AND a.attacl IS NOT NULL)
        SELECT r.rolname, o.name FROM objs o JOIN r ON r.oid = o.owner
        UNION SELECT r.rolname, o.name FROM objs o, LATERAL aclexplode(o.acl) a
          JOIN r ON r.oid = a.grantee""",
        {"r": roles, "s": list(ISOLATED_SCHEMAS)},
    ).fetchall()
    return [f"runtime role {role} holds a privilege on or owns {name}" for role, name in rows]


def _role_problems(conn: Connection, binding: RoleBinding) -> list[str]:
    problems = []
    owner_row = conn.execute(
        "SELECT nspowner FROM pg_namespace WHERE nspname='j1_contract'"
    ).fetchone()
    owner = owner_row[0] if owner_row else None
    for function in RUNTIME_FUNCTIONS:
        name = binding.role(function)
        row = conn.execute(
            "SELECT oid, rolsuper, rolcreatedb, rolcreaterole, rolinherit, rolreplication,"
            " rolbypassrls,"
            " (SELECT count(*) FROM pg_auth_members m WHERE m.member = r.oid),"
            " (SELECT count(*) FROM pg_auth_members m WHERE m.roleid = r.oid),"
            " (SELECT array_agg(setting ORDER BY setting) FROM pg_db_role_setting s"
            "   JOIN pg_database d ON d.oid = s.setdatabase"
            "   CROSS JOIN LATERAL unnest(s.setconfig) setting"
            "   WHERE s.setrole = r.oid AND d.datname = current_database())"
            " FROM pg_roles r WHERE rolname = %s",
            (name,),
        ).fetchone()
        if row is None:
            problems.append(f"role for {function} does not exist")
            continue
        oid, sup, cdb, crole, inherit, repl, bypass, member_of, members, settings = row
        if oid == owner:
            problems.append(f"{function} role is the schema owner")
        if sup or cdb or crole or inherit or repl or bypass:
            problems.append(f"{function} role has a privileged attribute or INHERIT")
        if member_of:
            problems.append(f"{function} role is a member of another role (SET ROLE escape)")
        if members:
            problems.append(f"{function} role has members")
        if settings != [f"search_path={RUNTIME_SEARCH_PATH}"]:
            problems.append(f"{function} role search_path is not the fixed safe path")
        (wide,) = conn.execute(
            "SELECT count(*) FROM pg_db_role_setting WHERE setrole = %s AND setdatabase = 0",
            (oid,),
        ).fetchone() or (0,)
        if wide:
            problems.append(f"{function} role has cluster-wide settings")
    (db_wide,) = conn.execute(
        "SELECT count(*) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase"
        " CROSS JOIN LATERAL unnest(s.setconfig) c WHERE s.setrole = 0"
        " AND d.datname = current_database() AND c LIKE 'app.%%'"
    ).fetchone() or (0,)
    if db_wide:
        problems.append("the database sets a default app.* context for every role")
    return problems


@contextmanager
def tenant_transaction(conn: Connection, decision: Decision, now: datetime) -> Iterator[Connection]:
    """One transaction with the server-derived tenant as transaction-local ``app.tenant_id``.

    The tenant comes only from an allowed ``Decision`` of the current ReleaseCheck (server
    authentication and authoritative membership already checked; never a raw tenant string or a
    bare context). The connection must be
    idle with no leftover tenant setting (a stale session-wide SET is refused and the
    connection closed); the setting is verified after it is set and verified clear afterwards.
    A failed transaction or a failed check discards the connection.
    """
    if not (decision.sealed and decision.allowed and decision.tenant_id):
        raise TenantContextError("only an allowed current authorization decision sets a tenant")
    if not decision.checked_at <= now <= decision.checked_at + DECISION_TTL:
        raise TenantContextError("authorization decision is stale; re-authorize")
    tenant_id = decision.tenant_id
    _require_clean(conn)
    ok = False
    try:
        with conn.transaction():
            conn.execute("SELECT set_config(%s, %s, true)", (TENANT_SETTING, tenant_id))
            if _setting(conn) != tenant_id:
                raise TenantContextError("tenant context did not take effect")
            yield conn
        ok = True
    finally:
        if not ok:
            conn.close()
    _require_clean(conn)


def _setting(conn: Connection) -> str:
    row = conn.execute("SELECT current_setting(%s, true)", (TENANT_SETTING,)).fetchone()
    return "" if row is None or row[0] is None else str(row[0])


def _require_clean(conn: Connection) -> None:
    if conn.closed or conn.autocommit or conn.info.transaction_status != TransactionStatus.IDLE:
        conn.close()
        raise TenantContextError("connection is not an idle, non-autocommit connection")
    leftover = _setting(conn)
    conn.rollback()
    if leftover:
        conn.close()
        raise TenantContextError("connection carried stale tenant context; discarded")


__all__ = [
    "DATABASE_FUNCTIONS",
    "ISOLATED_SCHEMAS",
    "ROLE_ATTRIBUTES",
    "RUNTIME_FUNCTIONS",
    "RUNTIME_SEARCH_PATH",
    "TENANT_SETTING",
    "IsolationRefusedError",
    "IsolationVerificationError",
    "RoleBinding",
    "RoleBindingError",
    "TenantContextError",
    "administrator_statements",
    "apply_isolation",
    "require_isolated_installation",
    "tenant_transaction",
    "verify_isolation",
]
