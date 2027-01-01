"""What a caller may state of a relation plan: bounded before it is read, closed, one relation under
one contract, never an inference, and an edge assertion of exactly that relation."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.relation_planning import CHECKS_MAX, EVIDENCE_MAX, decode_plan
from engine.semantic_proposals import ProposalRefusal, RecordState
from tests.support.relation_planning import (
    CANDIDATE,
    LICENCE,
    SITE,
    PlanWorld,
    edge_effect,
    observation,
)
from tests.support.semantic_eligibility import RELATION

Doc = dict[str, Any]


def refusal(act: Callable[[], Any]) -> tuple[str, str, str | None]:
    with pytest.raises(ProposalRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code, caught.value.pointer


@pytest.fixture
def contract(planning: PlanWorld) -> RecordState:
    found = planning.contract()
    planning.facts(found)
    return found


def _nothing_recorded(planning: PlanWorld) -> bool:
    return planning.plans.plans("synthetic", tenant_id="tenant-a") == ()


def test_the_callers_identity_checks_and_decision_are_never_kept(
    planning: PlanWorld, contract: RecordState
) -> None:
    body = planning.body(contract)
    plan = planning.create(body | {"decision": "contradicted"})
    kept = plan.body()
    assert kept["decision"] == "supported"
    assert kept["artifact"]["id"] != body["artifact"]["id"] and kept["artifact"]["version"] == "1"
    assert "anything" not in {c["code"] for c in kept["checks"]}


@pytest.mark.parametrize(
    ("member", "most"), [("evidence_refs", EVIDENCE_MAX), ("checks", CHECKS_MAX)]
)
def test_an_oversized_list_is_refused_before_it_is_read(
    planning: PlanWorld, contract: RecordState, member: str, most: int
) -> None:
    """Its members are not even plain JSON."""
    body = planning.body(contract) | {member: [object()] * (most + 1)}
    assert refusal(lambda: decode_plan(body)) == ("invalid", "too_many", f"/{member}")
    body[member] = [object()] * most
    assert refusal(lambda: decode_plan(body))[1] == "value_not_plain"


@pytest.mark.parametrize(
    "change",
    [
        {"identity_claim": True}, {"decision": "probable"}, {"score": 1}, {"checks": []},
        {"evidence_refs": []}, {"left": SITE | {"kind": "person"}}, {"cardinality": "any"},
    ],
)  # fmt: skip
def test_a_plan_is_exactly_the_closed_contract(
    planning: PlanWorld, contract: RecordState, change: Doc
) -> None:
    body = planning.body(contract) | change
    assert refusal(lambda: planning.create(body))[:2] == ("invalid", "relation_plan_malformed")
    assert _nothing_recorded(planning)


@pytest.mark.parametrize("raw", [None, [], "plan", 7, {"contract_type": "RelationPlan"}])
def test_what_is_no_plan_at_all_is_refused(raw: Any) -> None:
    assert refusal(lambda: decode_plan(raw))[:2] == ("invalid", "relation_plan_malformed")


VERSIONED = {"version": "1", "digest": "a" * 64}


@pytest.mark.parametrize(
    ("ref", "code"),
    [
        ({"kind": "RelationPlan", "id": "p"} | VERSIONED, "composition_unregistered"),
        ({"kind": "AssertionVersion", "id": "a"} | VERSIONED, "composition_unregistered"),
        ({"kind": "SemanticEvidenceView", "id": "v"} | VERSIONED, "evidence_kind_unsupported"),
        (observation("E1") | VERSIONED, "evidence_kind_unsupported"),
        ({"kind": "C201.NativeAcceptedBatchV2", "id": "b"}, "evidence_kind_unsupported"),
        (observation("E1"), "evidence_repeated"),
    ],
)
def test_a_plan_rests_on_observations_and_on_no_other_relation(
    planning: PlanWorld, contract: RecordState, ref: Doc, code: str
) -> None:
    """Canonical §12.5: "operated_by plus uses_brand cannot invent ownership"."""
    body = planning.body(contract)
    body["evidence_refs"].append(ref)
    assert refusal(lambda: planning.create(body)) == ("invalid", code, "/evidence_refs/2")
    assert _nothing_recorded(planning)


def _other_predicate(body: Doc) -> None:
    body["predicate"]["id"] = "sites/states_site"


def _other_version(body: Doc) -> None:
    body["predicate"]["version"] = "2"


def _other_cardinality(body: Doc) -> None:
    body["cardinality"] = "many_many"


def _itself(body: Doc) -> None:
    body["right"] = copy.deepcopy(body["left"])


@pytest.mark.parametrize(
    ("change", "code", "at"),
    [
        (_other_predicate, "predicate_not_of_the_contract", "/predicate"),
        (_other_version, "predicate_not_of_the_contract", "/predicate"),
        (_other_cardinality, "cardinality_not_of_the_contract", "/cardinality"),
        (_itself, "subject_related_to_itself", "/right"),
    ],
)
def test_a_plan_states_the_one_relation_of_its_contract(
    planning: PlanWorld, contract: RecordState, change: Callable[[Doc], None], code: str, at: str
) -> None:
    body = planning.body(contract)
    change(body)
    assert refusal(lambda: planning.create(body)) == ("invalid", code, at)


OTHER_JOIN = {"kind": "ApprovedJoinContract", "id": "x", "schema_version": "1"} | VERSIONED


@pytest.mark.parametrize(
    ("change", "code", "at"),
    [
        ({"origin": "inference"}, "composition_unregistered", "/effect/origin"),
        ({"operation": "withdraw"}, "effect_not_an_edge", "/effect/operation"),
        ({"polarity": "denies"}, "effect_not_an_edge", "/effect/operation"),
        ({"subject": LICENCE}, "effect_differs_from_plan", "/effect/subject"),
        ({"predicate": {"id": "sites/states_site", "version": "1"}}, "effect_differs_from_plan",
         "/effect/predicate"),
        ({"approved_join_ref": OTHER_JOIN}, "effect_differs_from_plan",
         "/effect/approved_join_ref"),
        ({"approved_join_ref": None}, "effect_differs_from_plan", "/effect/approved_join_ref"),
        ({"object": CANDIDATE}, "incompatible_schema", "/effect/object"),
        ({"object": None, "value": RELATION["value"]}, "incompatible_schema", "/effect/object"),
        ({"support": []}, "effect_without_support", "/effect/support"),
    ],
)  # fmt: skip
def test_an_effect_is_one_new_assertion_of_exactly_the_plan(
    planning: PlanWorld, contract: RecordState, change: Doc, code: str, at: str
) -> None:
    body = planning.with_effect(planning.body(contract), **change)
    assert refusal(lambda: planning.create(body))[1:] in {
        (code, at), ("relation_plan_malformed", "/")
    }  # fmt: skip
    assert _nothing_recorded(planning)


def test_an_effect_cites_exactly_the_observations_of_its_plan(
    planning: PlanWorld, contract: RecordState
) -> None:
    body = planning.body(contract)
    fewer = edge_effect(body)
    fewer["support"].pop()
    more = edge_effect(body | {"evidence_refs": [*body["evidence_refs"], observation("E9")]})
    for effect in (fewer, more):
        found = refusal(lambda e=effect: planning.create(body | {"effect": e}))  # type: ignore[misc]
        assert found == ("invalid", "effect_evidence_differs", "/effect/support")


def test_a_contrary_observation_is_named_by_the_plan_too(
    planning: PlanWorld, contract: RecordState
) -> None:
    body = planning.body(contract)
    effect = edge_effect(body)
    effect["contrary"] = [effect["support"].pop()]
    kept = planning.create(body | {"effect": effect}).body()
    assert kept["evidence_refs"] == body["evidence_refs"]
    assert (kept["decision"], kept["effect"]) == ("abstained", None)  # ADR-314: no support
    unnamed = copy.deepcopy(effect)
    unnamed["contrary"][0]["observation_ref"]["id"] = "E9"
    found = refusal(lambda: planning.create(body | {"effect": unnamed}))
    assert found == ("invalid", "effect_evidence_differs", "/effect/support")


def test_an_effect_that_the_ontology_refuses_is_refused(
    planning: PlanWorld, contract: RecordState
) -> None:
    """The one signature check is the ontology owner's: here the grain is another."""
    body = planning.with_effect(planning.body(contract), output_grain="one building")
    assert refusal(lambda: planning.create(body)) == (
        "invalid", "effect_signature_mismatch", "/effect"
    )  # fmt: skip
    assert _nothing_recorded(planning)


def test_a_source_record_is_never_cast_to_an_entity() -> None:
    """D202 x_required_semantic_checks/20."""
    from engine.relation_planning.statements import require_effect

    right = {"kind": "source_record", "id": "source-record-licence-L001"}
    contract = {"allowed_target_types": ["License"]}
    body: Doc = {
        "left": RELATION["subject"], "right": right, "predicate": RELATION["predicate"],
        "valid_extent": RELATION["valid_extent"],
        "join_contract_ref": RELATION["approved_join_ref"],
        "evidence_refs": [observation("native-v2-1"), observation("native-licence-v2-1")],
        "effect": copy.deepcopy(RELATION),
    }  # fmt: skip
    require_effect(body, contract)
    invented = {"kind": "entity", "id": right["id"], "type": {"id": "License", "version": "1"},
                "identity_scope": "x"}  # fmt: skip
    for change in ({"object": invented, "value": None}, {"object": invented}, {"value": None}):
        wrong = body | {"effect": body["effect"] | change}
        assert refusal(lambda w=wrong: require_effect(w, contract))[1] == "incompatible_schema"  # type: ignore[misc]
    for member, other in (("target", right | {"id": "another"}), ("target_type", "Permit")):
        wrong = copy.deepcopy(body)
        wrong["effect"]["value"]["value"][member] = other
        assert refusal(lambda w=wrong: require_effect(w, contract))[1] == "incompatible_schema"  # type: ignore[misc]
