"""The definition snapshot of installed database schemas, read from ``pg_catalog``.

Read-only helpers every setup step's verifier shares:

* ``installed_definition(conn, schemas)`` snapshots every definition the SQL controls in the
  given database schemas (columns, constraints, domains, indexes, triggers, policies, RLS flags,
  views, function definitions, privileges, comments and ``schema_catalog`` rows) as
  ``kind:name -> text``; ``definition_digest`` is its pinned digest. Dropping, editing or adding
  any of them changes the digest. Role names never enter the snapshot: a privilege grantee is
  ``owner``, ``PUBLIC`` or the role.
* ``declared_function_bodies`` / ``installed_function_bodies`` / ``function_body_problems``:
  every function's installed body is the LAST definition in the SQL (so a later
  ``CREATE OR REPLACE`` really replaced an earlier one).
* ``non_owner_privileges`` lists the privileges in a snapshot not held by the object owner.

Every read runs under ``SAFE_SEARCH_PATH`` (``safe_search_path``): deparsed definitions depend on
``search_path``. Deparse output is PostgreSQL-major specific, so each step pins its digest for
PostgreSQL 18 (ADR-003, ADR-005).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager

import psycopg

from .catalog_inventory import catalog_interface
from .migration import Connection, one_row
from .sql_script import Statement, strip_leading_comments

# Fixed name resolution while installing and reading definitions: deparsed definitions depend
# on search_path, and an unqualified CREATE then fails instead of landing in ``public``.
SAFE_SEARCH_PATH = "pg_catalog, pg_temp"


@contextmanager
def safe_search_path(conn: Connection) -> Iterator[None]:
    """Use ``SAFE_SEARCH_PATH`` inside the block, then restore the caller's value."""
    (previous,) = one_row(conn, "SELECT current_setting('search_path')")
    conn.execute("SELECT set_config('search_path', %s, true)", (SAFE_SEARCH_PATH,))
    try:
        yield
    finally:
        if conn.info.transaction_status == psycopg.pq.TransactionStatus.INTRANS:
            conn.execute("SELECT set_config('search_path', %s, true)", (previous,))


_FUNCTION_DEF = re.compile(
    r"CREATE (?:OR REPLACE )?FUNCTION (\w+\.\w+)\(.*?\$\$(.*)\$\$", re.DOTALL
)


def declared_function_bodies(statements: Iterable[Statement]) -> dict[str, str]:
    """``schema.name -> body`` of the last definition of each function, in statement order."""
    bodies: dict[str, str] = {}
    for statement in statements:
        match = _FUNCTION_DEF.match(strip_leading_comments(statement.text))
        if match is not None:
            bodies[match.group(1)] = match.group(2)
    return bodies


def installed_function_bodies(conn: Connection, schemas: Sequence[str]) -> dict[str, str]:
    """``schema.name -> body`` (``prosrc``) of every function installed in ``schemas``."""
    rows = conn.execute(
        "SELECT n.nspname||'.'||p.proname, p.prosrc FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%s)",
        (list(schemas),),
    ).fetchall()
    return {name: body for name, body in rows}


def function_body_problems(
    conn: Connection,
    statements: Iterable[Statement],
    schemas: Sequence[str],
    *,
    report_undeclared: bool,
) -> list[str]:
    """Every installed body that is not its final declared definition (and, when
    ``report_undeclared``, every installed function the statements never declare)."""
    declared = declared_function_bodies(statements)
    installed = installed_function_bodies(conn, schemas)
    problems = [
        f"function {name} is not its final declared definition"
        for name, body in sorted(declared.items())
        if installed.get(name) != body
    ]
    if report_undeclared:
        undeclared = sorted(installed.keys() - declared.keys())
        problems += [f"function {name} is not declared" for name in undeclared]
    return problems


_DEFINITION_QUERIES: dict[str, str] = {
    "index": """SELECT n.nspname||'.'||t.relname||'.'||i.relname, pg_get_indexdef(x.indexrelid)
        FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class t ON t.oid=x.indrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace WHERE n.nspname = ANY(%(s)s)""",
    "trigger": """SELECT n.nspname||'.'||c.relname||'.'||g.tgname,
        pg_get_triggerdef(g.oid)||' enabled='||g.tgenabled::text
        FROM pg_trigger g JOIN pg_class c ON c.oid=g.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE NOT g.tgisinternal AND n.nspname = ANY(%(s)s)""",
    "policy": """SELECT schemaname||'.'||tablename||'.'||policyname,
        permissive||' '||array_to_string(roles, ',')||' '||cmd||' USING '||coalesce(qual, '-')
        ||' CHECK '||coalesce(with_check, '-')
        FROM pg_policies WHERE schemaname = ANY(%(s)s)""",
    "rls": """SELECT n.nspname||'.'||c.relname,
        'enabled='||c.relrowsecurity||' forced='||c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('r','p') AND n.nspname = ANY(%(s)s)""",
    "view": """SELECT n.nspname||'.'||c.relname,
        pg_get_viewdef(c.oid)||' options='||coalesce(array_to_string(c.reloptions, ','), '')
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('v','m') AND n.nspname = ANY(%(s)s)""",
    "function": """SELECT p.oid::regprocedure::text, pg_get_functiondef(p.oid)
        FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
        WHERE n.nspname = ANY(%(s)s)""",
    "comment": """SELECT pg_describe_object(d.classoid, d.objoid, d.objsubid), d.description
        FROM pg_description d WHERE (d.classoid='pg_namespace'::regclass AND d.objoid IN
          (SELECT oid FROM pg_namespace WHERE nspname = ANY(%(s)s)))
        OR (d.classoid='pg_class'::regclass AND d.objoid IN (SELECT c.oid FROM pg_class c
          JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname = ANY(%(s)s)))
        OR (d.classoid='pg_proc'::regclass AND d.objoid IN (SELECT p.oid FROM pg_proc p
          JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname = ANY(%(s)s)))""",
    # Every privilege on the schemas and their relations, columns, functions and types. ``owner`` is
    # the object owner (role names differ between databases), ``PUBLIC`` is grantee 0.
    "acl": """WITH objects(kind, name, acl, owner) AS (
          SELECT 'schema', nspname::text, coalesce(nspacl, acldefault('n', nspowner)), nspowner
            FROM pg_namespace WHERE nspname = ANY(%(s)s)
          UNION ALL SELECT 'relation', c.oid::regclass::text,
            coalesce(relacl, acldefault(
              (CASE WHEN relkind='S' THEN 's' ELSE 'r' END)::"char", relowner)), relowner
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname = ANY(%(s)s) AND c.relkind IN ('r','p','v','m','S','f')
          UNION ALL SELECT 'function', p.oid::regprocedure::text,
            coalesce(proacl, acldefault('f', proowner)), proowner
            FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname = ANY(%(s)s)
          UNION ALL SELECT 'column', c.oid::regclass::text||'.'||a.attname, a.attacl, c.relowner
            FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname = ANY(%(s)s) AND a.attnum>0 AND NOT a.attisdropped
              AND a.attacl IS NOT NULL
          UNION ALL SELECT 'type', t.oid::regtype::text,
            coalesce(typacl, acldefault('T', typowner)), typowner
            FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
            WHERE n.nspname = ANY(%(s)s))
        SELECT o.kind||':'||o.name||':'||
          CASE WHEN a.grantee=o.owner THEN 'owner' WHEN a.grantee=0 THEN 'PUBLIC'
               ELSE a.grantee::regrole::text END||':'||a.privilege_type,
          CASE WHEN a.grantor=o.owner THEN 'owner' ELSE a.grantor::regrole::text END
          ||' grantable='||a.is_grantable
        FROM objects o, LATERAL aclexplode(o.acl) a""",
}


def installed_definition(conn: Connection, schemas: Sequence[str]) -> dict[str, str]:
    """The complete definition snapshot of ``schemas`` (``kind:name -> text``), key-sorted,
    read under the safe search path."""
    with safe_search_path(conn):
        definition = {
            key: text
            for key, text in catalog_interface(conn).items()  # spans every user schema
            if key.split(":", 1)[1].split(".", 1)[0] in schemas
        }
        for kind, query in _DEFINITION_QUERIES.items():
            for key, text in conn.execute(query.encode(), {"s": list(schemas)}).fetchall():
                definition[f"{kind}:{key}"] = text
        for schema in schemas:
            if _has_table(conn, f"{schema}.schema_catalog"):
                for record_type, row in conn.execute(
                    f"SELECT record_type, to_jsonb(c)::text FROM {schema}.schema_catalog c".encode()
                ).fetchall():
                    definition[f"catalog_row:{schema}:{record_type}"] = row
    return dict(sorted(definition.items()))


def definition_digest(definition: dict[str, str]) -> str:
    """SHA-256 of the compact JSON of the snapshot's sorted ``[key, text]`` items."""
    payload = json.dumps(sorted(definition.items()), separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def non_owner_privileges(definition: dict[str, str]) -> list[tuple[str, str, str, str]]:
    """``(kind, object, grantee, privilege)`` for every privilege not held by the owner."""
    found = []
    for key in definition:
        if key.startswith("acl:"):
            kind_and_name, grantee, privilege = key[len("acl:") :].rsplit(":", 2)
            kind, name = kind_and_name.split(":", 1)
            if grantee != "owner":
                found.append((kind, name, grantee, privilege))
    return found


def unreadable_schemas(conn: Connection, schemas: Sequence[str]) -> list[str]:
    """The ``schemas`` that exist but the connected role cannot use, so their snapshot cannot be
    read (a missing schema is not listed: the verifier reports it as not installed)."""
    return [
        schema
        for schema in schemas
        if one_row(
            conn,
            "SELECT n.oid IS NOT NULL AND NOT has_schema_privilege(n.oid, 'USAGE')"
            " FROM (SELECT 1) one LEFT JOIN pg_namespace n ON n.nspname = %s",
            (schema,),
        )
        == (True,)
    ]


def _has_table(conn: Connection, name: str) -> bool:
    (exists,) = one_row(conn, "SELECT to_regclass(%s) IS NOT NULL", (name,))
    return bool(exists)


__all__ = [
    "SAFE_SEARCH_PATH",
    "declared_function_bodies",
    "definition_digest",
    "function_body_problems",
    "installed_definition",
    "installed_function_bodies",
    "non_owner_privileges",
    "safe_search_path",
    "unreadable_schemas",
]
