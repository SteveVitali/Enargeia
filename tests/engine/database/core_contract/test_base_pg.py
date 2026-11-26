"""AC1/AC2 in isolated PostgreSQL 18: the base realizes exactly its declared objects, grants
nothing, advertises no installation and fails closed as an incomplete installation."""

from __future__ import annotations

import re
from typing import Any

import psycopg
import pytest

from engine.database.catalog_inventory import (
    COMPLETENESS_GUARDS,
    IncompleteInstallationError,
    catalog_interface,
    catalog_objects,
    declared_objects,
    missing_completeness_guards,
    refuse_incomplete_installation,
)
from engine.database.core_contract import BASE, load_base
from tests.support.database.base_fragment import BaseApplicationError, apply_base_fragment

pytestmark = pytest.mark.pg

Conn = psycopg.Connection[Any]


def rows(conn: Conn, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params or None).fetchall()


def test_server_is_the_designed_postgresql_major(base_conn: Conn) -> None:
    assert base_conn.info.server_version // 10000 == BASE.postgres_major


def test_catalog_realizes_exactly_the_declared_objects(base_conn: Conn) -> None:
    """No extra table, view, function, trigger, policy or marker; nothing missing."""
    assert catalog_objects(base_conn) == declared_objects(load_base().statements)


def test_every_policy_is_the_tenant_guc_predicate(base_conn: Conn) -> None:
    tenant_guc = "(tenant_id = NULLIF(current_setting('app.tenant_id'::text, true), ''::text))"
    policies = rows(
        base_conn,
        "SELECT schemaname, tablename, policyname, permissive, roles, cmd, qual, with_check"
        " FROM pg_policies",
    )
    assert policies
    for schema, table, name, permissive, roles, cmd, qual, with_check in policies:
        assert (permissive, roles, cmd) == ("PERMISSIVE", ["public"], "ALL"), name
        assert qual.replace("(tenant_id)::text", "tenant_id") == tenant_guc, (table, qual)
        if (schema, table) == ("g2_contract", "validated_record"):
            assert (name, with_check) == ("validated_reader_scope", None)
        else:
            assert name == "tenant_isolation"
            assert with_check == qual


def test_original_alter_effects_are_in_place(base_conn: Conn) -> None:
    def constraint(table: str, contype: str) -> list[str]:
        return [
            r[0]
            for r in rows(
                base_conn,
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint"
                " WHERE conrelid = %s::regclass AND contype = %s ORDER BY 1",
                table,
                contype,
            )
        ]

    assert "UNIQUE (provider_object_id)" not in constraint("g2_contract.subscription", "u")
    assert "UNIQUE (realm_id, provider_object_id)" in constraint("g2_contract.subscription", "u")
    assert constraint("g2_contract.provider_receipt", "p") == ["PRIMARY KEY (realm_id, event_id)"]
    (nullable,) = rows(
        base_conn,
        "SELECT is_nullable FROM information_schema.columns"
        " WHERE table_schema='j1_contract' AND table_name='evaluation_readout'"
        " AND column_name='policy_id'",
    )
    assert nullable == ("YES",)


def test_cyclic_and_commit_foreign_keys_are_deferred(base_conn: Conn) -> None:
    deferred = {
        (table, definition)
        for table, definition in rows(
            base_conn,
            "SELECT conrelid::regclass::text, pg_get_constraintdef(oid) FROM pg_constraint"
            " WHERE contype='f' AND condeferrable AND condeferred",
        )
    }
    assert {table for table, _ in deferred} == {
        "g2_contract.validated_record",
        "j1_contract.root_budget",
        "j1_contract.job",
        "j1_contract.control_mirror",
    }
    assert any("REFERENCES j1_contract.root_budget" in d for t, d in deferred if t.endswith("job"))
    assert any("REFERENCES j1_contract.job" in d for t, d in deferred if t.endswith("root_budget"))


def test_schema_catalog_holds_exactly_the_inserted_record_types(base_conn: Conn) -> None:
    inserted = {
        m.group(1)
        for s in load_base().statements
        if (m := re.match(r"INSERT INTO g2_contract\.schema_catalog VALUES \('([^']+)'", s.text))
    }
    stored = {r[0] for r in rows(base_conn, "SELECT record_type FROM g2_contract.schema_catalog")}
    assert stored == inserted


def test_no_runtime_grants_exist(base_conn: Conn, base_db: Any) -> None:
    """Effective ACLs (NULL = built-in defaults) grant nothing but the owner's rights, except
    PostgreSQL's default PUBLIC USAGE on types, which the original does not revoke and which is
    unreachable because schema USAGE is revoked (next test)."""
    grants = rows(
        base_conn,
        """
        WITH objects(kind, name, acl, owner) AS (
          SELECT 'schema', nspname::text, coalesce(nspacl, acldefault('n', nspowner)), nspowner
            FROM pg_namespace WHERE nspname IN ('g2_contract','j1_contract')
          UNION ALL SELECT 'relation', c.oid::regclass::text,
            coalesce(relacl, acldefault(
              (CASE WHEN relkind='S' THEN 's' ELSE 'r' END)::"char", relowner)),
            relowner FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname IN ('g2_contract','j1_contract')
          UNION ALL SELECT 'function', p.oid::regprocedure::text,
            coalesce(proacl, acldefault('f', proowner)), proowner
            FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname IN ('g2_contract','j1_contract')
          UNION ALL SELECT 'type', t.oid::regtype::text,
            coalesce(typacl, acldefault('T', typowner)), typowner
            FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
            WHERE n.nspname IN ('g2_contract','j1_contract')
        )
        SELECT o.kind, o.name, a.grantee, a.privilege_type
        FROM objects o, LATERAL aclexplode(o.acl) a WHERE a.grantee <> o.owner
        """,
    )
    owners = rows(
        base_conn,
        "SELECT DISTINCT nspowner::regrole::text FROM pg_namespace"
        " WHERE nspname IN ('g2_contract','j1_contract')",
    )
    assert owners == [(base_db.migrator,)]
    assert grants, "expected the default PUBLIC USAGE on types"
    assert {(kind, grantee, privilege) for kind, _, grantee, privilege in grants} == {
        ("type", 0, "USAGE")  # grantee 0 is PUBLIC
    }
    assert rows(base_conn, "SELECT count(*) FROM pg_default_acl") == [(0,)]


def test_unrelated_role_and_public_have_no_access(base_conn: Conn, base_db: Any) -> None:
    objects = catalog_objects(base_conn)
    for role in (base_db.probe, "public"):
        for schema in ("g2_contract", "j1_contract"):
            for privilege in ("USAGE", "CREATE"):
                assert rows(
                    base_conn, "SELECT has_schema_privilege(%s, %s, %s)", role, schema, privilege
                ) == [(False,)]
        for table in objects.tables:
            assert rows(
                base_conn,
                "SELECT has_any_column_privilege(%s, %s, 'SELECT,INSERT,UPDATE,REFERENCES')"
                " OR has_table_privilege(%s, %s, 'DELETE,TRUNCATE,TRIGGER')",
                role,
                table,
                role,
                table,
            ) == [(False,)], (role, table)
    for (signature,) in rows(
        base_conn,
        "SELECT p.oid::regprocedure::text FROM pg_proc p JOIN pg_namespace n"
        " ON n.oid=p.pronamespace WHERE n.nspname='j1_contract'",
    ):
        for role in (base_db.probe, "public"):
            assert rows(
                base_conn, "SELECT has_function_privilege(%s, %s, 'EXECUTE')", role, signature
            ) == [(False,)], (role, signature)
    base_conn.execute(f'SET ROLE "{base_db.probe}"'.encode())
    with pytest.raises(psycopg.errors.InsufficientPrivilege), base_conn.transaction():
        base_conn.execute("SELECT 1 FROM g2_contract.tenant")


def test_nothing_advertises_installation_or_readiness(base_conn: Conn) -> None:
    assert rows(
        base_conn,
        "SELECT count(*) FROM pg_description d JOIN pg_namespace n ON d.objoid = n.oid"
        " AND d.classoid = 'pg_namespace'::regclass WHERE n.nspname LIKE '%contract'",
    ) == [(0,)]
    assert rows(
        base_conn,
        "SELECT count(*) FROM pg_description d JOIN pg_class c ON d.objoid = c.oid"
        " JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname LIKE '%contract'",
    ) == [(0,)]
    with pytest.raises(IncompleteInstallationError) as refusal:
        refuse_incomplete_installation(base_conn)
    assert refusal.value.missing == COMPLETENESS_GUARDS
    assert missing_completeness_guards(base_conn) == COMPLETENESS_GUARDS


def test_guard_probe_reads_the_live_catalog(base_conn: Conn) -> None:
    """The probe is not a constant: a present tail object leaves the missing list."""
    base_conn.execute("CREATE TABLE j1_contract.schema_catalog (record_type text)")
    missing = missing_completeness_guards(base_conn)
    assert COMPLETENESS_GUARDS[0] not in missing
    assert missing == COMPLETENESS_GUARDS[1:]
    with pytest.raises(IncompleteInstallationError):
        refuse_incomplete_installation(base_conn)


def test_apply_runs_every_statement_into_an_empty_database(
    base_empty_conn: tuple[Conn, str],
) -> None:
    conn, _owner = base_empty_conn
    assert missing_completeness_guards(conn) == COMPLETENESS_GUARDS
    apply_base_fragment(conn)
    assert catalog_objects(conn) == declared_objects(load_base().statements)


def test_failed_apply_leaves_nothing_after_rollback(base_empty_conn: tuple[Conn, str]) -> None:
    conn, _owner = base_empty_conn
    conn.execute("CREATE SCHEMA j1_contract")
    j1_create = next(
        s for s in load_base().statements if s.text.endswith("\nCREATE SCHEMA j1_contract;")
    )
    with pytest.raises(BaseApplicationError, match=f"statement {j1_create.ordinal} "):
        apply_base_fragment(conn)
    conn.rollback()
    assert (
        rows(
            conn, "SELECT nspname FROM pg_namespace WHERE nspname IN ('g2_contract','j1_contract')"
        )
        == []
    )


def test_reapplying_onto_the_base_fails_closed(base_conn: Conn) -> None:
    with pytest.raises(BaseApplicationError, match="statement 1 "):
        apply_base_fragment(base_conn)


def test_apply_refuses_autocommit(pg_cluster: Any, base_db: Any) -> None:
    with pg_cluster.connect(base_db.name) as conn:
        conn.autocommit = True
        with pytest.raises(BaseApplicationError, match="autocommit"):
            apply_base_fragment(conn)


def test_type_and_constraint_interface_snapshot(base_conn: Conn) -> None:
    """AC3: the published interface covers every column, constraint and domain of the base."""
    interface = catalog_interface(base_conn)
    tables = catalog_objects(base_conn).tables
    assert {k.split(":", 1)[1].rsplit(".", 1)[0] for k in interface if k.startswith("column:")} == (
        tables
    )
    assert interface["column:j1_contract.document.document_id"] == "g2_contract.nonempty NOT NULL"
    assert interface["domain:g2_contract.sha256"] == "text"
    assert "DEFERRABLE INITIALLY DEFERRED" in next(
        v for k, v in interface.items()
        if k.startswith("constraint:j1_contract.job.") and "root_budget" in v
    )  # fmt: skip
    assert "constraint:g2_contract.subscription.subscription_provider_object_id_key" not in (
        interface
    )


def test_interface_snapshot_detects_a_changed_constraint(base_conn: Conn) -> None:
    before = catalog_interface(base_conn)
    base_conn.execute("ALTER TABLE g2_contract.tenant ADD CONSTRAINT probe CHECK (state <> 'x')")
    after = catalog_interface(base_conn)
    assert set(after) - set(before) == {"constraint:g2_contract.tenant.probe"}
    assert {k: v for k, v in after.items() if k in before} == before


def test_role_connections_survive_rollback_without_superuser(base_conn: Conn) -> None:
    """Harness invariant: rollback never returns a test connection to the superuser login."""
    base_conn.execute("SELECT 1")
    base_conn.rollback()
    row = base_conn.execute("SELECT current_setting('is_superuser'), current_user").fetchone()
    assert row is not None and row[0] == "off"
