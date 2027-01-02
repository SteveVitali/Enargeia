"""The exact accepted envelope against D201's own examples (AC1). This reads two published
examples; it is not the composed two-scope trace, which DATA02F owns."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_acceptance.accepted_rows import semantic_digest
from engine.semantic_acceptance.envelopes import envelope_of, stated_retention
from tests.support.canonical_commits import accepted_proposal, d201_example


def rebuilt(example: dict[str, Any], **changes: Any) -> dict[str, Any]:
    cut = example["knowledge_commit"]
    given: dict[str, Any] = {
        "identity": AssertionIdentity(example["assertion_id"], example["version"]),
        "proposal": example["proposal"], "cut": (cut["scope_id"], cut["sequence"]),
        "group_id": example["acceptance_group_id"],
        "retention": VersionRef.from_json(example["retention_ref"]),
    }  # fmt: skip
    return envelope_of(**(given | changes))


@pytest.mark.parametrize("index", [10, 11])
def test_a_published_envelope_is_rebuilt_member_by_member(index: int) -> None:
    example = d201_example(index)["instance"]
    assert rebuilt(example) == example


def test_each_digest_covers_exactly_its_subject() -> None:
    """Acceptance facts change the record, never the assertion; a changed proposal changes both."""
    example = d201_example(10)["instance"]
    later = rebuilt(example, cut=("A", 3))
    assert later["semantic_digest"] == example["semantic_digest"]
    assert later["record_digest"] != example["record_digest"]
    changed = copy.deepcopy(example["proposal"])
    changed["polarity"] = "denies"
    other = rebuilt(example, proposal=changed)
    assert other["semantic_digest"] != example["semantic_digest"]
    assert other["record_digest"] != example["record_digest"]
    renamed = AssertionIdentity("another", "1")
    assert semantic_digest(renamed, example["proposal"]) != example["semantic_digest"]


def test_a_proposal_the_codec_cannot_state_exactly_has_no_digest() -> None:
    example = d201_example(10)["instance"]
    rounded = example["proposal"] | {"polarity": 0.1}
    with pytest.raises(CommitRefusal, match="assertion_not_exact"):
        semantic_digest(AssertionIdentity("a", "1"), rounded)


def test_an_envelope_outside_the_contract_is_refused() -> None:
    example = d201_example(10)["instance"]
    with pytest.raises(CommitRefusal, match="envelope_invalid"):
        rebuilt(example, proposal=example["proposal"] | {"polarity": "maybe"})


def test_retention_is_the_store_bindings_own() -> None:
    proposal = accepted_proposal()
    assert stated_retention(proposal, "A") == ("scenario-retention", "1")
    bindings = proposal["attempt"]["participants"][0]["current_policy_bindings"]
    for binding in bindings:
        if binding["gate_act"] != "store":
            binding["retention_ref"]["id"] = "of-another-act"
    assert stated_retention(proposal, "A") == ("scenario-retention", "1")
    bindings[:] = [b for b in bindings if b["gate_act"] != "store"]
    with pytest.raises(CommitRefusal, match="retention_not_one"):
        stated_retention(proposal, "A")
