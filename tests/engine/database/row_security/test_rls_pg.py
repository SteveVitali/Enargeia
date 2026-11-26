"""AC5/AC6 behaviour of the AM-02 policies under real NOSUPERUSER role connections (ADR-014).

Every bound runtime role (and the owner) holds test-only SELECT/INSERT/UPDATE/DELETE on every
table here, so RLS alone decides. Expectations:

* the writer (``validated_writer``) reaches tenantless rows only through AM-02: insert, select,
  update, never delete; every update stays in its current scope; with ``app.tenant_id='t1'`` it
  also sees t1 rows (the PUBLIC tenant policies) and never a t2 row;
* the owner (FORCE RLS) and every other runtime role never read, insert or update a tenantless
  row, even with privileges;
* the nine ``engine_p2`` tables are tenant-isolated for every role; a child row follows its
  parent's scope exactly (B17), and only the writer reaches tenantless engine rows (B18).

Disposable-container fixture evidence only (D-AMEND01-1, HUMAN-H101).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from psycopg import errors

from tests.engine.database.row_security.support import (
    D64,
    engine_delivery,
    query_session,
    receipt,
    validated_record,
)
from tests.support.postgres import Connection as Conn

pytestmark = pytest.mark.pg

RLS = errors.InsufficientPrivilege  # 42501: new row violates row-level security policy
NON_WRITERS = (
    "owner", "serving_gateway", "collector", "parser", "policy_controller",
    "billing_notice_worker", "support_operator", "agent_sandbox", "audit_reader",
)  # fmt: skip

# (table, key column, family index -> keys). Family 0 is tenantless, 1 is t1, 2 is t2.
NULLABLE = {
    "g2_contract.validated_record": ("storage_id", lambda i: [f"vr-{i}", f"vr-{i}r"]),
    "j1_contract.document": ("document_id", lambda i: [f"doc-{i}"]),
    "engine_p2.query_session": ("query_id", lambda i: [f"q{i}"]),
    "engine_p2.engine_delivery": ("delivery_id", lambda i: [f"d{i}"]),
}
CHILDREN = {
    "engine_p2.query_scope": ("query_id", lambda i: [f"q{i}"]),
    "engine_p2.query_result": ("query_id", lambda i: [f"q{i}"]),
    "engine_p2.query_page": ("query_id", lambda i: [f"q{i}"]),
    "engine_p2.engine_result": ("result_id", lambda i: [f"r{i}"]),
    "engine_p2.engine_result_part": ("result_id", lambda i: [f"r{i}"]),
    "engine_p2.engine_delivery_part": ("delivery_id", lambda i: [f"d{i}"]),
    "engine_p2.engine_delivery_receipt": ("receipt_id", lambda i: [f"rc{i}"]),
}
TENANTLESS = ("platform_contract.scope_head", "platform_contract.scope_revision",
              "platform_contract.record_version")  # fmt: skip


def keys(conn: Conn, table: str, column: str) -> list[str]:
    return sorted(r[0] for r in conn.execute(f"SELECT {column} FROM {table}".encode()))


def family(spec: tuple[str, Any], *indexes: int) -> list[str]:
    return sorted(k for i in indexes for k in spec[1](i))


def count(conn: Conn, table: str) -> int:
    row = conn.execute(f"SELECT count(*) FROM {table}".encode()).fetchone()
    return int(row[0]) if row else -1


def changed(conn: Conn, statement: str, *params: object) -> int:
    with conn.transaction(force_rollback=True):  # never commits to the shared world
        return conn.execute(statement.encode(), params or None).rowcount


def refused(conn: Conn, statement: str, *params: object, error: type[Exception] = RLS) -> None:
    with pytest.raises(error), conn.transaction():
        conn.execute(statement.encode(), params or None)


def document(conn: Conn, document_id: str, tenant: str | None, refs: int) -> None:
    conn.execute(
        "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        " body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        " SELECT %s, record_type, schema_uri, '{}', %s, %s, %s, %s, now()"
        " FROM j1_contract.schema_catalog WHERE record_type = 'G3.Principal'",
        (document_id, D64, tenant, f"vr-{refs}", f"vr-{refs}r"),
    )


# --- reads ------------------------------------------------------------------------------


def test_the_writer_without_context_sees_only_tenantless_rows(connect: Any) -> None:
    conn = connect("validated_writer")
    for table, spec in {**NULLABLE, **CHILDREN}.items():
        assert keys(conn, table, spec[0]) == family(spec, 0), table
    for table in TENANTLESS:
        assert count(conn, table) > 0, table


def test_the_writer_with_a_tenant_context_sees_that_tenant_and_tenantless_parents(
    connect: Any,
) -> None:
    conn = connect("validated_writer", "t1")
    for table, spec in NULLABLE.items():
        assert keys(conn, table, spec[0]) == family(spec, 0, 1), table
    for table, spec in CHILDREN.items():  # a child follows its parent's scope exactly
        assert keys(conn, table, spec[0]) == family(spec, 1), table


@pytest.mark.parametrize("tenant", [None, "t1"], ids=["no context", "t1"])
@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_never_see_tenantless_rows(
    connect: Any, who: str, tenant: str | None
) -> None:
    conn = connect(who, tenant)
    expected = (1,) if tenant else ()
    for table, spec in {**NULLABLE, **CHILDREN}.items():
        assert keys(conn, table, spec[0]) == family(spec, *expected), (who, table)
    for table in TENANTLESS:
        assert count(conn, table) == 0, (who, table)


# --- inserts ----------------------------------------------------------------------------


def test_the_writer_inserts_tenantless_rows_without_context(connect: Any) -> None:
    conn = connect("validated_writer")
    with conn.transaction(force_rollback=True):
        validated_record(conn, "vr-x", "F1.UseEvaluation", None)
        document(conn, "doc-x", None, refs=0)  # its guard reads tenantless records as the writer
        conn.execute("INSERT INTO platform_contract.scope_revision VALUES ('s2', 'v1', 0)")
        conn.execute("INSERT INTO platform_contract.scope_head VALUES ('s2', 'v1')")
        query_session(conn, "qx", None)
        engine_delivery(conn, "dx", "r0", "q0", None)
        conn.execute("INSERT INTO engine_p2.query_scope VALUES ('q0', 's2', 0, 0)")
        conn.execute(
            "INSERT INTO engine_p2.engine_result_part VALUES ('r0', 1, 'obj', %s, 0, 0, 'm')",
            (D64,),
        )
        receipt(conn, "rcx", "d0")
        assert "doc-x" in keys(conn, "j1_contract.document", "document_id")
        assert keys(conn, "engine_p2.query_scope", "scope_id") == ["s1", "s2"]


@pytest.mark.parametrize(
    "insert",
    [
        pytest.param(
            lambda c: validated_record(c, "vr-x", "F1.UseEvaluation", "t1"), id="validated_record"
        ),
        pytest.param(lambda c: document(c, "doc-x", "t1", refs=0), id="document"),
        pytest.param(lambda c: query_session(c, "qx", "t1"), id="query_session"),
        pytest.param(lambda c: engine_delivery(c, "dx", "r1", "q1", "t1"), id="engine_delivery"),
        pytest.param(
            lambda c: c.execute("INSERT INTO engine_p2.query_scope VALUES ('q1', 's2', 0, 0)"),
            id="query_scope",
        ),
        pytest.param(lambda c: receipt(c, "rcx", "d1"), id="engine_delivery_receipt"),
    ],
)
def test_the_writer_without_context_cannot_insert_tenant_rows(
    connect: Any, insert: Callable[[Conn], object]
) -> None:
    conn = connect("validated_writer")
    with pytest.raises(RLS), conn.transaction():
        insert(conn)


@pytest.mark.parametrize(
    "insert",
    [
        pytest.param(
            lambda c: validated_record(c, "vr-x", "F1.UseEvaluation", "t2"), id="validated_record"
        ),
        pytest.param(lambda c: document(c, "doc-x", "t2", refs=0), id="document"),
        pytest.param(lambda c: query_session(c, "qx", "t2"), id="query_session"),
        pytest.param(lambda c: engine_delivery(c, "dx", "r2", "q2", "t2"), id="engine_delivery"),
        pytest.param(
            lambda c: c.execute("INSERT INTO engine_p2.query_scope VALUES ('q2', 's2', 0, 0)"),
            id="query_scope-of-t2",
        ),
        pytest.param(
            lambda c: c.execute("INSERT INTO engine_p2.query_scope VALUES ('q0', 's2', 0, 0)"),
            id="query_scope-of-a-tenantless-parent",
        ),
        pytest.param(lambda c: receipt(c, "rcx", "d2"), id="engine_delivery_receipt"),
        pytest.param(
            lambda c: c.execute(
                "INSERT INTO engine_p2.engine_result_part VALUES ('r2', 1, 'obj', %s, 0, 0, 'm')",
                (D64,),
            ),
            id="engine_result_part",
        ),
    ],
)
def test_the_writer_with_a_tenant_context_rejects_another_tenants_rows(
    connect: Any, insert: Callable[[Conn], object]
) -> None:
    """D-FUND03-4 oracle: private wrong-tenant inserts are rejected under the writer role."""
    conn = connect("validated_writer", "t1")
    with pytest.raises(RLS), conn.transaction():
        insert(conn)


def test_the_writer_with_a_tenant_context_inserts_its_own_and_tenantless_parent_rows(
    connect: Any,
) -> None:
    conn = connect("validated_writer", "t1")
    with conn.transaction(force_rollback=True):  # own tenant and tenantless parents are allowed
        validated_record(conn, "vr-x", "F1.UseEvaluation", "t1")
        validated_record(conn, "vr-y", "F1.UseEvaluation", None)
        query_session(conn, "qx", "t1")
        conn.execute("INSERT INTO engine_p2.query_scope VALUES ('q1', 's2', 0, 0)")
        receipt(conn, "rcx", "d1")


@pytest.mark.parametrize(
    "insert",
    [
        pytest.param(
            lambda c: validated_record(c, "vr-x", "F1.UseEvaluation", None), id="validated_record"
        ),
        pytest.param(
            lambda c: c.execute(
                "INSERT INTO platform_contract.scope_revision VALUES ('s2','v1',0)"
            ),
            id="scope_revision",
        ),
        pytest.param(lambda c: query_session(c, "qx", None), id="query_session"),
        pytest.param(lambda c: engine_delivery(c, "dx", "r0", "q0", None), id="engine_delivery"),
        pytest.param(
            lambda c: c.execute("INSERT INTO engine_p2.query_scope VALUES ('q0', 's2', 0, 0)"),
            id="query_scope",
        ),
        pytest.param(lambda c: receipt(c, "rcx", "d0"), id="engine_delivery_receipt"),
    ],
)
@pytest.mark.parametrize("tenant", [None, "t1"], ids=["no context", "t1"])
@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_cannot_insert_tenantless_rows(
    connect: Any, who: str, tenant: str | None, insert: Callable[[Conn], object]
) -> None:
    conn = connect(who, tenant)
    with pytest.raises(RLS), conn.transaction():
        insert(conn)


@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_cannot_insert_a_tenantless_document(
    connect: Any, who: str
) -> None:
    """With t1's context the document guard can read t1's records, so RLS is what refuses."""
    conn = connect(who, "t1")
    with pytest.raises(RLS), conn.transaction():
        document(conn, "doc-x", None, refs=1)


# --- updates ----------------------------------------------------------------------------

MUTABLE = (  # (table, key column, a mutable assignment)
    ("g2_contract.validated_record", "storage_id", "storage_revision = storage_revision + 1"),
    ("engine_p2.query_session", "query_id", "result_state = 'expired'"),
    ("engine_p2.engine_delivery", "delivery_id", "prepared_at = prepared_at"),
)


def test_the_writer_updates_tenantless_rows_in_place_without_context(connect: Any) -> None:
    conn = connect("validated_writer")
    for table, key, assignment in MUTABLE:
        first = "vr-0" if "validated" in table else f"{key[0]}0"
        assert changed(conn, f"UPDATE {table} SET {assignment} WHERE {key} = %s", first) == 1
    assert changed(conn, "UPDATE platform_contract.scope_head SET scope_version = 'v2'") == 1
    assert changed(conn, "UPDATE engine_p2.query_scope SET policy_epoch_at_creation = 1") == 1
    # The policy permits the UPDATE; the canonical immutability triggers still deny it.
    for table in ("j1_contract.document", "platform_contract.record_version"):
        refused(conn, f"UPDATE {table} SET body = body", error=errors.RaiseException)
    conn.rollback()


def test_the_writer_never_moves_a_row_out_of_its_scope(connect: Any) -> None:
    bare, scoped = connect("validated_writer"), connect("validated_writer", "t1")
    for table, key, _ in MUTABLE:
        k = "vr-{}" if "validated" in table else key[0] + "{}"
        update = f"UPDATE {table} SET tenant_id = %s WHERE {key} = %s"
        refused(bare, update, "t1", k.format(0))  # null -> t1
        refused(scoped, update, None, k.format(1))  # t1 -> null
        refused(scoped, update, "t2", k.format(1))  # t1 -> t2
        assert changed(scoped, update, "t1", k.format(1)) == 1  # t1 -> t1 is allowed
        for target in (k.format(2), k.format(0)):  # t2 and tenantless rows: filtered, no error
            assert changed(scoped, update, "t1", target) == 0
            assert (
                changed(scoped, f"UPDATE {table} SET {key} = {key} WHERE {key} = %s", target) == 0
            )
        assert changed(bare, update, None, k.format(1)) == 0  # t1 row invisible without context
        row = scoped.execute(
            f"SELECT tenant_id FROM {table} WHERE {key} = %s".encode(), (k.format(0),)
        ).fetchone()
        assert row == (None,), table  # the tenantless row is still tenantless
    move = "UPDATE engine_p2.query_scope SET query_id = %s WHERE query_id = %s"
    refused(bare, move, "q1", "q0")
    refused(scoped, move, "q0", "q1")
    refused(scoped, move, "q2", "q1")
    assert changed(scoped, move, "q2", "q2") == 0
    unchanged = connect("validated_writer", "t1")
    assert keys(unchanged, "engine_p2.query_session", "query_id") == ["q0", "q1"]


@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_update_no_tenantless_row(connect: Any, who: str) -> None:
    conn = connect(who, "t1")
    for table, key, assignment in MUTABLE:
        first = "vr-0" if "validated" in table else f"{key[0]}0"
        assert changed(conn, f"UPDATE {table} SET {assignment} WHERE {key} = %s", first) == 0
    for statement, reachable in (
        ("UPDATE platform_contract.scope_head SET scope_id = scope_id WHERE true", 0),
        ("UPDATE platform_contract.scope_revision SET scope_id = scope_id WHERE true", 0),
        # 0 rows, so immutability never fires
        ("UPDATE platform_contract.record_version SET body = body WHERE true", 0),
        ("UPDATE j1_contract.document SET body = body WHERE tenant_id IS NULL", 0),
        # only t1's child row (q1) is reachable
        ("UPDATE engine_p2.query_scope SET scope_id = scope_id WHERE true", 1),
    ):
        assert changed(conn, statement) == reachable, statement
    move = "UPDATE engine_p2.query_session SET tenant_id = 't2' WHERE query_id = 'q1'"
    refused(conn, move)
    refused(conn, "UPDATE engine_p2.query_scope SET query_id = 'q2' WHERE query_id = 'q1'")


@pytest.mark.parametrize(
    "insert",
    [
        pytest.param(lambda c: query_session(c, "qx", "t2"), id="query_session"),
        pytest.param(lambda c: engine_delivery(c, "dx", "r2", "q2", "t2"), id="engine_delivery"),
        pytest.param(
            lambda c: c.execute("INSERT INTO engine_p2.query_scope VALUES ('q2', 's2', 0, 0)"),
            id="query_scope",
        ),
        pytest.param(lambda c: receipt(c, "rcx", "d2"), id="engine_delivery_receipt"),
        pytest.param(
            lambda c: c.execute(
                "INSERT INTO engine_p2.engine_result_part VALUES ('r2', 1, 'obj', %s, 0, 0, 'm')",
                (D64,),
            ),
            id="engine_result_part",
        ),
    ],
)
@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_cannot_insert_another_tenants_engine_rows(
    connect: Any, who: str, insert: Callable[[Conn], object]
) -> None:
    conn = connect(who, "t1")
    with pytest.raises(RLS), conn.transaction():
        insert(conn)


@pytest.mark.parametrize("who", NON_WRITERS)
def test_the_owner_and_other_roles_cannot_write_another_tenants_engine_rows(
    connect: Any, who: str
) -> None:
    conn = connect(who, "t1")
    for statement in (  # another tenant's engine rows are filtered, never touched
        "UPDATE engine_p2.query_scope SET policy_epoch_at_creation = 1 WHERE query_id = 'q2'",
        "UPDATE engine_p2.engine_delivery_receipt SET bytes_observed = 1 WHERE delivery_id = 'd2'",
        "DELETE FROM engine_p2.query_session WHERE query_id = 'q2'",
        "DELETE FROM engine_p2.engine_result_part WHERE result_id = 'r2'",
    ):
        assert changed(conn, statement) == 0, statement
    with conn.transaction(force_rollback=True):  # own-tenant engine rows are writable
        query_session(conn, "qx", "t1")
        conn.execute("INSERT INTO engine_p2.query_scope VALUES ('q1', 's2', 0, 0)")
        receipt(conn, "rcx", "d1")


# --- deletes ----------------------------------------------------------------------------


def test_the_writer_deletes_no_tenantless_row(connect: Any) -> None:
    """No AM-02 policy permits DELETE of a tenantless row; children of tenantless parents are
    protected by the restrictive writer DELETE policy (their parent-join policy covers ALL)."""
    conn = connect("validated_writer")
    tables = (*NULLABLE, *CHILDREN, *TENANTLESS)
    before = {t: count(conn, t) for t in tables}
    assert all(before.values())
    for table in tables:
        assert changed(conn, f"DELETE FROM {table}") == 0, table
    assert {t: count(conn, t) for t in tables} == before
    scoped = connect("validated_writer", "t1")
    for table in NULLABLE:
        assert changed(scoped, f"DELETE FROM {table} WHERE tenant_id IS NULL") == 0, table
    for table, spec in CHILDREN.items():
        column, ids = spec
        assert changed(scoped, f"DELETE FROM {table} WHERE {column} = ANY(%s)", ids(0)) == 0
