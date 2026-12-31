"""Which change it is, and what must be held and planned whole (09 §7.2; REQ-EVENT-0002)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import conforms
from engine.causal_lineage import (
    DOMAINS,
    TRIGGERS,
    Classified,
    Edge,
    Evidence,
    Graph,
    Node,
    Unclassified,
    cause_of,
    contain,
    contain_scopes,
    impact,
    obligations,
)
from engine.checkout import repository_root
from engine.codec import parse
from engine.schemas import D202
from tests.support.causal_lineage import assertion

SEEN = Evidence(observed=True, first_look=False, same_signature=False, conflicts=False,
                precedes_known=False)  # fmt: skip
A, B, C, R = (assertion(name) for name in "ABCR")
OUTPUT: Node = ("Export", "e", "1")


def edge(child: Node, parent: Node) -> Edge:
    return Edge(child, parent, "selection", "evidence", "/status")


def cause(name: str) -> Classified:
    return Classified(TRIGGERS[name])


# --- which change it is -----------------------------------------------------------------------
CAUSES: list[tuple[Evidence, str, str | None, str]] = [
    (replace(SEEN, first_look=True), "baseline", None, "none"),
    (replace(SEEN, same_signature=True), "repeated_observation", None, "none"),
    (SEEN, "new_observation", "new_observation", "source"),
    (replace(SEEN, precedes_known=True), "historical_addition", "historical_addition", "source"),
    (replace(SEEN, declared="correction"), "source_correction", "source_correction", "source"),
    (replace(SEEN, declared="retraction"), "source_retraction", "source_retraction", "source"),
    (replace(SEEN, conflicts=True), "conflict", "conflict", "source"),
    (Evidence(observed=True, absent_in="complete"), "view_absence", "new_observation", "source"),
    (Evidence(reinterpreted="SemanticMappingProfile"), "mapping_change", "mapping_change",
     "system_interpretation"),
    (Evidence(reinterpreted="ModelProgramVersion"), "mapping_change", "mapping_change",
     "system_interpretation"),
    (Evidence(reinterpreted="OntologyVersion"), "ontology_migration", "ontology_migration",
     "system_interpretation"),
    (Evidence(reinterpreted="MembershipPlan"), "identity_change", "identity_change", "identity"),
    (Evidence(control="restricted"), "policy_withdrawal", "policy_withdrawal", "policy"),
    (Evidence(control="restored"), "permission_restoration", "permission_restoration", "policy"),
    (Evidence(control="body_lost"), "body_loss", "body_loss", "body"),
]  # fmt: skip


@pytest.mark.parametrize(("evidence", "name", "repair", "origin"), CAUSES)
def test_a_cause_is_read_from_its_evidence(
    evidence: Evidence, name: str, repair: str | None, origin: str
) -> None:
    found = cause_of(evidence)
    assert isinstance(found, Classified)
    trigger = found.trigger
    assert (trigger.name, trigger.cause, trigger.origin) == (name, repair, origin)
    assert found.private_to is None
    private = cause_of(replace(evidence, tenant_id="t"))
    assert private == Classified(trigger, "t")  # a tenant's own, whatever the cause is


@pytest.mark.parametrize("frame", ["partial", "failed", "view_limited"])
def test_a_limited_absence_closes_nothing_and_is_no_event(frame: Any) -> None:
    found = cause_of(Evidence(observed=True, absent_in=frame))
    assert found == cause("limited_absence")
    trigger = TRIGGERS["limited_absence"]
    assert (trigger.cause, trigger.origin, trigger.closes) == (None, "none", False)


@pytest.mark.parametrize(
    ("evidence", "reason"),
    [
        (Evidence(), "no_cause_stated"),
        (replace(SEEN, control="restricted"), "several_causes_stated"),
        (replace(SEEN, reinterpreted="OntologyVersion"), "several_causes_stated"),
        (Evidence(reinterpreted="something"), "artifact_kind_unknown"),
        (Evidence(control="else"), "control_change_unknown"),  # type: ignore[arg-type]
        (Evidence(observed=True), "observation_not_compared"),
        (replace(SEEN, first_look=None), "observation_not_compared"),
        (replace(SEEN, same_signature=None), "observation_not_compared"),
        (replace(SEEN, conflicts=None), "observation_not_compared"),
        (replace(SEEN, precedes_known=None), "observation_not_compared"),
    ],
)
def test_what_the_evidence_does_not_say_is_not_guessed(evidence: Evidence, reason: str) -> None:
    found = cause_of(evidence)
    assert found == Unclassified(reason)
    plan = contain(impact(Graph({}, frozenset({A}), frozenset()), [R]), found, {}, [A])
    assert plan.barrier_first and plan.effective


def test_every_cause_of_a_repair_has_its_row_and_only_repairs_may_close() -> None:
    contracts: Any = parse((repository_root() / D202.path).read_bytes())
    causes = set(contracts["$defs"]["RepairPlan"]["properties"]["cause"]["enum"])
    assert {t.cause for t in TRIGGERS.values() if t.cause is not None} == causes
    assert {t.name for t in TRIGGERS.values() if t.closes} == {
        "source_correction", "source_retraction", "mapping_change", "ontology_migration",
        "identity_change",
    }  # fmt: skip
    assert {t.name for t in TRIGGERS.values() if t.containment == "barrier_first"} == {
        "policy_withdrawal", "body_loss"}  # fmt: skip


# --- what is held -------------------------------------------------------------------------------
def test_a_plan_holds_what_is_reached_what_may_be_and_what_nobody_knows() -> None:
    graph = Graph({"A": 3}, frozenset({A, B, C}), frozenset({edge(A, R), edge(B, A)}),
                  scopes=frozenset({"B"}), scope_of={A: "A", B: "A", C: "A"},
                  uncovered=("exports",))  # fmt: skip
    found = impact(graph, [R])
    plan = contain(found, cause("mapping_change"), graph.scope_of, graph.read)
    assert plan.held == {A, B, R} and not plan.impact_complete and not plan.selective_proof
    assert plan.blocks(A) and plan.blocks(B) and plan.blocks(R)
    assert not plan.blocks(C) and plan.blocks(C, "exports") and not plan.blocks(C, "projections")
    assert plan.blocks(OUTPUT)  # the pass never heard of it
    elsewhere = contain(found, cause("mapping_change"), {C: "B"}, graph.read)
    assert elsewhere.blocks(C)  # its scope was not come to


def test_what_needs_no_containment_blocks_nothing() -> None:
    graph = Graph({"A": 3}, frozenset({A}), frozenset({edge(A, R)}), uncovered=DOMAINS)
    for name, trigger in TRIGGERS.items():
        plan = contain(impact(graph, [R]), cause(name), {}, graph.read)
        assert plan.blocks(A) == plan.effective == (trigger.containment != "not_required")


def test_a_component_is_planned_whole_or_named_as_too_large() -> None:
    chain = [edge(assertion(f"n{i + 1}"), assertion(f"n{i}")) for i in range(5)]
    small = [edge(assertion(f"s{i}"), assertion(f"r{i}")) for i in range(4)]
    roots = [assertion("n0"), *(assertion(f"r{i}") for i in range(4))]
    graph = Graph({}, frozenset(e.child for e in (*chain, *small)) | set(roots),
                  frozenset((*chain, *small)))  # fmt: skip
    found = impact(graph, roots)
    plan = contain(found, cause("mapping_change"), {}, graph.read, component_max=3)
    assert [len(c) for c in plan.oversize] == [5] and [len(b) for b in plan.batches] == [3, 1]
    planned = [n for part in (*plan.oversize, *plan.batches) for n in part]
    assert sorted(planned) == sorted(found.held)


def test_erased_selectors_leave_a_coarse_plan() -> None:
    plan = contain_scopes(cause("body_loss"), {"A": 3}, ["A"], DOMAINS)
    assert not plan.selective_proof and not plan.impact_complete and plan.barrier_first
    assert plan.scopes == {"A"} and plan.blocks(A) and plan.blocks(OUTPUT)


def test_an_obligation_is_owed_for_every_layer_and_none_is_said_to_be_done() -> None:
    scope = {"kind": "G5.ControlMutation", "id": "m", "version": "1", "digest": "a" * 64}
    target = {"kind": "AssertionVersion", "id": "a", "version": "1", "digest": "b" * 64}
    found = obligations(scope_ref=scope, targets=[target], evidence=[scope], prefix="hold-1")
    assert [o["layer"] for o in found] == [f"P{n:02}" for n in range(1, 13)]
    assert len({o["action_id"] for o in found}) == 12
    for one in found:
        assert conforms(one, D202, "RepairObligation")
        assert (one["state"], one["completed_at"]) == ("unavailable", None) and one["next_action"]
        assert one["target_refs"] == ([target] if one["layer"] in ("P03", "P04") else [])
