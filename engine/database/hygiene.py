"""What an installation must not contain: foreign objects, undeclared properties, extra privileges.

Read-only catalog checks the setup steps share. They report what the definition snapshot
(``engine.database.definition``) and the declared-object inventory (``catalog_inventory``) do not
cover:

* ``uninventoried_objects``: objects in any user schema that the inventory does not list
  (sequences, composite and foreign relations, standalone types, extensions other than
  ``plpgsql``, event triggers), so a prior or marker object cannot hide there;
* ``foreign_objects``: every object outside the given database schemas that no extension owns
  (schemas, relations, functions, types, operators, collations, conversions, operator classes
  and families, text-search objects, extended statistics, casts, event triggers);
* ``undeclared_property_problems``: properties no declared SQL sets and the snapshot does not
  deparse (rewrite rules, relation options, persistence, replica identity, non-default column
  collation/storage/compression/statistics target, extended statistics);
* ``disabled_trigger_problems``: every trigger fires, including the internal foreign-key
  triggers the snapshot omits;
* ``privilege_problems``: no privilege beyond the owner's except ``ALLOWED_NON_OWNER_PRIVILEGE``,
  exactly one owner and no default privileges (optionally: that owner is neither SUPERUSER nor
  BYPASSRLS and has no INHERIT/SET members).
"""

from __future__ import annotations

from collections.abc import Sequence

from .definition import non_owner_privileges
from .migration import Connection, one_row

# The only non-owner privilege the canonical SQL leaves: PostgreSQL's default PUBLIC USAGE on
# the types it creates. It is unreachable while schema USAGE is revoked (finding F-001; the
# privilege-isolation step, engine.database.isolation, revokes it; the canonical bytes are not
# changed).
ALLOWED_NON_OWNER_PRIVILEGE = ("type", "PUBLIC", "USAGE")

# Objects catalog_objects does not inventory, so a marker cannot hide in them.
# (Row types of tables/views and array types come with their relation and are not listed.)
_UNINVENTORIED_OBJECTS = """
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


def uninventoried_objects(conn: Connection) -> tuple[str, ...]:
    """``kind:name`` of every object the declared-object inventory cannot see."""
    return tuple(r[0] for r in conn.execute(_UNINVENTORIED_OBJECTS).fetchall())


# Objects outside the given schemas that no extension owns. Row types of relations and array
# types come with their owner object and are not listed; ``public`` itself is allowed.
_FOREIGN_OBJECTS = """
WITH ext AS (SELECT classid, objid FROM pg_depend WHERE deptype = 'e'),
user_ns AS (SELECT oid, nspname FROM pg_namespace
  WHERE nspname NOT LIKE 'pg\\_%%' AND nspname <> 'information_schema'
    AND NOT nspname = ANY(%(excluded)s))
SELECT 'schema:'||n.nspname FROM user_ns n WHERE n.nspname <> 'public'
  AND NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_namespace'::regclass AND objid=n.oid)
UNION ALL SELECT 'relation:'||n.nspname||'.'||c.relname FROM pg_class c
  JOIN user_ns n ON n.oid=c.relnamespace WHERE c.relkind IN ('r','p','v','m','S','f','c')
  AND NOT EXISTS (SELECT 1 FROM ext WHERE (classid='pg_class'::regclass AND objid=c.oid)
    OR (classid='pg_type'::regclass AND objid=c.reltype))
UNION ALL SELECT 'function:'||p.oid::regprocedure::text FROM pg_proc p
  JOIN user_ns n ON n.oid=p.pronamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_proc'::regclass AND objid=p.oid)
UNION ALL SELECT 'type:'||n.nspname||'.'||t.typname FROM pg_type t
  JOIN user_ns n ON n.oid=t.typnamespace
  WHERE t.typtype IN ('b','d','e','r','m') AND t.typelem = 0
  AND NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_type'::regclass AND objid=t.oid)
UNION ALL SELECT 'event_trigger:'||evtname FROM pg_event_trigger
UNION ALL SELECT 'operator:'||o.oid::regoperator::text FROM pg_operator o
  JOIN user_ns n ON n.oid=o.oprnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_operator'::regclass AND objid=o.oid)
UNION ALL SELECT 'collation:'||n.nspname||'.'||x.collname FROM pg_collation x
  JOIN user_ns n ON n.oid=x.collnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_collation'::regclass AND objid=x.oid)
UNION ALL SELECT 'conversion:'||n.nspname||'.'||x.conname FROM pg_conversion x
  JOIN user_ns n ON n.oid=x.connamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_conversion'::regclass AND objid=x.oid)
UNION ALL SELECT 'opclass:'||n.nspname||'.'||x.opcname FROM pg_opclass x
  JOIN user_ns n ON n.oid=x.opcnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_opclass'::regclass AND objid=x.oid)
UNION ALL SELECT 'opfamily:'||n.nspname||'.'||x.opfname FROM pg_opfamily x
  JOIN user_ns n ON n.oid=x.opfnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_opfamily'::regclass AND objid=x.oid)
UNION ALL SELECT 'text_search:'||n.nspname||'.'||x.cfgname FROM pg_ts_config x
  JOIN user_ns n ON n.oid=x.cfgnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_ts_config'::regclass AND objid=x.oid)
UNION ALL SELECT 'text_search:'||n.nspname||'.'||x.dictname FROM pg_ts_dict x
  JOIN user_ns n ON n.oid=x.dictnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_ts_dict'::regclass AND objid=x.oid)
UNION ALL SELECT 'text_search:'||n.nspname||'.'||x.prsname FROM pg_ts_parser x
  JOIN user_ns n ON n.oid=x.prsnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_ts_parser'::regclass AND objid=x.oid)
UNION ALL SELECT 'text_search:'||n.nspname||'.'||x.tmplname FROM pg_ts_template x
  JOIN user_ns n ON n.oid=x.tmplnamespace
  WHERE NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_ts_template'::regclass AND objid=x.oid)
UNION ALL SELECT 'statistics:'||n.nspname||'.'||x.stxname FROM pg_statistic_ext x
  JOIN user_ns n ON n.oid=x.stxnamespace
UNION ALL SELECT 'cast:'||x.castsource::regtype::text||'->'||x.casttarget::regtype::text
  FROM pg_cast x WHERE x.oid >= 16384
  AND NOT EXISTS (SELECT 1 FROM ext WHERE classid='pg_cast'::regclass AND objid=x.oid)
ORDER BY 1
"""


def foreign_objects(conn: Connection, schemas: Sequence[str]) -> tuple[str, ...]:
    """``kind:name`` of every object outside ``schemas`` that no extension owns, sorted."""
    rows = conn.execute(_FOREIGN_OBJECTS, {"excluded": list(schemas)}).fetchall()
    return tuple(r[0] for r in rows)


# Properties no declared SQL sets anywhere and the definition snapshot does not deparse: rewrite
# rules, non-default column collations or storage, relation options, persistence, replica identity
# and extended statistics (view options are in the snapshot). Each must be absent.
_UNDECLARED_PROPERTIES = """
WITH rel AS (SELECT c.oid, c.oid::regclass::text AS name, c.relkind, c.relreplident,
    c.relpersistence, c.reloptions FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
  WHERE n.nspname = ANY(%(s)s) AND c.relkind IN ('r','p','v','m'))
SELECT 'rule '||r.rulename||' on '||rel.name FROM pg_rewrite r JOIN rel ON rel.oid=r.ev_class
  WHERE r.rulename <> '_RETURN'
UNION ALL SELECT 'relation options on '||name FROM rel
  WHERE relkind IN ('r','p') AND reloptions IS NOT NULL
UNION ALL SELECT 'persistence '||relpersistence::text||' on '||name FROM rel
  WHERE relkind IN ('r','p') AND relpersistence <> 'p'
UNION ALL SELECT 'replica identity '||relreplident::text||' on '||name FROM rel
  WHERE relkind IN ('r','p') AND relreplident <> 'd'
UNION ALL SELECT 'collation on '||rel.name||'.'||a.attname FROM pg_attribute a
  JOIN rel ON rel.oid=a.attrelid JOIN pg_type t ON t.oid=a.atttypid
  WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attcollation <> t.typcollation
UNION ALL SELECT 'storage on '||rel.name||'.'||a.attname FROM pg_attribute a
  JOIN rel ON rel.oid=a.attrelid JOIN pg_type t ON t.oid=a.atttypid
  WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attstorage <> t.typstorage
UNION ALL SELECT 'compression on '||rel.name||'.'||a.attname FROM pg_attribute a
  JOIN rel ON rel.oid=a.attrelid
  WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attcompression::text <> ''
UNION ALL SELECT 'statistics target on '||rel.name||'.'||a.attname FROM pg_attribute a
  JOIN rel ON rel.oid=a.attrelid
  WHERE a.attnum > 0 AND NOT a.attisdropped AND a.attstattarget IS NOT NULL
    AND a.attstattarget <> -1
UNION ALL SELECT 'extended statistics '||s.stxname FROM pg_statistic_ext s
  JOIN rel ON rel.oid=s.stxrelid
ORDER BY 1
"""


def undeclared_property_problems(conn: Connection, schemas: Sequence[str]) -> list[str]:
    """``undeclared <property>`` for every undeclared property in ``schemas``."""
    rows = conn.execute(_UNDECLARED_PROPERTIES, {"s": list(schemas)}).fetchall()
    return [f"undeclared {r[0]}" for r in rows]


def disabled_trigger_problems(conn: Connection, schemas: Sequence[str]) -> list[str]:
    """Every trigger in ``schemas`` fires, including the internal FK triggers the snapshot
    omits."""
    rows = conn.execute(
        "SELECT n.nspname||'.'||c.relname||'.'||g.tgname FROM pg_trigger g"
        " JOIN pg_class c ON c.oid=g.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace"
        " WHERE n.nspname = ANY(%s) AND g.tgenabled <> 'O' ORDER BY 1",
        (list(schemas),),
    ).fetchall()
    return [f"trigger {r[0]} is disabled" for r in rows]


def privilege_problems(
    conn: Connection,
    definition: dict[str, str],
    schemas: Sequence[str],
    *,
    owners_problem: str,
    check_owner_role: bool,
) -> list[str]:
    """No runtime privilege in ``definition``, one owner of everything in ``schemas``, no
    default privileges.

    ``owners_problem`` is the problem text for a different owner count, formatted with
    ``count``. With ``check_owner_role`` the owner must also be neither SUPERUSER nor BYPASSRLS
    (RLS would no longer bind it) and have no INHERIT/SET members.
    """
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
        {"s": list(schemas)},
    ).fetchall()
    if len(owners) != 1:
        problems.append(owners_problem.format(count=len(owners)))
    if check_owner_role:
        for (owner,) in owners:
            name, superuser, bypass, members = one_row(
                conn,
                "SELECT r.rolname, r.rolsuper, r.rolbypassrls,"
                " (SELECT count(*) FROM pg_auth_members m WHERE m.roleid = r.oid"
                "   AND (m.inherit_option OR m.set_option))"
                " FROM pg_roles r WHERE r.oid = %s",
                (owner,),
            )
            if superuser or bypass:
                problems.append(
                    f"owner role {name} is SUPERUSER or BYPASSRLS (RLS no longer binds it)"
                )
            if members:
                problems.append(
                    f"{members} roles are members of the owner role {name} (INHERIT/SET)"
                )
    (default_acls,) = conn.execute("SELECT count(*) FROM pg_default_acl").fetchone() or (0,)
    if default_acls:
        problems.append(f"{default_acls} default privilege entries exist")
    return problems


__all__ = [
    "ALLOWED_NON_OWNER_PRIVILEGE",
    "disabled_trigger_problems",
    "foreign_objects",
    "privilege_problems",
    "undeclared_property_problems",
    "uninventoried_objects",
]
