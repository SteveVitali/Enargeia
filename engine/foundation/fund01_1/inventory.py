"""Schema-object inventories of the base: declared by its SQL, realized in PostgreSQL.

``declared_objects`` reads object names from statement heads; ``catalog_objects`` reads the
same shape from ``pg_catalog``. Equal inventories mean the server realized exactly the
declared objects, with no extra marker, view, sequence, grant target or tail object.

``LATER_GUARDS`` names decisive objects that only the original tail (lines 1214-1853)
creates. They are declared unresolved here and owned by FUND01.2; until they exist,
``refuse_incomplete_installation`` fails closed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

import psycopg

from .sqlsplit import Statement

# Every user schema, so an object created outside the two base schemas is seen too.
_USER = "n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'"
_Q = r"(\w+\.\w+)"  # schema-qualified name

_PATTERNS: dict[str, re.Pattern[str]] = {
    "schemas": re.compile(r"CREATE SCHEMA (\w+)"),
    "domains": re.compile(rf"CREATE DOMAIN {_Q}"),
    "tables": re.compile(rf"CREATE TABLE {_Q}"),
    "views": re.compile(rf"CREATE (?:OR REPLACE )?VIEW {_Q}"),
    "functions": re.compile(rf"CREATE (?:OR REPLACE )?FUNCTION {_Q}\("),
    "indexes": re.compile(rf"CREATE (?:UNIQUE )?INDEX (\w+) ON {_Q}"),
    "triggers": re.compile(rf"CREATE TRIGGER (\w+) .*? ON {_Q}", re.DOTALL),
    "policies": re.compile(rf"CREATE POLICY (\w+) ON {_Q}"),
    "rls_enabled": re.compile(rf"ALTER TABLE {_Q} ENABLE ROW LEVEL SECURITY"),
    "rls_forced": re.compile(rf"ALTER TABLE {_Q} FORCE ROW LEVEL SECURITY"),
}


@dataclass(frozen=True, slots=True)
class SchemaObjects:
    """Names are ``schema.name``; indexes, triggers and policies are ``schema.table.name``."""

    schemas: frozenset[str] = field(default_factory=frozenset)
    domains: frozenset[str] = field(default_factory=frozenset)
    tables: frozenset[str] = field(default_factory=frozenset)
    views: frozenset[str] = field(default_factory=frozenset)
    functions: frozenset[str] = field(default_factory=frozenset)
    indexes: frozenset[str] = field(default_factory=frozenset)
    triggers: frozenset[str] = field(default_factory=frozenset)
    policies: frozenset[str] = field(default_factory=frozenset)
    rls_enabled: frozenset[str] = field(default_factory=frozenset)
    rls_forced: frozenset[str] = field(default_factory=frozenset)


def declared_objects(statements: Iterable[Statement]) -> SchemaObjects:
    """Objects the given statements create (or enable RLS on), by statement head."""
    found: dict[str, set[str]] = {kind: set() for kind in _PATTERNS}
    for statement in statements:
        head = _lstrip_comments(statement.text)
        for kind, pattern in _PATTERNS.items():
            match = pattern.match(head)
            if match is None:
                continue
            if kind in ("indexes", "triggers", "policies"):
                name, table = match.groups()
                found[kind].add(f"{table}.{name}")
            else:
                found[kind].add(match.group(1))
    return SchemaObjects(**{kind: frozenset(names) for kind, names in found.items()})


_CATALOG_QUERIES: dict[str, str] = {
    "schemas": f"SELECT n.nspname FROM pg_namespace n WHERE {_USER} AND n.nspname <> 'public'",
    "domains": f"""SELECT n.nspname||'.'||t.typname FROM pg_type t
        JOIN pg_namespace n ON n.oid=t.typnamespace WHERE t.typtype='d' AND {_USER}""",
    "tables": f"""SELECT n.nspname||'.'||c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relkind IN ('r','p') AND {_USER}""",
    "views": f"""SELECT n.nspname||'.'||c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relkind IN ('v','m') AND {_USER}""",
    "functions": f"""SELECT n.nspname||'.'||p.proname FROM pg_proc p
        JOIN pg_namespace n ON n.oid=p.pronamespace WHERE {_USER}""",
    "indexes": f"""SELECT n.nspname||'.'||t.relname||'.'||i.relname FROM pg_index x
        JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class t ON t.oid=x.indrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace
        WHERE {_USER}
          AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid=x.indexrelid)""",
    "triggers": f"""SELECT n.nspname||'.'||c.relname||'.'||g.tgname FROM pg_trigger g
        JOIN pg_class c ON c.oid=g.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE NOT g.tgisinternal AND {_USER}""",
    "policies": f"""SELECT n.nspname||'.'||c.relname||'.'||p.polname FROM pg_policy p
        JOIN pg_class c ON c.oid=p.polrelid JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE {_USER}""",
    "rls_enabled": f"""SELECT n.nspname||'.'||c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relrowsecurity AND {_USER}""",
    "rls_forced": f"""SELECT n.nspname||'.'||c.relname FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relforcerowsecurity AND {_USER}""",
}


def catalog_objects(conn: psycopg.Connection[Any]) -> SchemaObjects:
    """The same inventory, read from ``pg_catalog`` across every user schema."""
    found: dict[str, frozenset[str]] = {}
    with conn.cursor() as cur:
        for kind, query in _CATALOG_QUERIES.items():
            cur.execute(query.encode())
            found[kind] = frozenset(row[0] for row in cur.fetchall())
    return SchemaObjects(**found)


_INTERFACE_QUERY = f"""
SELECT 'column:'||n.nspname||'.'||c.relname||'.'||a.attname,
       format_type(a.atttypid, a.atttypmod)
       ||CASE WHEN a.attnotnull THEN ' NOT NULL' ELSE '' END
       ||COALESCE(' DEFAULT '||pg_get_expr(d.adbin, d.adrelid), '')
FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
WHERE c.relkind IN ('r','p','v','m') AND a.attnum>0 AND NOT a.attisdropped AND {_USER}
UNION ALL
SELECT 'constraint:'||n.nspname||'.'||COALESCE(c.relname, t.typname)||'.'||k.conname,
       pg_get_constraintdef(k.oid)
FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace
LEFT JOIN pg_class c ON c.oid=k.conrelid LEFT JOIN pg_type t ON t.oid=k.contypid
WHERE (k.conrelid <> 0 OR k.contypid <> 0) AND {_USER}
UNION ALL
SELECT 'domain:'||n.nspname||'.'||t.typname, format_type(t.typbasetype, t.typtypmod)
FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE t.typtype='d' AND {_USER}
"""


def catalog_interface(conn: psycopg.Connection[Any]) -> dict[str, str]:
    """Column types/defaults, every constraint definition and domain base types, by key.

    Keys are ``column:schema.table.column``, ``constraint:schema.table_or_domain.name`` and
    ``domain:schema.name``. Diffing two snapshots shows exactly which type/constraint
    interface a later migration changed.
    """
    rows = conn.execute(_INTERFACE_QUERY.encode()).fetchall()
    interface = {key: definition for key, definition in sorted(rows)}
    if len(interface) != len(rows):
        raise RuntimeError("ambiguous catalog interface keys")  # e.g. a domain named like a table
    return interface


GuardKind = Literal["tables", "views", "functions", "triggers", "policies"]


@dataclass(frozen=True, slots=True)
class LaterGuard:
    """A decisive tail object the base deliberately lacks (FUND01.2 installs it)."""

    kind: GuardKind
    name: str  # in ``SchemaObjects`` key form


LATER_GUARDS: tuple[LaterGuard, ...] = (
    LaterGuard("tables", "j1_contract.schema_catalog"),
    LaterGuard("policies", "j1_contract.document.document_tenant_isolation"),
    LaterGuard("functions", "j1_contract.check_document_authority_refs"),
    LaterGuard("triggers", "j1_contract.document.document_authority_refs"),
    LaterGuard("functions", "j1_contract.check_publication_member"),
    LaterGuard("functions", "j1_contract.check_principal_evidence"),
    LaterGuard("functions", "j1_contract.typed_document_reference"),
    LaterGuard("tables", "j1_contract.reconciliation_unit"),
    LaterGuard("tables", "j1_contract.reconciliation_attempt"),
    LaterGuard("functions", "j1_contract.current_refund_invoice"),
    LaterGuard("views", "j1_contract.paid_subscription_evidence"),
    LaterGuard("functions", "j1_contract.invalidate_current_invoice_balance"),
    LaterGuard("functions", "j1_contract.assert_refund_dispatch"),
)


class IncompleteInstallationError(RuntimeError):
    """The database holds the denied base without the integrated tail."""

    def __init__(self, missing: tuple[LaterGuard, ...]) -> None:
        self.missing = missing
        names = ", ".join(f"{g.kind}:{g.name}" for g in missing)
        super().__init__(
            "not an integrated J1 installation; the denied base lacks tail guards owned by "
            f"FUND01.2: {names}"
        )


def missing_later_guards(conn: psycopg.Connection[Any]) -> tuple[LaterGuard, ...]:
    """The ``LATER_GUARDS`` absent from the connected database, in declared order."""
    present = catalog_objects(conn)
    return tuple(g for g in LATER_GUARDS if g.name not in getattr(present, g.kind))


def refuse_incomplete_installation(conn: psycopg.Connection[Any]) -> None:
    """Fail closed (``IncompleteInstallationError``) while any tail guard is missing.

    Passing this check is necessary, not sufficient: it is never installation-complete
    evidence. FUND01.2 owns the complete installation and its evidence.
    """
    missing = missing_later_guards(conn)
    if missing:
        raise IncompleteInstallationError(missing)


def _lstrip_comments(text: str) -> str:
    """Drop leading whitespace and ``--`` / ``/* */`` comments from a statement head."""
    i = 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if text.startswith("--", i):
            newline = text.find("\n", i)
            i = len(text) if newline < 0 else newline + 1
        elif text.startswith("/*", i):
            close = text.find("*/", i + 2)
            i = len(text) if close < 0 else close + 2
        else:
            return text[i:]
