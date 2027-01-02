"""A group is read back complete or refused, on scripted rows (ADR-286 §4). The accepted group is
the one D201 publishes."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentLimits
from engine.codec import owner_digest
from engine.semantic_acceptance import AssertionIdentity, read_accepted, read_accepted_assertion
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_acceptance.index_rows import receipt_of, receipt_ref, semantic_digest
from engine.semantic_acceptance.projection import (
    POINTERS,
    VALUE_COLUMNS,
    Projection,
    extent_columns,
    stated,
)
from tests.support.accepted_group import AcceptedGroup, written_row
from tests.support.canonical_commits import TENANT, refingerprint
from tests.support.change_cases import VALUES, decimal, literal, proposal
from tests.support.scripted_registry import ScriptedRegistry
from tests.support.semantic_eligibility import STATUS, AssertionWorld

ENTITY = {"kind": "entity", "id": "e", "identity_scope": "s",
          "type": {"id": "Permit", "version": "1"}}  # fmt: skip


@pytest.fixture
def group(monkeypatch: pytest.MonkeyPatch) -> AcceptedGroup:
    found = AcceptedGroup()
    found.install(monkeypatch)
    return found


def read(group: AcceptedGroup, **options: Any) -> Any:
    return read_accepted(group.conn, TENANT, group.group_id, **options)


def code_of(group: AcceptedGroup, **options: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        read(group, **options)
    assert caught.value.disposition == "unavailable"
    return caught.value.code


def test_the_published_group_is_read_whole(group: AcceptedGroup) -> None:
    found = read(group)
    assert [a.envelope() for a in found] == group.envelopes
    one = found[0]
    assert read_accepted_assertion(group.conn, TENANT, one.identity) == one
    assert read_accepted(group.conn, "t2", group.group_id) is None
    assert read_accepted_assertion(group.conn, "t2", one.identity) is None
    assert read_accepted_assertion(group.conn, TENANT, AssertionIdentity("none", "1")) is None


def test_a_missing_or_repeated_assertion_is_said(group: AcceptedGroup) -> None:
    kept = group.rows
    group.rows = kept[:1]
    assert code_of(group) == "accepted_rows_differ"
    group.rows = []
    assert code_of(group) == "accepted_rows_differ"
    group.rows = [*kept, kept[0]]
    assert code_of(group) == "accepted_rows_differ"
    twice = kept[0] | {"assertion_id": "another"}
    named = AssertionIdentity("another", twice["version"])
    digest = semantic_digest(named, twice["proposal_body"])
    twice |= {"semantic_digest": digest, "valid_extent_id": f"valid-extent:{digest}"}
    group.rows = [kept[0], twice]  # two, but one proposed assertion twice
    assert code_of(group) == "accepted_rows_differ"


def altered(row: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """The row with another body, every digest that goes with it made right."""
    body = row["proposal_body"] | changes
    digest = semantic_digest(AssertionIdentity(row["assertion_id"], row["version"]), body)
    return row | {"proposal_body": body, "semantic_digest": digest,
                  "valid_extent_id": f"valid-extent:{digest}"}  # fmt: skip


def test_a_body_that_is_not_the_contents_is_said(group: AcceptedGroup) -> None:
    group.rows[0] = altered(group.rows[0], polarity="denies")
    assert code_of(group) == "accepted_rows_differ"


def test_an_assertion_stands_in_its_owners_commit(group: AcceptedGroup) -> None:
    other = {"A": "B", "B": "A"}[group.rows[0]["scope_id"]]
    group.rows[0]["scope_id"] = other
    assert code_of(group) == "accepted_rows_differ"


@pytest.mark.parametrize(
    "changes",
    [
        {"mirrored": False}, {"mirrored": None}, {"text_value": "Issued"}, {"decimal_value": "1"},
        {"boolean_value": False}, {"object_id": "e"}, {"concept_id": "c"}, {"unit_id": "m2"},
        {"value_state": "unknown"}, {"support_state": "unresolved"}, {"conflict_group": "g"},
        {"projection_status": "lossless"}, {"projection_status": "unavailable"},
        {"projection_status": None}, {"valid_extent_id": None}, {"valid_extent_id": "another"},
        {"extent_bounds": "[)"}, {"extent_uncertainty_reason": None}, {"extent_shape": None},
        {"extent_timezone_basis": "UTC"}, {"extent_native_literal": "2026"},
    ],
)  # fmt: skip
def test_an_index_that_contradicts_the_body_is_said(group: AcceptedGroup, changes: Any) -> None:
    group.rows[0] |= changes
    assert code_of(group) == "accepted_index_differs"


HELD: Any = [
    *((kind, value, {}) for kind, value, _, (status, *_) in VALUES if status == "lossless"),
    ("decimal", decimal("7.50", quantity_scope="per-unit"), {}),
    ("object", None, {"object": ENTITY}),
]


def written(group: AcceptedGroup, assertions: AssertionWorld, kind: str, value: Any,
            **changes: Any) -> dict[str, Any]:  # fmt: skip
    """The first row of the group, written by the real writer for another body under the program
    and activation that the group's lineage manifest names."""
    one, registry = group.rows[0], ScriptedRegistry()
    identity = AssertionIdentity(one["assertion_id"], one["version"])
    under = {m: one["proposal_body"][m] for m in ("program_ref", "activation_ref")}
    body = proposal(assertions, kind, value, **(under | changes))
    connection: Any = registry
    write_assertion(connection, identity, body, (one["scope_id"], one["known_from"]),
                    Provenance("a" * 64, one["retention_ref"], "lineage-1"))  # fmt: skip
    group.rows[0] = written_row(registry.inserted, body)
    return group.rows[0]


def read_one(group: AcceptedGroup) -> Any:
    one = group.rows[0]
    identity = AssertionIdentity(one["assertion_id"], one["version"])
    return read_accepted_assertion(group.conn, TENANT, identity)


@pytest.mark.parametrize(("kind", "value", "changes"), HELD)
def test_an_assertion_whose_value_the_index_holds_is_read_back(
    group: AcceptedGroup, assertions: AssertionWorld, kind: str, value: Any, changes: Any
) -> None:
    row = written(group, assertions, kind, value, **changes)
    found = read_one(group)
    assert found.projection_status == "lossless"
    assert found.envelope()["proposal"] == row["proposal_body"]
    for column in [c for c in VALUE_COLUMNS if row[c] is not None]:
        group.rows[0] = row | {column: None}
        with pytest.raises(CommitRefusal, match="accepted_index_differs"):
            read_one(group)


def test_every_value_column_is_read_back_by_some_case() -> None:
    found = [stated({"value": value, "object": None} | changes) for _, value, changes in HELD]
    held = {c for one in found for c, v in one.columns.items() if v is not None}
    held |= {POINTERS[one.table][0] for one in found if one.table is not None}
    assert held == set(VALUE_COLUMNS) - {"geometry_id"}  # no rule projects a geometry


def test_an_index_row_holds_a_value_exactly_when_it_says_so(
    group: AcceptedGroup, assertions: AssertionWorld
) -> None:
    text = literal("text", value="Issued")
    row = written(group, assertions, "text", text)
    group.rows[0] = row | {"projection_status": "native_only"}  # and the value beside it
    with pytest.raises(CommitRefusal, match="accepted_index_differs"):
        read_one(group)
    group.rows[0] |= {"text_value": None}  # it says less than it could, under another's receipt
    with pytest.raises(CommitRefusal, match="accepted_index_differs"):
        read_one(group)
    registry_kept = Projection("native_only", "present", "the registry kept it out")
    receipt = receipt_of(row["semantic_digest"], "text", registry_kept,
                         extent_columns(row["proposal_body"]["valid_extent"]))  # fmt: skip
    group.rows[0] |= {"unknown_reason": registry_kept.reason,
                      "projection_receipt_ref": receipt_ref(receipt)}  # fmt: skip
    assert read_one(group).projection_status == "native_only"
    group.rows[0] = row
    unstated = copy.deepcopy(STATUS["valid_extent"]) | {"uncertainty_reason": None}
    row = written(group, assertions, "text", text, valid_extent=unstated)
    assert read_one(group).projection_status == "native_only"
    group.rows[0] = row | {"projection_status": "lossless", "text_value": "Issued"}
    with pytest.raises(CommitRefusal, match="accepted_index_differs"):  # the extent is missing
        read_one(group)


def test_a_stored_digest_or_retention_that_differs_is_said(group: AcceptedGroup) -> None:
    kept = dict(group.rows[0])
    group.rows[0] = kept | {"semantic_digest": "0" * 64}
    assert code_of(group) == "accepted_digest_differs"
    group.rows[0] = kept | {"retention_ref": "another"}
    assert code_of(group) == "accepted_retention_differs"
    group.retention = None
    assert code_of(group) == "retention_unregistered"


def test_a_retention_artifact_that_contradicts_itself_is_said(group: AcceptedGroup) -> None:
    named = {"kind": "retention_policy", "id": "scenario-retention", "version": "1"}
    body: Any = {"keep": "fixture", "artifact": named | {"digest": "0" * 64}}
    digest = owner_digest("logical-artifact/1", body).hex
    group.retention = (digest, "logical-artifact/1", body)
    assert read(group)[0].envelope()["retention_ref"]["digest"] == digest
    for wrong in (("d" * 64, body), (digest, body | {"keep": "for ever"}), (digest, {"keep": 0.5})):
        group.retention = (wrong[0], "logical-artifact/1", wrong[1])
        assert code_of(group) == "retention_artifact_differs"
        group.retention = (wrong[0], "fixture", wrong[1])  # a profile nobody can compute here
        assert read(group)[0].envelope()["retention_ref"]["digest"] == wrong[0]


def test_a_change_kept_by_fewer_scopes_or_differently_is_said(group: AcceptedGroup) -> None:
    whole = group.kept
    group.kept = {}
    assert code_of(group) == "accepted_change_missing"
    group.kept = {"A": whole["A"]}
    assert code_of(group) == "accepted_change_missing"
    another = copy.deepcopy(whole["B"])
    another["attempt"]["attempt_id"] = "another"
    group.kept = {"A": whole["A"], "B": another}
    assert code_of(group) == "accepted_change_differs"
    group.kept = {scope: body | {"fingerprint": "0" * 64} for scope, body in whole.items()}
    assert code_of(group) == "accepted_change_differs"
    named = copy.deepcopy(whole["A"])
    named["effect"]["group_id"] = "G-other"
    group.kept = dict.fromkeys(whole, refingerprint(named))
    assert code_of(group) == "accepted_change_differs"


def test_content_that_is_not_kept_leaves_the_group_unread(group: AcceptedGroup) -> None:
    content = next(k for k in group.artifacts if k[0] == "ContentManifest")
    assert code_of(group, limits=ContentLimits(max_items=1)) == "content_deferred_oversize"
    one = read(group)[0]
    del group.artifacts[content]
    assert code_of(group) == "content_unavailable"
    assert read_accepted_assertion(group.conn, TENANT, one.identity) == one


def test_content_that_is_not_what_its_digest_names_is_said(group: AcceptedGroup) -> None:
    """One assertion is gone from the content and from the rows; the digest column stays."""
    key = next(k for k in group.artifacts if k[0] == "ContentManifest")
    scope, uri, body = group.artifacts[key]
    less = copy.deepcopy(body)
    gone = less["assertion_effects"].pop()
    group.artifacts[key] = (scope, uri, less)
    group.rows = [r for r in group.rows if r["proposal_effect_id"] != gone["effect_id"]]
    assert code_of(group) == "content_digest_differs"


def test_an_allocation_that_is_not_the_contents_is_said(group: AcceptedGroup) -> None:
    key = next(k for k in group.artifacts if k[0] == "EffectAllocationManifest")
    scope, uri, body = group.artifacts[key]
    less = copy.deepcopy(body)
    less["allocations"].pop()
    group.artifacts[key] = (scope, uri, less)
    assert code_of(group) == "allocation_differs"


def test_a_group_without_semantic_content_holds_no_assertion(group: AcceptedGroup) -> None:
    """A native handle plan is another owner's content."""
    plan = copy.deepcopy(group.kept["A"])
    plan["effect"]["proposed_content_manifest"]["kind"] = "NativeHandlePlan"
    group.kept = dict.fromkeys(group.kept, refingerprint(plan))
    group.rows = []
    assert read(group) == ()
