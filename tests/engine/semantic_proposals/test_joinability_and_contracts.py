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


# --- a contract binds exactly what was reviewed (ADR-189 §3) ------------------------------


@pytest.mark.parametrize(
    ("side", "selector"),
    [
        ("left_selector", "/fields/owner_name"),  # another component
        ("right_selector", "/fields/street_address"),
        ("left_selector", "licence:/fields/record_id"),  # the other side's alias
        ("left_selector", "/fields/record_id/inner"),  # the component is not its final token
    ],
)
def test_contract_key_pairs_are_the_reviewed_components(
    proposals: ProposalsWorld, side: str, selector: str
) -> None:
    _, body = _contract(proposals)
    body["key_pairs"][0][side] = selector
    found = refused(lambda: _record(proposals, body))
    assert (found.code, found.pointer) == ("key_pairs_differ_from_proposal", f"/key_pairs/0/{side}")


def test_a_key_pair_selector_may_carry_its_own_sides_alias(proposals: ProposalsWorld) -> None:
    _, body = _contract(proposals)
    body["key_pairs"][0]["left_selector"] = "permit:/fields/record_id"
    assert _record(proposals, body).lifecycle == "approved_schema"


@pytest.mark.parametrize(
    ("member", "value", "code", "pointer"),
    [
        ("namespace", "attacker:any-namespace", "key_authority_not_evidenced",
         "/key_pairs/0/namespace"),
        ("issuer", "attacker", "key_authority_not_evidenced", "/key_pairs/0/namespace"),
    ],
)  # fmt: skip
def test_contract_key_authority_is_the_evidenced_one(
    proposals: ProposalsWorld, member: str, value: str, code: str, pointer: str
) -> None:
    _, body = _contract(proposals)
    body["key_pairs"][0][member] = value
    found = refused(lambda: _record(proposals, body))
    assert (found.code, found.pointer) == (code, pointer)


@pytest.mark.parametrize(
    ("changes", "code", "pointer"),
    [
        ({"left_grain": "anything"}, "grain_not_proposed", "/left_grain"),
        ({"right_grain": "anything else"}, "grain_not_proposed", "/right_grain"),
        ({"allowed_subject_types": ["Person"]}, "endpoint_types_not_declared",
         "/allowed_subject_types"),
        ({"allowed_target_types": ["Person"]}, "endpoint_types_not_declared",
         "/allowed_subject_types"),
    ],
)  # fmt: skip
def test_contract_grains_and_endpoint_types_are_the_owners_statements(
    proposals: ProposalsWorld, changes: dict[str, Any], code: str, pointer: str
) -> None:
    _, body = _contract(proposals, **changes)
    found = refused(lambda: _record(proposals, body))
    assert (found.code, found.pointer) == (code, pointer)


def test_contract_sides_are_the_proposals_grains(proposals: ProposalsWorld) -> None:
    permit = proposals.table["permit-profile-1"]
    licence = proposals.table["licence-profile-1"]
    for left, right, pointer in (
        (licence, permit, "/left_profile_ref"),
        (permit, permit, "/right_profile_ref"),
    ):
        _, body = _contract(proposals, left_profile_ref=left, right_profile_ref=right)
        found = refused(lambda b=body: _record(proposals, b))
        assert (found.code, found.pointer) == ("profile_not_proposed", pointer)


def test_two_source_profiles_are_never_one_side_twice(proposals: ProposalsWorld) -> None:
    """With non-profile grains, the sides are still two distinct source profiles."""
    grain = {"id": "permit-occurrence-grain", "version": "1", "kind": "ArtifactDescriptor",
             "schema_version": "1", "digest": "6" * 64}  # fmt: skip
    proposals.references.add(grain)
    body = proposals.join_body(left_grain_ref=grain, right_grain_ref=grain)
    join = proposals.create_join(body)
    review = proposals.review(join).document["artifact"]
    permit = proposals.table["permit-profile-1"]
    contract = proposals.contract_body(join, review, left_profile_ref=permit,
                                       right_profile_ref=permit)  # fmt: skip
    found = refused(lambda: _record(proposals, contract))
    assert (found.code, found.pointer) == ("profile_not_proposed", "/right_profile_ref")


def test_without_a_reviewed_temporal_rule_the_extent_asserts_nothing(
    proposals: ProposalsWorld,
) -> None:
    from engine.semantic_rules import RULE_KIND
    from tests.support.semantic_proposals import journey_instance, unshared

    rule = copy.deepcopy(journey_instance(9))
    rule["body"]["mode"] = "point_from_field"
    rule["body"]["start_selector"] = "licence:/fields/issued_on"
    asserting = proposals.resolver.rules.create(
        REALM, RULE_KIND, unshared(rule), tenant_id=TENANT, actor="rule-author",
        command_id="rule-asserting-extent", operation_id="fixture", now=proposals.knowledge.clock,
    )  # fmt: skip
    body = proposals.join_body(temporal_predicate="same_snapshot", temporal_rule_ref=None)
    join = proposals.create_join(body)
    review = proposals.review(join).document["artifact"]
    contract = proposals.contract_body(join, review, valid_extent_rule_ref=dict(asserting.ref))
    found = refused(lambda: _record(proposals, contract))
    assert (found.code, found.pointer) == ("valid_extent_not_reviewed", "/valid_extent_rule_ref")
    plain_extent = proposals.contract_body(join, review)  # the journey's ``unknown`` extent
    assert _record(proposals, plain_extent).lifecycle == "approved_schema"


def test_one_approval_backs_one_contract(proposals: ProposalsWorld) -> None:
    _, body = _contract(proposals)
    _record(proposals, body)
    found = refused(lambda: _record(proposals, body))
    assert (found.kind, found.code) == ("conflict", "approval_already_contracted")


def test_a_join_scope_lies_within_every_source_view(proposals: ProposalsWorld) -> None:
    for member, value in (("jurisdictions", ["XX-not-in-any-view"]), ("task_kind", "other")):
        body = proposals.join_body()
        body["scope"][member] = value
        found = refused(lambda b=body: proposals.create_join(b))
        assert (found.code, found.pointer) == ("scope_beyond", f"/scope/{member}")


def test_key_authority_evidence_supports_a_key_or_namespace_claim(
    proposals: ProposalsWorld,
) -> None:
    status_item = proposals.mapping_body()["edges"][0]["support"][0]
    assert status_item["locator"] == "/content/definitions/status-P"  # in the permit view
    found = refused(lambda: proposals.create_join(proposals.join_body(
        namespace_evidence=[status_item])))  # fmt: skip
    assert (found.code, found.pointer) == ("key_authority_not_claimed", "/namespace_evidence/0")


_GRAIN = {"id": "grain.permit-occurrence", "version": "1", "kind": "ArtifactDescriptor",
          "schema_version": "1", "digest": "1" * 64}  # fmt: skip


def test_sides_follow_the_proposals_order_when_grains_are_not_profiles(
    proposals: ProposalsWorld,
) -> None:
    """ADR-190 §5: with non-profile grains the left side is the first source profile and the
    right the last; swapping them is refused."""
    left, right = _GRAIN, dict(_GRAIN, id="grain.licence-occurrence", digest="2" * 64)
    for grain in (left, right):
        proposals.references.add(grain)
    join = proposals.create_join(proposals.join_body(left_grain_ref=left, right_grain_ref=right))
    review = proposals.review(join).document["artifact"]
    body = proposals.contract_body(join, review)
    for side, grain in (("left", left), ("right", right)):
        proposals.references.add({"grain_ref": grain, "grain": body[f"{side}_grain"]})
    swapped = copy.deepcopy(body)
    swapped["left_profile_ref"], swapped["right_profile_ref"] = (
        body["right_profile_ref"], body["left_profile_ref"]
    )  # fmt: skip
    found = refused(lambda: _record(proposals, swapped))
    assert (found.code, found.pointer) == ("profile_not_proposed", "/left_profile_ref")
    sources = join.head.document()["source_profile_refs"]
    assert body["left_profile_ref"] == sources[0] and body["right_profile_ref"] == sources[-1]
    assert _record(proposals, body).head.version == "1"


@pytest.mark.parametrize(
    ("selector", "ok"),
    [
        ("permit:/fields/record_id", True),
        ("/fields/record_id", True),
        ("permit:/somewhere/else/record_id", False),
        ("/record_id", False),
        ("/fields/record_id/inner", False),
    ],
)
def test_a_key_pair_selector_is_the_components_own_selector(
    proposals: ProposalsWorld, selector: str, ok: bool
) -> None:
    """ADR-190 §5: the reviewed component's selector is its native field ``/fields/<name>``,
    compared structurally, never by its final token alone."""
    _, body = _contract(proposals)
    body["key_pairs"][0]["left_selector"] = selector
    if ok:
        assert _record(proposals, body).head.version == "1"
    else:
        found = refused(lambda: _record(proposals, body))
        assert (found.code, found.pointer) == (
            "key_pairs_differ_from_proposal", "/key_pairs/0/left_selector"
        )  # fmt: skip
