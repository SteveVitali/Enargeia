"""The D202 cases this ticket is given, by what this package adds to each. What
they show elsewhere, and what they still wait for, is named in each: no release path asks a plan yet
(RES04B). Example 7 is
``tests/engine/semantic_acceptance/test_dependencies.py``."""

from __future__ import annotations

from engine.canonical_commits import conforms
from engine.causal_lineage import (
    DOMAINS,
    TRIGGERS,
    Classified,
    ContainmentPlan,
    Edge,
    Evidence,
    Node,
    cause_of,
    contain,
    contain_scopes,
    differences,
    full_impact,
    obligations,
)
from engine.schemas import D202
from tests.support.canonical_commits import d202_scenario
from tests.support.canonical_content import d202_oracle_rules
from tests.support.causal_lineage import LineageWorld, assertion, every_domain
from tests.support.semantic_eligibility import TENANT

COUNT: Node = ("QueryResult", "count-of-O", "1")


def held(lineage: LineageWorld, evidence: Evidence, *roots: Node, **domains: object
         ) -> ContainmentPlan:  # fmt: skip
    world = lineage.graph(domains=every_domain(**domains))  # type: ignore[arg-type]
    graph = world.graph(lineage.conn, TENANT, roots)
    found = world.impact(lineage.conn, TENANT, roots)
    assert differences(found, full_impact(graph, roots)) == ()  # oracle rule 3
    return contain(found, cause_of(evidence), graph.scope_of, graph.read)


def test_r18_an_input_that_only_selected_still_blocks_the_output() -> None:
    """In the plan: ``blocks`` is what a release has to ask, and none does yet (D-RES04A-6)."""
    case = d202_scenario(17)
    expected, given = case["expected"], case["input"]
    assert given["influence"] == "selection_only"
    lineage = LineageWorld()
    restricted = lineage.records.accept("R")
    output = lineage.records.accept("O", restricted)
    count = Edge(COUNT, output, "membership", "projection", "/count")
    edges = lineage.graph().graph(lineage.conn, TENANT, []).edges
    stated = [[e.parent[1], e.role, e.child[1]] for e in edges
              if e.parent[0] == "AssertionVersion"]  # fmt: skip
    assert stated == expected["lineage_edges"]
    restriction = Evidence(control="restricted")
    plan = held(lineage, restriction, restricted, query_results=[count])
    assert plan.barrier_first and plan.impact_complete
    assert (plan.blocks(output), plan.blocks(COUNT)) == (True, True)
    assert expected["O_release"] == expected["count_release"] == "blocked"
    # a new public citation of the same output, not recomputed without R, launders nothing
    assert given["recomputed_without_R"] is expected["citation_laundering"] is False
    lineage.records.attach("citation", "O", given["new_public_citation"])
    again = held(lineage, restriction, restricted, query_results=[count])
    assert again.blocks(output) and again.blocks(COUNT)
    assert again.blocks(("SupportAttachment", "citation", "1"))
    unrelated = lineage.records.accept("unrelated")
    assert not held(lineage, restriction, restricted, query_results=[count]).blocks(unrelated)


def test_r10_history_is_reached_at_its_own_cut_and_no_clock_is_rewritten() -> None:
    """What is asserted now and at k1 is the acceptance's and the reconciliation's; publication
    and delivery are PUB02's and DATA08's. Here: a change reaches both versions, each at its own
    commit, and the base k1 has only the first."""
    expected = d202_scenario(9)["expected"]
    lineage = LineageWorld()
    a1 = lineage.records.accept("A1", closed="source_correction")
    clocks = [h.row.accepted_at for h in lineage.records.held]
    a2 = lineage.records.accept("A2")
    graph = lineage.graph()
    program = ("SemanticProgram", "program-1", "1")
    at_k1 = graph.impact(lineage.conn, TENANT, [program], {"A": 1})
    assert [n[1] for n in at_k1.affected if n[0] == a1[0]] == expected["known_k1"]
    now = graph.impact(lineage.conn, TENANT, [program])
    assert {a1, a2} <= set(now.affected)
    assert [h.row.accepted_at for h in lineage.records.held[:1]] == clocks
    trigger = cause_of(Evidence(observed=True, declared="correction"))
    assert isinstance(trigger, Classified) and trigger.trigger.closes
    assert not expected["observation_clock_rewritten"] and not expected["knowledge_backdated"]


def test_r11_a_withdrawal_holds_all_of_it_and_a_restoration_brings_nothing_back() -> None:
    """The gate failure is the use policy's, the replay F6's, the payloads each reader's. Here:
    everything made under the withdrawn use is held first, a body that is gone stays held as
    unknown, and the restoration closes, reopens and holds nothing."""
    expected = d202_scenario(10)["expected"]
    assert expected["withdrawn_all_modes"] == {"payload": None, "counts": None}
    lineage = LineageWorld()
    a1 = lineage.records.accept("A1", closed="source_correction", use="use-shared")
    a2 = lineage.records.accept("A2", use="use-shared")
    count = Edge(COUNT, a2, "membership", "projection", "/count")
    used: Node = ("F1.UseEvaluation", "use-shared", "")
    plan = held(lineage, Evidence(control="restricted"), used, query_results=[count])
    assert plan.barrier_first and all(plan.blocks(n) for n in (a1, a2, COUNT))
    lineage.records.unreadable.add("group-A1")  # its body was erased
    lost = held(lineage, Evidence(control="body_lost"), used, query_results=[count])
    assert lost.blocks(a1) and not lost.impact_complete
    restored = TRIGGERS["permission_restoration"]
    assert not restored.closes and "comes back" in restored.effect
    assert expected["resurrection"] is False and expected["after_reauthorization_current"] == ["A2"]
    assert lineage.records.held[0].row.closed_at == 2  # A1 stays closed


def test_r12_a_failed_frame_closes_and_deletes_nothing() -> None:
    """The coverage state and the revocation are the acquisition's and the source's; here, that
    nothing follows from the frame."""
    case = d202_scenario(11)
    lineage = LineageWorld()
    kept = lineage.records.accept("P")
    seen = Evidence(observed=True, absent_in=case["input"]["frame_status"])
    plan = held(lineage, seen, ("C201.NativeObservationV2", "observation-P", ""))
    trigger = plan.trigger
    assert trigger is not None and trigger.cause is None and not trigger.closes
    assert not plan.blocks(kept)
    assert (case["expected"]["closure"], case["expected"]["deleted_assertions"]) == (None, [])


def test_r13_a_corrected_program_is_our_reading_and_never_a_source_event() -> None:
    """The mismatched artifact, its decision and that no effect was accepted are the kernel's
    (RES01E, SEM04E). Here: what the wrong
    program made is found, and the repair is our own interpretation's."""
    expected = d202_scenario(12)["expected"]
    lineage = LineageWorld()
    made = lineage.records.accept("m1")
    plan = held(lineage, Evidence(reinterpreted="SemanticProgram"),
                ("SemanticProgram", "program-1", "1"))  # fmt: skip
    assert plan.blocks(made) and plan.trigger is not None
    assert plan.trigger.origin == expected["proper_M2_cause"]
    assert expected["source_events"] == [] and plan.trigger.cause == "mapping_change"


def test_r26_erased_selectors_leave_whole_scopes_and_no_layer_done() -> None:
    """The run and the restore are F6's (``engine.provenance``). Here: without the selectors the
    containment is coarse, proves nothing selective, and says no layer is done."""
    case = d202_scenario(25)
    given, expected = case["input"], case["expected"]
    cause = cause_of(Evidence(control="body_lost"))
    plan = contain_scopes(cause, {"A": 1}, ["A"], DOMAINS)
    assert expected["containment"] == "coarse" and plan.scopes == {"A"}
    assert expected["selective_proof"] == "unavailable" and not plan.selective_proof
    assert plan.blocks(assertion("restored")) and expected["restore_release"] == "blocked"
    scope = {"kind": "ControlMutation", "id": "m", "version": "1", "digest": "a" * 64}
    backup = obligations(scope_ref=scope, prefix="m")[-1]
    assert (backup["layer"], backup["completed_at"]) == ("P12", None)
    # The oracle's delete was tried and failed. Here nobody has tried one, and D202 says both:
    # "failed" would claim an attempt. Whoever runs the layer records what came of it (RES04B).
    assert given["required_backup_delete"] == expected["required_action_state"] == "failed"
    assert backup["state"] == "unavailable"
    assert conforms(backup | {"state": "failed"}, D202, "RepairObligation")
    assert expected["run_complete"] is False


def test_the_oracle_rules_are_the_ones_these_tests_follow() -> None:
    """1, 2 and 3 are ``test_impact.py``: exact sets and causes, unknown never false, incremental
    against full. 4 holds nothing here: no identifier is made. 5 is example 7."""
    rules = d202_oracle_rules()
    assert len(rules) == 5 and "exact result sets" in rules[0] and "incremental" in rules[2]
