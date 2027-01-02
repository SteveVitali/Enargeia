"""What must be held and planned whole (09 §§7.2, 7.3)."""

from __future__ import annotations

from engine.canonical_commits import conforms
from engine.causal_lineage import (
    DOMAINS,
    TRIGGERS,
    Classified,
    Edge,
    Graph,
    Node,
    contain,
    contain_scopes,
    impact,
    obligations,
)
from engine.schemas import D202
from tests.support.causal_lineage import assertion

A, B, C, R = (assertion(name) for name in "ABCR")
OUTPUT: Node = ("Export", "e", "1")


def edge(child: Node, parent: Node) -> Edge:
    return Edge(child, parent, "selection", "evidence", "/status")


def cause(name: str) -> Classified:
    return Classified(TRIGGERS[name])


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


def test_what_rests_on_one_changed_identity_is_one_component() -> None:
    """Nothing but the anchor connects a and b, and c stands under another one."""
    one, other = assertion("anchor"), assertion("another")
    edges = frozenset({edge(A, one), edge(B, one), edge(C, other)})
    graph = Graph({}, frozenset({A, B, C, one, other}), edges)
    found = impact(graph, [one, other])
    moved = contain(found, cause("identity_change"), {}, graph.read)
    assert moved.batches == ((A, B, C),)  # two components, which fit one batch
    apart = contain(found, cause("identity_change"), {}, graph.read, component_max=2)
    assert apart.batches == ((A, B), (C,)) and not apart.oversize
    whole = contain(found, cause("identity_change"), {}, graph.read, component_max=1)
    assert whole.oversize == ((A, B),) and whole.batches == ((C,),)
    split = contain(found, cause("mapping_change"), {}, graph.read, component_max=1)
    assert split.batches == ((A,), (B,), (C,)) and not split.oversize
    bridge = Graph({}, graph.read | {R}, edges | {edge(R, one), edge(R, other)})
    joined = contain(impact(bridge, [one, other]), cause("identity_change"), {}, bridge.read,
                     component_max=1)  # fmt: skip
    assert joined.oversize == ((A, B, C, R),)


def test_what_may_rest_on_a_changed_identity_stays_beside_it() -> None:
    lost = assertion("lost")
    graph = Graph({}, frozenset({A, B, R}), frozenset({edge(A, R), edge(B, lost)}))
    plan = contain(impact(graph, [R]), cause("identity_change"), {}, graph.read, component_max=2)
    assert sorted(plan.batches) == [(A,), tuple(sorted((B, lost)))]


def test_both_names_of_one_handle_are_blocked() -> None:
    handle: Node = ("D201.SourceRecordHandleV2", "h", "")
    graph = Graph({}, frozenset({A}), frozenset({edge(A, handle)}))
    plan = contain(impact(graph, [handle]), cause("identity_change"), {}, graph.read)
    assert plan.blocks(handle) and plan.blocks(("F3.SourceRecordHandle", "h", ""))
    known = contain(impact(graph, [handle]), cause("identity_change"), {}, [
        ("D201.SourceRecordHandleV2", "other", "")])  # fmt: skip
    assert not known.blocks(("F3.SourceRecordHandle", "other", ""))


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
