"""AC2: a joinability proposal is a relation schema; an approved join contract reviews schema
admissibility only, separate from pair truth (C202 §2, §22, §23; fixture-verified)."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.review_decisions import ReviewRefusal
from tests.support.semantic_knowledge import AUTHOR, REALM, TENANT
from tests.support.semantic_proposals import ProposalsWorld

from .support import refused


def _contract(world: ProposalsWorld, **changes: Any) -> Any:
    join = world.create_join()
    review = world.review(join).document["artifact"]
    body = world.contract_body(join, review, **changes)
    return join, body


def _record(world: ProposalsWorld, body: Any) -> Any:
    return world.contracts.record(REALM, body, tenant_id=TENANT, actor="contract-writer",
                                  command_id=f"contract-{world.tick().isoformat()}",
                                  now=world.tick())  # fmt: skip


def test_the_journey_join_is_a_proposed_relation_schema(proposals: ProposalsWorld) -> None:
    state = proposals.create_join()
    assert state.lifecycle == "proposed"
    body = state.head.document()
    assert (body["cardinality"], body["temporal_predicate"]) == (
        "one_many", "explicit_source_relation"
    )  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"cardinality": "unknown"}, "cardinality_unknown_blocks_join"),
        ({"temporal_predicate": "unknown", "temporal_rule_ref": None},
         "temporal_unknown_blocks_join"),
        ({"namespace_evidence": []}, "key_authority_missing"),
        ({"right_key_components": ["related_permit_id", "issuer_code"]},
         "key_components_unpaired"),
        ({"temporal_rule_ref": None}, "temporal_rule_required"),
    ],
)  # fmt: skip
def test_unknown_cardinality_time_or_key_authority_blocks_a_proposed_join(
    proposals: ProposalsWorld, changes: dict[str, Any], code: str
) -> None:
    assert refused(lambda: proposals.create_join(proposals.join_body(**changes))).code == code


def test_an_opportunity_may_keep_its_unknowns_but_is_never_reviewable(
    proposals: ProposalsWorld,
) -> None:
    body = proposals.join_body(status="opportunity_only", cardinality="unknown",
                               temporal_predicate="unknown", temporal_rule_ref=None)  # fmt: skip
    state = proposals.create_join(body)
    assert state.lifecycle == "opportunity_only"
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(state)
    assert caught.value.code == "opportunity_not_reviewable"


def test_null_and_ambiguity_rules_must_be_rules_of_their_own_kind(
    proposals: ProposalsWorld,
) -> None:
    first_match = proposals.join_body(null_rule_ref=proposals.table["ambiguity-abstain"])
    assert refused(lambda: proposals.create_join(first_match)).code == "rule_wrong_kind"
    swapped = proposals.join_body(ambiguity_rule_ref=proposals.table["null-abstain"])
    assert refused(lambda: proposals.create_join(swapped)).code == "rule_wrong_kind"


def test_a_grain_profile_must_be_a_source_profile(proposals: ProposalsWorld) -> None:
    body = proposals.join_body(source_profile_refs=[proposals.table["permit-profile-1"]])
    assert refused(lambda: proposals.create_join(body)).code == "grain_not_source_profile"


def test_namespace_evidence_comes_from_a_source_profiles_view(proposals: ProposalsWorld) -> None:
    body = proposals.join_body()
    body["namespace_evidence"][0]["locator"] = "/content/definitions/elsewhere"
    assert refused(lambda: proposals.create_join(body)).code == "evidence_not_in_view"


def test_a_join_review_needs_an_independent_reviewer(proposals: ProposalsWorld) -> None:
    state = proposals.create_join()
    with pytest.raises(ReviewRefusal) as caught:
        proposals.review(state, reviewer=AUTHOR)
    assert caught.value.kind == "forbidden"


def test_an_approved_contract_is_schema_admissibility_only(proposals: ProposalsWorld) -> None:
    _, body = _contract(proposals)
    state = _record(proposals, body)
    assert state.lifecycle == "approved_schema"
    assert proposals.contracts.contract(REALM, state.record_id, tenant_id=TENANT) == state
    assert proposals.contracts.contract(REALM, state.record_id, tenant_id="tenant-b") is None


def test_a_contract_needs_the_proposals_latest_independent_approval(
    proposals: ProposalsWorld,
) -> None:
    join = proposals.create_join()
    other = proposals.review(proposals.propose(proposals.create_mapping())).document["artifact"]
    body = proposals.contract_body(join, other)
    assert refused(lambda: _record(proposals, body)).code == "approving_review_unresolved"
    changes = proposals.review(join, "request_changes").document["artifact"]
    body = proposals.contract_body(join, changes)
    assert refused(lambda: _record(proposals, body)).code == "approving_review_unresolved"


@pytest.mark.parametrize(
    ("member", "value"),
    [
        ("cardinality", "many_many"),
        ("null_rule_ref", "ambiguity-abstain"),
        ("multiplicity_rule_ref", "null-abstain"),
    ],
)
def test_a_contract_never_widens_its_proposal(
    proposals: ProposalsWorld, member: str, value: str
) -> None:
    replacement: Any = proposals.table.get(value, value)
    _, body = _contract(proposals, **{member: replacement})
    found = refused(lambda: _record(proposals, body))
    assert (found.code, found.pointer) == ("contract_differs_from_proposal", f"/{member}")


def test_contract_key_pairs_match_the_proposal_and_are_source_selectors(
    proposals: ProposalsWorld,
) -> None:
    _, body = _contract(proposals)
    extra = dict(copy.deepcopy(body["key_pairs"][0]), left_selector="/fields/other")
    doubled = dict(body, key_pairs=[*copy.deepcopy(body["key_pairs"]), extra])
    assert refused(lambda: _record(proposals, doubled)).code == "key_pairs_differ_from_proposal"
    pair = dict(copy.deepcopy(body["key_pairs"][0]), left_selector="$source_record")
    trusted = dict(body, key_pairs=[pair])
    assert refused(lambda: _record(proposals, trusted)).kind == "invalid"


def test_contract_profiles_are_the_proposals(proposals: ProposalsWorld) -> None:
    _, body = _contract(proposals, left_profile_ref=proposals.views["permit"])
    assert refused(lambda: _record(proposals, body)).code == "profile_not_proposed"
