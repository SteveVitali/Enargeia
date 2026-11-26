"""The exact AM-02 objects: declared table sets and the generated policy/RLS statements.

AM-02 (operator decisions B9, B15-B18; ADR-014) adds, on top of the exact AM-01 isolated storage
installation and without any grant, role, type, function or trigger:

* a writer-only path for tenantless (shared) rows, for the deployment role bound to the
  isolation step's ``validated_writer`` runtime function (``RoleBinding.role("validated_writer")``):
  - ``SHARED_WRITER_NULLABLE_TENANT`` (J1 tables with FORCE RLS and a nullable ``tenant_id``):
    tenantless-only SELECT/INSERT/UPDATE plus a RESTRICTIVE scope-preserving UPDATE policy;
  - ``SHARED_WRITER_TENANTLESS`` (``platform_contract`` tables with FORCE RLS, no ``tenant_id``
    and no installed policy): SELECT/INSERT/UPDATE with ``true``;
  - ``ENGINE_TENANT_TABLES`` (B18): the same four policies as the J1 tables;
* forced tenant RLS on the tenant-carrying ``engine_p2`` tables:
  - ``ENGINE_TENANT_TABLES``: ENABLE + FORCE and J1's tenant policy text (base line 454);
  - ``ENGINE_CHILD_TABLES`` (B17): ENABLE + FORCE and one parent-join policy. The subquery runs
    as the caller, so the parent's RLS carries through; it also requires the parent's tenant to
    equal the caller's current context, so a child row never moves between scopes (ADR-014).
    Because that policy covers every command and the writer sees tenantless parents (B18), each
    child also gets a RESTRICTIVE writer DELETE policy requiring a tenant context, so the writer
    never deletes a child of a tenantless parent (ADR-014, a deviation from B17's "+7").

No policy grants DELETE of a tenantless row. Policy expressions reference ``app.tenant_id``
exactly as J1 does.
Statements are plain SQL text; the only variable part is the writer identifier, which
``RoleBinding`` restricts to ``[a-z_][a-z0-9_]{0,62}`` and which is always double-quoted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from engine.database.isolation import RUNTIME_FUNCTIONS, RoleBinding

WRITER_FUNCTION: Final = "validated_writer"
TENANT_CONTEXT: Final = "nullif(current_setting('app.tenant_id', true),'')"

SHARED_WRITER_NULLABLE_TENANT: Final = (
    "g2_contract.evidence_projection",
    "g2_contract.serving_projection",
    "g2_contract.validated_record",
    "j1_contract.analytics_event",
    "j1_contract.document",
)
SHARED_WRITER_TENANTLESS: Final = tuple(
    f"platform_contract.{name}"
    for name in (
        "binding_head", "binding_successor", "binding_version", "case_version",
        "event_occurrence", "event_version", "mapping_predicate", "policy_vector",
        "policy_vector_member", "profile_registration", "profile_rule_registration",
        "profile_scope", "profile_semantic_binding", "public_identity", "public_projection",
        "publication", "publication_coverage", "publication_event_member",
        "publication_evidence", "publication_member", "record_dependency", "record_edge",
        "record_version", "schema_revision", "scope_head", "scope_revision",
        "semantic_definition", "semantic_head", "semantic_version",
    )
)  # fmt: skip
ENGINE_TENANT_TABLES: Final = ("engine_p2.engine_delivery", "engine_p2.query_session")


@dataclass(frozen=True, slots=True)
class ChildTable:
    """An ``engine_p2`` table that carries tenant data only through its parent row."""

    table: str
    column: str  # the child column naming the parent (a declared foreign key)
    parent: str
    parent_column: str  # the parent's key column


ENGINE_CHILD_TABLES: Final = (
    ChildTable("engine_p2.engine_delivery_part", "delivery_id", "engine_p2.engine_delivery",
               "delivery_id"),
    ChildTable("engine_p2.engine_delivery_receipt", "delivery_id", "engine_p2.engine_delivery",
               "delivery_id"),
    ChildTable("engine_p2.engine_result", "query_id", "engine_p2.query_session", "query_id"),
    # Via engine_result (itself a child), whose own policy carries the query_session scope.
    ChildTable("engine_p2.engine_result_part", "result_id", "engine_p2.engine_result",
               "result_id"),
    ChildTable("engine_p2.query_page", "query_id", "engine_p2.query_session", "query_id"),
    ChildTable("engine_p2.query_result", "query_id", "engine_p2.query_session", "query_id"),
    ChildTable("engine_p2.query_scope", "query_id", "engine_p2.query_session", "query_id"),
)  # fmt: skip
ENGINE_RLS_TABLES: Final = tuple(
    sorted((*ENGINE_TENANT_TABLES, *(c.table for c in ENGINE_CHILD_TABLES)))
)
WRITER_TABLES: Final = (
    *SHARED_WRITER_NULLABLE_TENANT,
    *SHARED_WRITER_TENANTLESS,
    *ENGINE_TENANT_TABLES,
)
AMENDED_SCHEMAS: Final = ("g2_contract", "j1_contract", "platform_contract", "engine_p2")

TENANT_POLICY: Final = "tenant_isolation"
CHILD_POLICY: Final = "parent_tenant_isolation"
WRITER_SELECT: Final = "shared_writer_select"
WRITER_INSERT: Final = "shared_writer_insert"
WRITER_UPDATE: Final = "shared_writer_update"
WRITER_UPDATE_SCOPE: Final = "shared_writer_update_scope"
WRITER_DELETE_SCOPE: Final = "shared_writer_delete_scope"


@dataclass(frozen=True, slots=True)
class PolicyObject:
    """One declared AM-02 policy, as ``pg_policies`` keys it."""

    table: str
    name: str
    permissive: bool
    command: str  # SELECT | INSERT | UPDATE | DELETE | ALL
    writer_only: bool  # TO the bound writer; otherwise TO PUBLIC


def _q(identifier: str) -> str:
    return '"' + identifier + '"'


def _writer_policies(table: str, w: str, nullable: str | None) -> list[tuple[PolicyObject, str]]:
    """The writer path; ``nullable`` is the tenant column, ``None`` for tenantless tables."""
    row = "true" if nullable is None else f"({nullable} IS NULL)"
    out = [
        (PolicyObject(table, WRITER_SELECT, True, "SELECT", True),
         f"CREATE POLICY {WRITER_SELECT} ON {table} AS PERMISSIVE FOR SELECT TO {w}"
         f" USING {_p(row)};"),
        (PolicyObject(table, WRITER_INSERT, True, "INSERT", True),
         f"CREATE POLICY {WRITER_INSERT} ON {table} AS PERMISSIVE FOR INSERT TO {w}"
         f" WITH CHECK {_p(row)};"),
        (PolicyObject(table, WRITER_UPDATE, True, "UPDATE", True),
         f"CREATE POLICY {WRITER_UPDATE} ON {table} AS PERMISSIVE FOR UPDATE TO {w}"
         f" USING {_p(row)} WITH CHECK {_p(row)};"),
    ]  # fmt: skip
    if nullable is not None:
        scope = f"({nullable} IS NOT DISTINCT FROM {TENANT_CONTEXT})"
        out.append(
            (PolicyObject(table, WRITER_UPDATE_SCOPE, False, "UPDATE", True),
             f"CREATE POLICY {WRITER_UPDATE_SCOPE} ON {table} AS RESTRICTIVE FOR UPDATE TO {w}"
             f" USING {scope} WITH CHECK {scope};")
        )  # fmt: skip
    return out


def _p(expression: str) -> str:
    return expression if expression.startswith("(") else f"({expression})"


def _rls(table: str) -> list[str]:
    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;",
    ]


def child_expression(child: ChildTable) -> str:
    """Visible/writable iff the parent row is visible to the caller (its RLS applies to this
    subquery) and the parent's tenant is the caller's current context (scope preserving)."""
    name = child.table.split(".", 1)[1]
    scope = ""
    if child.parent in ENGINE_TENANT_TABLES:
        scope = f" AND p.tenant_id IS NOT DISTINCT FROM {TENANT_CONTEXT}"
    return (
        f"(EXISTS (SELECT 1 FROM {child.parent} p"
        f" WHERE p.{child.parent_column} = {name}.{child.column}{scope}))"
    )


def declared_objects(binding: RoleBinding) -> tuple[tuple[PolicyObject, ...], tuple[str, ...]]:
    """``(policies, statements)`` in execution order. Policies: 131; ALTER TABLE: 18."""
    w = _q(binding.role(WRITER_FUNCTION))
    pairs: list[tuple[PolicyObject, str]] = []
    statements: list[str] = []

    def add(items: list[tuple[PolicyObject, str]]) -> None:
        pairs.extend(items)
        statements.extend(s for _, s in items)

    for table in SHARED_WRITER_NULLABLE_TENANT:
        add(_writer_policies(table, w, "tenant_id"))
    for table in SHARED_WRITER_TENANTLESS:
        add(_writer_policies(table, w, None))
    tenant = f"(tenant_id = {TENANT_CONTEXT})"
    for table in ENGINE_TENANT_TABLES:
        statements.extend(_rls(table))
        add(
            [
                (
                    PolicyObject(table, TENANT_POLICY, True, "ALL", False),
                    f"CREATE POLICY {TENANT_POLICY} ON {table} USING {tenant} WITH CHECK {tenant};",
                )
            ]
        )
        add(_writer_policies(table, w, "tenant_id"))  # fmt: skip
    for child in ENGINE_CHILD_TABLES:
        statements.extend(_rls(child.table))
        expr = child_expression(child)
        add([(PolicyObject(child.table, CHILD_POLICY, True, "ALL", False),
              f"CREATE POLICY {CHILD_POLICY} ON {child.table} USING {expr} WITH CHECK {expr};"),
             (PolicyObject(child.table, WRITER_DELETE_SCOPE, False, "DELETE", True),
              f"CREATE POLICY {WRITER_DELETE_SCOPE} ON {child.table} AS RESTRICTIVE FOR DELETE"
              f" TO {w} USING ({TENANT_CONTEXT} IS NOT NULL);")])  # fmt: skip
    return tuple(p for p, _ in pairs), tuple(statements)


def removal_statements() -> tuple[str, ...]:
    """What the verifier runs inside a rolled-back savepoint to recover the pre-state."""
    out = [f"DROP POLICY IF EXISTS {p.name} ON {p.table};" for p in policy_keys()]
    for table in ENGINE_RLS_TABLES:
        out += [
            f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;",
            f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;",
        ]
    return tuple(out)


def policy_keys() -> tuple[PolicyObject, ...]:
    """The declared policies; table, name and command do not depend on the role names."""
    return declared_objects(RoleBinding({f: f"any_{f}" for f in RUNTIME_FUNCTIONS}))[0]


__all__ = [
    "AMENDED_SCHEMAS",
    "CHILD_POLICY",
    "ENGINE_CHILD_TABLES",
    "ENGINE_RLS_TABLES",
    "ENGINE_TENANT_TABLES",
    "SHARED_WRITER_NULLABLE_TENANT",
    "SHARED_WRITER_TENANTLESS",
    "TENANT_CONTEXT",
    "TENANT_POLICY",
    "WRITER_DELETE_SCOPE",
    "WRITER_FUNCTION",
    "WRITER_INSERT",
    "WRITER_SELECT",
    "WRITER_TABLES",
    "WRITER_UPDATE",
    "WRITER_UPDATE_SCOPE",
    "ChildTable",
    "PolicyObject",
    "child_expression",
    "declared_objects",
    "policy_keys",
    "removal_statements",
]
