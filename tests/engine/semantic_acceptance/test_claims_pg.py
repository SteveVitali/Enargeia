"""What a lineage manifest says of accepted assertions, judged over the rows that the act wrote, on
PostgreSQL. Each change here attaches support and has no assertion of its own."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.semantic_acceptance import AcceptedAssertion, read_accepted_assertion
from tests.support.canonical_commits import TENANT, CommitWorld, _staged
from tests.support.semantic_acceptance import RELATION_ID, STATUS_ID
from tests.support.semantic_eligibility import AssertionWorld
from tests.support.support_attachments import attach, support_act

pytestmark = pytest.mark.pg
Doc = dict[str, Any]


def read(conn: Any, identity: Any) -> AcceptedAssertion:
    found = read_accepted_assertion(conn, TENANT, identity)
    conn.rollback()
    assert found is not None
    return found


def judged(conn: Any, assertions: AssertionWorld, name: str, *edges: Doc, **members: Any) -> str:
    """The refusal of a change whose manifest has ``edges``, or nothing once it is accepted."""
    status = read(conn, STATUS_ID)
    roots = [status.ref.to_json(), read(conn, RELATION_ID).ref.to_json()]
    lineage = {"edges": list(edges), "roots": roots} | members
    proposal = attach(conn, assertions, status, "again", name=name, lineage=lineage)
    try:
        support_act(assertions).commit(conn, proposal, {}, tenant_id=TENANT)
    except CommitRefusal as refusal:
        assert CommitWorld(conn).count("engine_p2.support_attachment") == 0
        conn.rollback()
        return refusal.code
    return ""


def attached_to(parent: Doc, name: str) -> Doc:
    edge = copy.deepcopy(_staged()["lineage_manifest"][0]["edges"][0])
    child = {"kind": "SupportAttachment", "id": f"attachment-{name}", "version": "1",
             "digest": "0" * 64}  # fmt: skip
    return edge | {"child": child, "parent": parent, "role": "selection",
                   "dependency_kind": "negative_coverage"}  # fmt: skip


def test_a_manifest_of_a_change_without_assertions_is_judged(
    support_scopes: Callable[[], psycopg.Connection], assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    other = read(conn, RELATION_ID).ref.to_json()
    wrong = attached_to(other | {"digest": "0" * 64}, "wrong")
    assert judged(conn, assertions, "wrong", wrong) == "dependency_digest_differs"
    unknown = "labels not recorded"
    assert judged(conn, assertions, "unknown", unknown_influence_reason=unknown) == (
        "dependency_influence_unknown")  # fmt: skip
    never = attached_to(other | {"id": "never"}, "never")
    never_root = [other, other | {"id": "never"}]
    assert judged(conn, assertions, "never", never, roots=never_root) == "dependency_not_accepted"
    assert judged(conn, assertions, "exact", attached_to(other, "exact")) == ""


def test_what_an_accepted_assertion_rests_on_is_not_restated(
    support_scopes: Callable[[], psycopg.Connection], assertions: AssertionWorld
) -> None:
    conn = support_scopes()
    kept = _staged()["lineage_manifest"][0]["edges"]
    assert {e["child"]["id"] for e in kept} == {STATUS_ID.assertion_id, RELATION_ID.assertion_id}
    more = copy.deepcopy(kept[0]) | {"field_selectors": ["/nobody_said_so"]}
    assert judged(conn, assertions, "more", *kept, more) == "dependency_child_differs"
    assert judged(conn, assertions, "same", *kept) == ""
