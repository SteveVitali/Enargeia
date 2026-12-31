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
from engine.semantic_acceptance.accepted_rows import semantic_digest
from tests.support.accepted_group import AcceptedGroup
from tests.support.canonical_commits import TENANT, refingerprint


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
    ],
)  # fmt: skip
def test_an_index_that_contradicts_the_body_is_said(group: AcceptedGroup, changes: Any) -> None:
    group.rows[0] |= changes
    assert code_of(group) == "accepted_index_differs"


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


def test_a_group_without_semantic_content_holds_no_assertion(group: AcceptedGroup) -> None:
    """A native handle plan is another owner's content."""
    plan = copy.deepcopy(group.kept["A"])
    plan["effect"]["proposed_content_manifest"]["kind"] = "NativeHandlePlan"
    group.kept = dict.fromkeys(group.kept, refingerprint(plan))
    group.rows = []
    assert read(group) == ()
