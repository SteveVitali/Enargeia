"""AC1: directional, partial and no-supported mappings stay distinct; an unsupported narrowing
abstains (C202 §3, §15, §24; fixture-verified over the pinned review journey)."""

from __future__ import annotations

import pytest

from engine.semantic_proposals import EXTENSION_KIND, RELATIONS
from tests.support.semantic_proposals import ProposalsWorld

from .support import abstaining, edge, refused, target_emission


def test_the_journey_broad_edge_is_recorded_as_a_source_qualified_native_emission(
    proposals: ProposalsWorld,
) -> None:
    state = proposals.create_mapping()
    (recorded,) = state.head.document()["edges"]
    assert recorded["relation"] == "source_broader_than_target"
    assert state.lifecycle == "draft"
    assert state.head.document()["unmapped_selectors"] == ["physical_operating_state"]


def test_every_relation_is_a_distinct_recorded_value(proposals: ProposalsWorld) -> None:
    assert set(RELATIONS) == set(
        {"equivalent_in_scope", "source_narrower_than_target", "source_broader_than_target",
         "approximate", "no_supported_mapping", "not_representable"}
    )  # fmt: skip
    unmapped = {"target_predicate_ref": None, "emission_rule_ref": abstaining(proposals)}
    exact = {"emission_rule_ref": target_emission(proposals)}
    recorded = set()
    for relation in sorted(RELATIONS):
        changes: dict[str, object] = {}
        if relation in ("no_supported_mapping", "not_representable"):
            changes = unmapped
        elif relation in ("equivalent_in_scope", "source_narrower_than_target"):
            changes = exact
        state = proposals.create_mapping(edge(proposals, relation=relation, **changes))
        recorded.add(state.head.document()["edges"][0]["relation"])
    assert recorded == set(RELATIONS)


@pytest.mark.parametrize("relation", ["no_supported_mapping", "not_representable"])
def test_an_unmapped_relation_has_no_target_and_abstains(
    proposals: ProposalsWorld, relation: str
) -> None:
    with_target = refused(lambda: proposals.create_mapping(edge(proposals, relation=relation)))
    assert (with_target.code, with_target.pointer) == (
        "target_must_be_null", "/edges/0/target_predicate_ref"
    )  # fmt: skip
    emitting = refused(
        lambda: proposals.create_mapping(
            edge(proposals, relation=relation, target_predicate_ref=None)
        )
    )
    assert emitting.code == "emission_must_abstain"
    body = edge(proposals, relation=relation, target_predicate_ref=None,
                emission_rule_ref=abstaining(proposals))  # fmt: skip
    assert (
        proposals.create_mapping(body).head.document()["edges"][0]["target_predicate_ref"] is None
    )


@pytest.mark.parametrize("relation", ["source_broader_than_target", "approximate"])
def test_an_unsupported_narrowing_never_emits_the_narrower_target(
    proposals: ProposalsWorld, relation: str
) -> None:
    exact = refused(lambda: proposals.create_mapping(
        edge(proposals, relation=relation, emission_rule_ref=target_emission(proposals))
    ))  # fmt: skip
    assert (exact.code, exact.pointer) == ("narrower_target_emitted", "/edges/0/emission_rule_ref")


def test_a_broad_edge_emits_only_a_native_value(proposals: ProposalsWorld) -> None:
    from .support import emission, native_status

    action = native_status(proposals)
    action["value_expression"] = action["value_expression"]["input"]
    plain = emission(proposals, "emit-native-predicate-plain", action)
    found = refused(lambda: proposals.create_mapping(edge(proposals, emission_rule_ref=plain)))
    assert found.code == "native_value_required"


def test_a_supported_narrowing_may_emit_its_target(proposals: ProposalsWorld) -> None:
    for relation in ("equivalent_in_scope", "source_narrower_than_target"):
        body = edge(proposals, relation=relation,
                    emission_rule_ref=target_emission(proposals, native=False))  # fmt: skip
        assert proposals.create_mapping(body).head.document()["edges"][0]["relation"] == relation


def test_an_exact_relation_needs_support(proposals: ProposalsWorld) -> None:
    body = edge(proposals, relation="equivalent_in_scope", support=[],
                emission_rule_ref=target_emission(proposals))  # fmt: skip
    found = refused(lambda: proposals.create_mapping(body))
    assert (found.code, found.pointer) == ("support_required", "/edges/0/support")


def test_a_supported_edge_never_emits_another_predicate_as_a_non_native_value(
    proposals: ProposalsWorld,
) -> None:
    from .support import emission, native_status

    action = native_status(proposals)
    action["value_expression"] = action["value_expression"]["input"]
    other = emission(proposals, "emit-other-plain", action)
    body = edge(proposals, relation="equivalent_in_scope", emission_rule_ref=other)
    assert refused(lambda: proposals.create_mapping(body)).code == "emission_predicate_differs"


def test_a_source_local_extension_draft_is_never_a_mapping_target(
    proposals: ProposalsWorld,
) -> None:
    draft = proposals.create_extension()
    target = dict(draft.head.ref)
    assert target["kind"] == EXTENSION_KIND
    found = refused(lambda: proposals.create_mapping(edge(proposals, target_predicate_ref=target)))
    assert found.code == "target_is_extension_draft"


def test_a_selector_is_never_both_mapped_and_unmapped(proposals: ProposalsWorld) -> None:
    body = proposals.mapping_body(unmapped_selectors=["permit:/fields/status"])
    found = refused(lambda: proposals.create_mapping(body))
    assert found.code == "selector_mapped_and_unmapped"


def test_evidence_must_be_in_the_cited_view_and_on_one_side(proposals: ProposalsWorld) -> None:
    body = proposals.mapping_body()
    item = body["edges"][0]["support"][0]
    stranger = dict(item, locator="/content/definitions/not-in-the-view")
    found = refused(lambda: proposals.create_mapping(edge(proposals, support=[stranger])))
    assert found.code == "evidence_not_in_view"
    both = refused(lambda: proposals.create_mapping(edge(proposals, contrary=[item])))
    assert (both.code, both.pointer) == ("evidence_both_ways", "/edges/0/support/0")


def test_an_unresolved_emission_or_seam_refuses(proposals: ProposalsWorld) -> None:
    ref = dict(proposals.mapping_body()["edges"][0]["emission_rule_ref"], digest="0" * 64)
    found = refused(lambda: proposals.create_mapping(edge(proposals, emission_rule_ref=ref)))
    assert found.code == "emission_rule_unresolved"
    proposals.references.unknown = True
    unknown = refused(lambda: proposals.create_mapping())
    assert unknown.kind == "unavailable"


def test_a_target_predicate_resolves_exactly(proposals: ProposalsWorld) -> None:
    target = proposals.mapping_body()["edges"][0]["target_predicate_ref"]
    proposals.references.drop(target)
    found = refused(lambda: proposals.create_mapping())
    assert (found.code, found.pointer) == ("reference_unresolved", "/edges/0/target_predicate_ref")


def test_the_evidence_view_is_the_profiles_own(proposals: ProposalsWorld) -> None:
    body = proposals.mapping_body(evidence_view_ref=proposals.views["licence"])
    assert refused(lambda: proposals.create_mapping(body)).code == "evidence_view_differs"


def test_a_rule_slot_takes_only_its_rule_kind(proposals: ProposalsWorld) -> None:
    wrong = proposals.table["null-abstain"]
    found = refused(lambda: proposals.create_mapping(
        edge(proposals, native_preservation_rule_ref=wrong)
    ))  # fmt: skip
    assert found.code == "rule_wrong_kind"


def test_a_source_expression_is_judged_by_the_rule_owner(proposals: ProposalsWorld) -> None:
    ref = proposals.table["unknown-validity"]
    handle = {"op": "normalize_text", "input": {"op": "read", "selector": "permit:$source_record"},
              "transform_rule_ref": ref}  # fmt: skip
    fed = refused(lambda: proposals.create_mapping(edge(proposals, source_expression=handle)))
    assert fed.pointer == "/edges/0/source_expression/input/selector"
    wrong = {"op": "normalize_text", "input": {"op": "read", "selector": "permit:/fields/status"},
             "transform_rule_ref": ref}  # fmt: skip
    found = refused(lambda: proposals.create_mapping(edge(proposals, source_expression=wrong)))
    assert (found.code, found.pointer) == (
        "transform_operator_mismatch", "/edges/0/source_expression/transform_rule_ref"
    )  # fmt: skip
