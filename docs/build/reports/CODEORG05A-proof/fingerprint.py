"""Differential database fingerprint for CODEORG05A (scratch; run from inside a checkout copy).

Builds one database through the five setup steps with fixed role names, and after each step
records: a full pg_dump (schema + data) and globals of the fixed roles, independent catalog reads
(policies, ACLs, role attributes and settings, RLS flags), every public verifier's report, the
evidence records (volatile fields removed) and the refusal message of a set of adverse calls.

Usage: python fingerprint.py <superuser-dsn> <container> <out.json>
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
from typing import Any

import psycopg

from engine.database import core_contract, isolation, row_security, storage

DSN, CONTAINER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
DB = "fp_db"
MIGRATOR = "fp_migrator"
PROBE = "fp_probe"
BINDING = isolation.RoleBinding({f: f"fp_{f}" for f in isolation.RUNTIME_FUNCTIONS})
VOLATILE = {"transaction_started_at"}


def admin() -> psycopg.Connection[Any]:
    return psycopg.connect(DSN, autocommit=True)


def dsn(role: str | None = None) -> str:
    options = {} if role is None else {"options": f"-c role={role}"}
    return psycopg.conninfo.make_conninfo(DSN, dbname=DB, **options)


def connect(role: str) -> psycopg.Connection[Any]:
    conn = psycopg.connect(dsn(role), autocommit=False)
    assert conn.execute("SELECT current_setting('is_superuser')").fetchone() == ("off",)
    conn.rollback()
    return conn


def reset() -> None:
    with admin() as a:
        a.execute(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
        for role in [MIGRATOR, PROBE, *BINDING.names.values()]:
            a.execute(f'DROP ROLE IF EXISTS "{role}"')


def dump() -> dict[str, str]:
    def run(*args: str) -> str:
        r = subprocess.run(
            ["docker", "exec", CONTAINER, *args], capture_output=True, text=True, check=True
        )
        return r.stdout

    schema = run("pg_dump", "-U", "postgres", "-d", DB, "--no-comments")
    schema = "\n".join(
        ln for ln in schema.splitlines() if not ln.startswith(("\\restrict", "\\unrestrict"))
    )
    globals_ = run("pg_dumpall", "-U", "postgres", "--globals-only", "--no-role-passwords")
    keep = [ln for ln in globals_.splitlines() if "fp_" in ln]
    return {"pg_dump": schema, "globals_fp": "\n".join(keep)}


CATALOG = {
    "policies": "SELECT schemaname, tablename, policyname, permissive, roles::text, cmd, qual,"
    " with_check FROM pg_policies ORDER BY 1,2,3",
    "rls": "SELECT n.nspname||'.'||c.relname, c.relrowsecurity, c.relforcerowsecurity"
    " FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.relkind IN ('r','p')"
    " AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1",
    "acl_relations": "SELECT c.oid::regclass::text, coalesce(c.relacl::text,'-') FROM pg_class c"
    " JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT LIKE 'pg\\_%'"
    " AND n.nspname <> 'information_schema' ORDER BY 1",
    "acl_types": "SELECT t.oid::regtype::text, coalesce(t.typacl::text,'-') FROM pg_type t"
    " JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname NOT LIKE 'pg\\_%'"
    " AND n.nspname <> 'information_schema' ORDER BY 1",
    "acl_functions": "SELECT p.oid::regprocedure::text, coalesce(p.proacl::text,'-') FROM pg_proc p"
    " JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname NOT LIKE 'pg\\_%'"
    " AND n.nspname <> 'information_schema' ORDER BY 1",
    "acl_schemas": "SELECT nspname, coalesce(nspacl::text,'-'), nspowner::regrole::text"
    " FROM pg_namespace ORDER BY 1",
    "acl_database": "SELECT datname, coalesce(datacl::text,'-'), datdba::regrole::text"
    " FROM pg_database WHERE datname = current_database()",
    "roles": "SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin,"
    " rolreplication, rolbypassrls FROM pg_roles WHERE rolname LIKE 'fp\\_%' ORDER BY 1",
    "role_settings": "SELECT coalesce(setrole::regrole::text,'0'), coalesce(d.datname,'0'),"
    " setconfig::text FROM pg_db_role_setting s LEFT JOIN pg_database d ON d.oid=s.setdatabase"
    " ORDER BY 1,2,3",
    "memberships": "SELECT roleid::regrole::text, member::regrole::text FROM pg_auth_members"
    " WHERE roleid::regrole::text LIKE 'fp\\_%' OR member::regrole::text LIKE 'fp\\_%'"
    " ORDER BY 1,2",
    "extensions": "SELECT extname, extversion FROM pg_extension ORDER BY 1",
    "default_acl": "SELECT count(*) FROM pg_default_acl",
}


def catalog() -> dict[str, list[list[str]]]:
    with psycopg.connect(dsn(), autocommit=True) as c:
        return {
            k: [[str(v) for v in row] for row in c.execute(q).fetchall()]
            for k, q in CATALOG.items()
        }


def report(fn: Any, *args: Any, role: str = MIGRATOR) -> dict[str, Any]:
    with connect(role) as conn:
        try:
            r = fn(conn, *args)
            return {"digest": r.definition_sha256, "problems": list(r.problems)}
        except Exception as exc:
            return {"raised": type(exc).__name__, "message": str(exc)}


def attempt(fn: Any, *args: Any, role: str = MIGRATOR) -> dict[str, Any]:
    with connect(role) as conn:
        try:
            result = fn(conn, *args)
        except Exception as exc:
            return {
                "raised": type(exc).__name__,
                "mro": [k.__name__ for k in type(exc).__mro__],
                "message": str(exc),
                "status": conn.info.transaction_status.name,
            }
        return {"returned": type(result).__name__}


def evidence(e: Any) -> dict[str, Any]:
    record = json.loads(e.to_json())
    return {k: v for k, v in record.items() if k not in VOLATILE}


def verifiers() -> dict[str, Any]:
    return {
        "core": report(core_contract.verify_installation),
        "core_probe": report(core_contract.verify_installation, role=PROBE),
        "storage": report(storage.verify_installation),
        "storage_probe": report(storage.verify_installation, role=PROBE),
        "isolation": report(isolation.verify_isolation, BINDING),
        "row_security": report(row_security.verify_row_security, BINDING),
        "row_security_probe": report(row_security.verify_row_security, BINDING, role=PROBE),
    }


def stage(name: str, out: dict[str, Any]) -> None:
    out[name] = {"dump": dump(), "catalog": catalog(), "verifiers": verifiers()}


def main() -> None:
    reset()
    out: dict[str, Any] = {}
    with admin() as a:
        a.execute(f'CREATE ROLE "{MIGRATOR}" NOLOGIN NOSUPERUSER NOBYPASSRLS')
        a.execute(f'CREATE ROLE "{PROBE}" NOLOGIN NOSUPERUSER NOBYPASSRLS')
        a.execute(f'CREATE DATABASE {DB} OWNER "{MIGRATOR}"')
    stage("0-empty", out)
    out["adverse-empty"] = {
        "storage_install": attempt(storage.install),
        "isolation_apply": attempt(isolation.apply_isolation, BINDING),
        "row_security_apply": attempt(row_security.apply_row_security, BINDING),
        "core_install_probe": attempt(core_contract.install, role=PROBE),
    }
    with connect(MIGRATOR) as conn:
        out["core_dry_run"] = evidence(core_contract.dry_run(conn))
    with connect(MIGRATOR) as conn:
        out["core_evidence"] = evidence(core_contract.install(conn))
    stage("1-core", out)
    out["adverse-core"] = {
        "core_again": attempt(core_contract.install),
        "storage_without_postgis": attempt(storage.install),
    }
    with psycopg.connect(dsn(), autocommit=True) as c:
        c.execute("CREATE EXTENSION postgis SCHEMA public")
    stage("2-postgis", out)
    with connect(MIGRATOR) as conn:
        out["storage_dry_run"] = evidence(storage.dry_run(conn))
    out["adverse-postgis"] = {
        "isolation_before_storage": attempt(isolation.apply_isolation, BINDING)
    }
    with connect(MIGRATOR) as conn:
        out["storage_evidence"] = evidence(storage.install(conn))
    stage("3-storage", out)
    out["adverse-storage"] = {
        "storage_again": attempt(storage.install),
        "isolation_without_roles": attempt(isolation.apply_isolation, BINDING),
        "row_security_before_isolation": attempt(row_security.apply_row_security, BINDING),
    }
    with psycopg.connect(dsn(), autocommit=True) as c:
        for s in isolation.administrator_statements(BINDING, DB):
            c.execute(s)
    out["adverse-roles"] = {
        "isolation_as_probe": attempt(isolation.apply_isolation, BINDING, role=PROBE),
    }
    with connect(MIGRATOR) as conn:
        r = isolation.apply_isolation(conn, BINDING)
        out["isolation_apply"] = {"digest": r.definition_sha256, "problems": list(r.problems)}
    stage("4-isolation", out)
    out["adverse-isolation"] = {"isolation_again": attempt(isolation.apply_isolation, BINDING)}
    with connect(MIGRATOR) as conn:
        r = row_security.dry_run(conn, BINDING)
        out["row_security_dry_run"] = {"digest": r.definition_sha256, "problems": list(r.problems)}
    with connect(MIGRATOR) as conn:
        r = row_security.apply_row_security(conn, BINDING)
        out["row_security_apply"] = {"digest": r.definition_sha256, "problems": list(r.problems)}
    stage("5-row-security", out)
    out["adverse-row-security"] = {
        "row_security_again": attempt(row_security.apply_row_security, BINDING),
        "storage_again": attempt(storage.install),
        "core_again": attempt(core_contract.install),
    }
    reset()
    with open(OUT, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True, default=str)


if __name__ == "__main__":
    main()
    del dataclasses
