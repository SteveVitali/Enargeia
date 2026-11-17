"""AC4/AC-DISABLED offline: the declared AM-02 object list is exactly the contract's, plus the
B17/B18 additions and the restrictive child DELETE policies (ADR-014), and nothing else."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from engine.foundation import amend01
from engine.foundation.amend01 import (
    ENGINE_CHILD_TABLES,
    ENGINE_RLS_TABLES,
    ENGINE_TENANT_TABLES,
    SHARED_WRITER_NULLABLE_TENANT,
    SHARED_WRITER_TENANTLESS,
    declared_objects,
)
from engine.foundation.amend01.policies import removal_statements
from engine.foundation.fund03.isolation import RUNTIME_FUNCTIONS, RoleBinding

ROOT = Path(__file__).resolve().parents[4]
BINDING = RoleBinding({f: f"deploy_{f}" for f in RUNTIME_FUNCTIONS})
WRITER = '"deploy_validated_writer"'


def test_the_declared_table_sets_are_sorted_disjoint_and_sized_as_ruled() -> None:
    sets = (SHARED_WRITER_NULLABLE_TENANT, SHARED_WRITER_TENANTLESS, ENGINE_TENANT_TABLES)
    assert [len(s) for s in sets] == [5, 29, 2]
    assert all(list(s) == sorted(s) for s in sets)
    children = [c.table for c in ENGINE_CHILD_TABLES]
    assert children == sorted(children) and len(children) == 7
    every = [*sum(sets, ()), *children]
    assert len(every) == len(set(every))
    assert tuple(sorted((*ENGINE_TENANT_TABLES, *children))) == ENGINE_RLS_TABLES


def test_the_statements_are_exactly_the_declared_policies_and_rls_alters() -> None:
    policies, statements = declared_objects(BINDING)
    creates = [s for s in statements if s.startswith("CREATE POLICY ")]
    alters = [s for s in statements if s.startswith("ALTER TABLE ")]
    assert len(creates) == len(policies) == 131 and len(alters) == 18
    assert len(statements) == len(creates) + len(alters)
    per_table = Counter(p.table for p in policies)
    assert {per_table[t] for t in SHARED_WRITER_NULLABLE_TENANT} == {4}
    assert {per_table[t] for t in SHARED_WRITER_TENANTLESS} == {3}
    assert {per_table[t] for t in ENGINE_TENANT_TABLES} == {5}
    assert {per_table[c.table] for c in ENGINE_CHILD_TABLES} == {2}
    assert sorted(a.split()[2] for a in alters) == sorted(2 * list(ENGINE_RLS_TABLES))
    for table in ENGINE_RLS_TABLES:
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;" in alters
        assert f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;" in alters
    assert len({(p.table, p.name) for p in policies}) == len(policies)


def test_the_policy_text_is_the_contract_form() -> None:
    _, statements = declared_objects(BINDING)
    ctx = "nullif(current_setting('app.tenant_id', true),'')"
    document = [s for s in statements if " ON j1_contract.document " in s]
    assert document == [
        f"CREATE POLICY shared_writer_select ON j1_contract.document AS PERMISSIVE FOR SELECT TO"
        f" {WRITER} USING (tenant_id IS NULL);",
        f"CREATE POLICY shared_writer_insert ON j1_contract.document AS PERMISSIVE FOR INSERT TO"
        f" {WRITER} WITH CHECK (tenant_id IS NULL);",
        f"CREATE POLICY shared_writer_update ON j1_contract.document AS PERMISSIVE FOR UPDATE TO"
        f" {WRITER} USING (tenant_id IS NULL) WITH CHECK (tenant_id IS NULL);",
        f"CREATE POLICY shared_writer_update_scope ON j1_contract.document AS RESTRICTIVE FOR"
        f" UPDATE TO {WRITER} USING (tenant_id IS NOT DISTINCT FROM {ctx}) WITH CHECK (tenant_id"
        f" IS NOT DISTINCT FROM {ctx});",
    ]
    head = [s for s in statements if " ON platform_contract.scope_head " in s]
    assert head == [
        f"CREATE POLICY shared_writer_select ON platform_contract.scope_head AS PERMISSIVE FOR"
        f" SELECT TO {WRITER} USING (true);",
        f"CREATE POLICY shared_writer_insert ON platform_contract.scope_head AS PERMISSIVE FOR"
        f" INSERT TO {WRITER} WITH CHECK (true);",
        f"CREATE POLICY shared_writer_update ON platform_contract.scope_head AS PERMISSIVE FOR"
        f" UPDATE TO {WRITER} USING (true) WITH CHECK (true);",
    ]
    tenant = f"(tenant_id = {ctx})"
    assert (
        f"CREATE POLICY tenant_isolation ON engine_p2.query_session USING {tenant} WITH CHECK"
        f" {tenant};" in statements
    )
    child = "CREATE POLICY parent_tenant_isolation ON engine_p2."
    scope = next(s for s in statements if s.startswith(f"{child}query_scope "))
    assert "FROM engine_p2.query_session p WHERE p.query_id = query_scope.query_id" in scope
    assert f"p.tenant_id IS NOT DISTINCT FROM {ctx}" in scope
    part = next(s for s in statements if s.startswith(f"{child}engine_result_part "))
    join = "FROM engine_p2.engine_result p WHERE p.result_id = engine_result_part.result_id"
    assert join in part
    assert (
        "CREATE POLICY shared_writer_delete_scope ON engine_p2.query_scope AS RESTRICTIVE FOR"
        f" DELETE TO {WRITER} USING ({ctx} IS NOT NULL);" in statements
    )


def test_nothing_but_policies_and_rls_flags_is_declared() -> None:
    """No GRANT/REVOKE, role, BYPASSRLS, SECURITY DEFINER, type, function or trigger."""
    _, statements = declared_objects(BINDING)
    text = "\n".join((*statements, *removal_statements())).upper()
    words = ("GRANT", "REVOKE", "ROLE", "BYPASSRLS", "SECURITY DEFINER", "TYPE ", "FUNCTION",
             "TRIGGER", "DOMAIN", "OWNER", "EXTENSION")  # fmt: skip
    for word in words:
        assert word not in text, word
    alter = re.compile(r"ALTER TABLE engine_p2\.[a-z_]+ (ENABLE|FORCE) ROW LEVEL SECURITY;")
    for statement in statements:
        assert statement.startswith("CREATE POLICY ") or alter.fullmatch(statement), statement
    for_delete = [s for s in statements if "FOR DELETE" in s]
    assert all("AS RESTRICTIVE" in s for s in for_delete)  # DELETE is only ever restricted
    assert all(f"TO {WRITER}" in s for s in statements if " TO " in s)  # only ever the writer


def test_only_the_writer_identifier_varies_with_the_binding() -> None:
    other = RoleBinding({f: f"other_{f}" for f in RUNTIME_FUNCTIONS})
    a, b = declared_objects(BINDING)[1], declared_objects(other)[1]
    assert [s.replace(WRITER, "W") for s in a] == [
        s.replace('"other_validated_writer"', "W") for s in b
    ]
    assert not any("deploy_" in s.replace(WRITER, "") for s in a)


def test_removal_drops_exactly_the_declared_policies_and_rls_flags() -> None:
    policies, _ = declared_objects(BINDING)
    removal = removal_statements()
    drops = [s for s in removal if s.startswith("DROP POLICY IF EXISTS ")]
    assert sorted(drops) == sorted(
        f"DROP POLICY IF EXISTS {p.name} ON {p.table};" for p in policies
    )
    assert len(removal) - len(drops) == 18


def test_only_library_and_migration_entrypoints_are_published() -> None:
    """AC-DISABLED: no CLI, server, handler or writer process."""
    package = Path(amend01.__file__).parent
    assert not (package / "__main__.py").exists()
    assert {n for n in amend01.__all__ if n[0].islower()} == {
        "apply_amendment",
        "declared_objects",
        "dry_run",
        "policy_digest",
        "require_amended_installation",
        "verify_amended_installation",
    }
    source = "".join(p.read_text() for p in package.glob("*.py"))
    assert "GRANT " not in source  # no grant statement anywhere in the package
