"""What rests on a changed record, and what must be held because nobody can say (REQ-P2-RES-0009;
D202 oracle rules 1 to 3)."""

from __future__ import annotations

import random
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import (
    DOMAINS,
    Counts,
    Edge,
    Graph,
    Limits,
    Node,
    differences,
    full_impact,
    impact,
)
from engine.causal_lineage import graph as graph_module
from engine.codec import VersionRef
from engine.reconciliation import Attached
from engine.semantic_acceptance import ASSERTION
from tests.support.causal_lineage import (
    Domain,
    LineageWorld,
    assertion,
    coverage_of,
    every_domain,
    manifest_edge,
)
from tests.support.semantic_eligibility import TENANT

ACTIVATION: Node = ("ActivationBinding", "activation-1", "1")


def edge(child: Node, parent: Node, role: str = "selection") -> Edge:
    return Edge(child, parent, role, "evidence", "/status")


def graph(*edges: Edge, **changes: Any) -> Graph:
    nodes = frozenset(e.child for e in edges)
    return replace(Graph({"A": 9}, nodes, frozenset(edges)), **changes)


A2 = assertion("a")
A, B, C, D, E, R = (assertion(name) for name in "ABCDER")


def names(nodes: Any) -> set[str]:
    return {node[1] for node in nodes}


# --- the graph alone ------------------------------------------------------------------------
def test_what_is_reached_is_named_with_every_edge_that_leads_to_it() -> None:
    edges = [edge(A, ACTIVATION), edge(B, A), edge(B, ACTIVATION), edge(C, B), edge(D, R)]
    found = impact(graph(*edges, read=frozenset({A, B, C, D, R})), [ACTIVATION])
    assert found.affected == {
        A: frozenset({edges[0]}), B: frozenset({edges[1], edges[2]}), C: frozenset({edges[3]}),
    }  # fmt: skip
    assert found.complete and not found.none and not found.uncertain
    assert found.components == ((A, B, C),)


def test_nothing_is_said_to_be_nothing_only_when_all_was_read() -> None:
    whole = graph(edge(A, ACTIVATION), read=frozenset({A, R, ACTIVATION}))
    assert impact(whole, [R]).none
    for lost in (
        {"unread": {B: "accepted_index_differs"}},
        {"scopes": frozenset({"B"})},
        {"uncovered": ("exports",)},
        {"stopped": "seconds"},
    ):
        found = impact(replace(whole, **lost), [R])  # type: ignore[arg-type]
        assert not found.affected and not found.complete and not found.none


def test_one_that_could_not_be_read_is_held_with_all_that_rests_on_it() -> None:
    base = graph(edge(A, B), edge(C, A), edge(D, ACTIVATION), read=frozenset({A, C, D}))
    found = impact(replace(base, unread={B: "x"}), [ACTIVATION])
    assert found.uncertain == {n: frozenset({"unread"}) for n in (A, B, C)}
    assert set(found.affected) == {D} and found.held == {A, B, C, D}
    # nobody came to the assertion that A rests on, or to a set that it was selected from
    labels: Node = ("LabelSet", "labels", "1")
    for kind in ("LabelSet", "TrainingSet", "FeatureSet", "CandidateIndex", "ModelProgramVersion"):
        other = replace(base, edges=frozenset({edge(A, (kind, *labels[1:])), edge(C, A)}))
        found = impact(other, [ACTIVATION])
        assert set(found.uncertain) == {A, C, (kind, *labels[1:])} and not found.none
    leaf: Node = ("F1.FieldPolicy", "policy", "1")
    assert impact(replace(base, edges=frozenset({edge(A, leaf)})), [ACTIVATION]).none
    found = impact(base, [ACTIVATION])
    assert found.uncertain == {n: frozenset({"parent_not_read"}) for n in (A, B, C)}


def test_an_assertion_or_support_that_was_not_read_is_never_said_to_carry_nothing() -> None:
    """Not come to, not whole, of another version: nothing is known of what rests on it."""
    whole = graph(edge(A, ACTIVATION), read=frozenset({A, B, ACTIVATION}))
    assert impact(whole, [B]).none
    for asked in (assertion("never"), assertion("A", "2"), ("SupportAttachment", "s", "1")):
        for answer in (impact(whole, [asked, B]), full_impact(whole, [asked, B])):
            assert answer.unread_roots == (asked,)
            assert not answer.complete and not answer.none and not answer.uncertain
    lost = replace(whole, read=whole.read - {B}, unread={B: "accepted_index_differs"})
    assert impact(lost, [B]).unread_roots == (B,) and not impact(lost, [B]).none


@pytest.mark.parametrize(
    ("root", "code"),
    [
        (assertion("a", ""), "root_version_missing"),
        (("SemanticProgram", "p", ""), "root_version_missing"),
        (("F1.UseEvaluation", "u", "1"), "root_version_unknown"),
        (assertion("a", "1 "), "root_malformed"),
        (assertion("a\n"), "root_malformed"),
        (assertion("a\u2028"), "root_malformed"),
        (assertion("a\ud800"), "root_malformed"),
        (assertion(""), "root_malformed"),
        (("", "a", "1"), "root_malformed"),
        (("AssertionVersion", "a", 1), "root_malformed"),
        (("AssertionVersion", "a"), "root_malformed"),
        (["AssertionVersion", "a", "1"], "root_malformed"),
        ("a", "root_malformed"),
        (None, "root_malformed"),
    ],
)
def test_a_root_that_names_no_record_is_refused_not_answered_with_nothing(
    lineage: LineageWorld, root: Any, code: str
) -> None:
    lineage.records.accept("a")
    for ask in (
        lambda: impact(graph(edge(A, R)), [R, root]),
        lambda: full_impact(graph(edge(A, R)), [R, root]),
        lambda: lineage.graph().impact(lineage.conn, TENANT, [root]),
    ):
        with pytest.raises(CommitRefusal) as caught:
            ask()
        assert (caught.value.disposition, caught.value.code) == ("invalid", code)
    # a version that is spelled otherwise is another record: nobody read it
    assert impact(graph(edge(A, R)), [assertion("a", "01")]).unread_roots == (
        assertion("a", "01"),)  # fmt: skip


def test_a_component_is_whole_and_a_deep_or_wide_graph_is_walked() -> None:
    chain = [edge(assertion(f"n{i + 1}"), assertion(f"n{i}")) for i in range(3000)]
    fan = [edge(assertion(f"f{i}"), R) for i in range(3000)]
    known = frozenset({assertion("n0"), R}) | {e.child for e in (*chain, *fan)}
    found = impact(graph(*chain, *fan, read=known), [assertion("n0"), R])
    assert sorted(map(len, found.components), reverse=True)[:2] == [3000, 1]
    assert len(found.components) == 3001 and found.complete


def random_graph(seed: int) -> tuple[Graph, list[Node]]:
    """Edges from later nodes to earlier ones, some unread and some never come to. Every third node
    is an artifact: none is read, and some are described, by whom it may."""
    chance = random.Random(seed)
    nodes = [("LabelSet", f"n{i}", "1") if i % 3 == 0 else assertion(f"n{i}") for i in range(30)]
    edges = {edge(nodes[i], nodes[j], chance.choice(["value", "selection", "control"]))
             for i in range(1, 30) for j in range(i) if chance.random() < 0.06}  # fmt: skip
    unread = {n: "x" for n in nodes if chance.random() < 0.06}
    missed = {n for n in nodes if chance.random() < 0.04}
    read = {n for n in nodes if n[0] == ASSERTION} - set(unread) - missed
    left = [n for n in nodes if n[0] != ASSERTION and n not in unread]
    stated = {n: frozenset(g for g in "fgh" if chance.random() < 0.5) for n in left}
    accepted = {n: chance.choice("fgh") for n in left if chance.random() < 0.7}
    kept = frozenset(e for e in edges if e.child in read or stated.get(e.child))
    found = graph(read=frozenset(read), edges=kept, unread=unread, stated_in=stated,
                  accepted_in=accepted)  # fmt: skip
    return found, chance.sample(nodes, 3)


@pytest.mark.parametrize("seed", range(40))
def test_going_down_from_the_change_equals_a_full_scan(seed: int) -> None:
    found, roots = random_graph(seed)
    assert differences(impact(found, roots), full_impact(found, roots)) == ()


def test_two_answers_are_compared_by_their_sets_and_causes_never_by_counts() -> None:
    one = impact(graph(edge(A, R), edge(B, R)), [R])
    same = replace(one, counts=Counts(7, 7, 0, 0), basis="index", index_problems=("x",))
    assert differences(one, same) == ()
    for other, expected in (
        (impact(graph(edge(A, R), edge(C, R)), [R]), ("affected", "components")),
        (impact(graph(edge(A, R), edge(B, R, "value")), [R]), ("causes",)),
        (replace(one, cut={"A": 8}), ("base",)),
        (replace(one, roots=(A,)), ("roots",)),
        (replace(one, uncertain={C: frozenset({"unread"})}), ("uncertainty",)),
        (replace(one, uncovered=("exports",)), ("coverage",)),
        (replace(one, scopes=frozenset({"B"})), ("coverage",)),
        (replace(one, unread_roots=()), ("unread_roots",)),
    ):
        assert differences(one, other) == expected


# --- one pass over what was accepted ----------------------------------------------------------
def test_a_changed_program_reaches_the_assertions_made_under_it(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    lineage.records.accept("b", scope="B")
    world = lineage.graph(domains=every_domain())
    # activation-1 names program-1, whose closure names its rules, runtime and reviews
    for root in (ACTIVATION, ("SemanticProgram", "program-1", "1"),
                 ("DependencyManifest", "dependency-closure-1", "1"),
                 ("ArtifactDescriptor", "program-runtime_ref", "1")):  # fmt: skip
        found = world.impact(lineage.conn, TENANT, [root])
        assert {assertion("a"), assertion("b")} <= set(found.affected), root
        assert found.complete
    assert world.impact(lineage.conn, TENANT, [("ModelProgramVersion", "other", "1")]).none


@pytest.mark.parametrize("lost", ["activation-1", "dependency-closure-1"])
def test_a_program_that_is_not_kept_is_unknown_and_holds_what_was_made_under_it(
    lineage: LineageWorld, lost: str
) -> None:
    lineage.records.accept("a")
    lineage.records.lost.add(lost)
    found = lineage.graph(domains=every_domain()).impact(
        lineage.conn, TENANT, [("ModelProgramVersion", "other", "1")]
    )
    assert "unread" in found.uncertain[A2]
    assert found.uncertain[ACTIVATION] == frozenset({"unread"})
    assert not found.complete and not found.none


def test_an_unversioned_handle_is_one_record_under_both_its_kinds(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    subject = lineage.records.held[0].body["subject"]["id"]
    for kind in ("D201.SourceRecordHandleV2", "F3.SourceRecordHandle"):
        found = lineage.graph().impact(lineage.conn, TENANT, [(kind, subject, "")])
        assert set(found.affected) == {assertion("a")}


def test_support_rests_on_its_assertion_and_its_observations(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    node = lineage.records.attach("later", "a", "seen-again")
    world = lineage.graph(domains=every_domain())
    seen = ("C201.NativeObservationV2", "seen-again", "")
    roles = {"membership": A2, "value": seen,
             "inference": lineage.records.manifest("group-later"),
             "control": ("F1.UseEvaluation", "use-later", "")}  # fmt: skip
    for role, root in roles.items():
        found = world.impact(lineage.conn, TENANT, [root])
        assert found.affected.keys() == {node} and found.complete, root
        assert role in {e.role for e in found.affected[node]}
    assert world.impact(lineage.conn, TENANT, [node]).none  # it was read, and nothing rests on it
    lineage.records.attach("broken", "a", "x", broken=True)
    found = world.impact(lineage.conn, TENANT, [seen])
    assert found.uncertain == {("SupportAttachment", "broken", ""): frozenset({"unread"})}


def test_support_counts_from_its_own_commit(lineage: LineageWorld) -> None:
    """Not from that of the assertion it supports, which a base may well hold already."""
    lineage.records.accept("a")
    node = lineage.records.attach("later", "a", "seen-again")
    graph = lineage.graph(domains=every_domain())
    before = graph.impact(lineage.conn, TENANT, [A2], {"A": 1})
    assert not before.affected and before.none
    after = graph.impact(lineage.conn, TENANT, [A2], {"A": 2})
    assert set(after.affected) == {node} and after.complete


def test_support_whose_use_is_not_whole_is_unread(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    node = lineage.records.attach("later", "a", "seen-again")
    to, one = lineage.records.attachments[0]
    assert isinstance(one, Attached)
    lineage.records.attachments = [(to, replace(one, uses=({"f1_evaluation": None},)))]
    found = lineage.graph(domains=every_domain()).impact(lineage.conn, TENANT, [R])
    assert found.uncertain == {node: frozenset({"unread"})}


def test_a_group_without_assertions_counts_and_an_unreadable_one_is_unread(
    lineage: LineageWorld,
) -> None:
    lineage.records.accept("a")
    projection: Node = ("Projection", "p", "1")
    lineage.records.commit("plan", "A", artifacts=[projection], edges=[
        manifest_edge(projection, A2, "membership", "projection")])  # fmt: skip
    graph = lineage.graph(domains=every_domain())
    found = graph.impact(lineage.conn, TENANT, [A2])
    assert set(found.affected) == {projection} and found.complete
    assert found.cut == {"A": 2}
    lineage.records.unreadable.add("plan")
    found = graph.impact(lineage.conn, TENANT, [A2])
    assert found.uncertain == {("commit_group", "plan", ""): frozenset({"unread"})}
    assert not found.none and not found.complete


def test_more_support_than_is_read_is_said(
    lineage: LineageWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    lineage.records.accept("a")
    for name in ("s1", "s2"):
        lineage.records.attach(name, "a", "seen")
    monkeypatch.setattr(graph_module, "ATTACHED_MAX", 2)
    whole = lineage.graph(domains=every_domain())
    assert whole.impact(lineage.conn, TENANT, [A2]).complete
    monkeypatch.setattr(graph_module, "ATTACHED_MAX", 1)
    found = whole.impact(lineage.conn, TENANT, [R])
    assert set(found.uncertain) == {("SupportAttachment", "group-a", "")} and not found.none


def test_a_group_with_other_assertions_than_were_listed_is_unread(
    lineage: LineageWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    lineage.records.accept("a", group="g")
    lineage.records.accept("b", group="g")
    group = lineage.records.group
    short = lambda *a: replace(group(*a), assertions=group(*a).assertions[:1])  # noqa: E731
    monkeypatch.setattr(lineage.records, "group", short)
    found = lineage.graph(domains=every_domain()).impact(lineage.conn, TENANT, [R])
    assert names(found.uncertain) == {"a", "b"} and found.counts.unknown == 2


def test_another_tenants_assertion_is_not_in_the_graph(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    lineage.records.accept("theirs", tenant="t2")
    found = lineage.graph().impact(lineage.conn, TENANT, [ACTIVATION])
    assert set(found.affected) == {assertion("a")} and found.counts == Counts(1, 1, 0, 0)


# --- the bounds -------------------------------------------------------------------------------
class Ticks:
    """A clock that moves by one second each time it is read."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 1
        return self.now


@pytest.mark.parametrize(
    ("limits", "stopped"),
    [
        ({"nodes": 2}, "nodes"), ({"groups": 2}, "groups"), ({"edges": 1}, "edges"),
        ({"octets": 1}, "octets"), ({"seconds": 2.5}, "seconds"),
    ],
)  # fmt: skip
def test_a_bound_ends_the_pass_between_groups_and_holds_the_rest_whole(
    lineage: LineageWorld, limits: Any, stopped: str
) -> None:
    for n in range(4):
        lineage.records.accept(f"a{n}", scope="A" if n < 3 else "B")
    graph = lineage.graph(domains=every_domain(), limits=Limits(**limits), clock=Ticks())
    found = graph.impact(lineage.conn, TENANT, [assertion("none")])
    counts = found.counts
    assert found.stopped == stopped and not found.none and "B" in found.scopes
    assert counts.discovered == 4 and counts.remaining > 0
    assert counts.discovered == counts.processed + counts.remaining + counts.unknown


def test_an_acceptance_of_several_scopes_is_missing_from_each_that_it_is_in(
    lineage: LineageWorld,
) -> None:
    lineage.records.accept("a")
    lineage.records.accept("both", group="wide", scope="B")
    lineage.records.commit("wide", "C")
    graph = lineage.graph(domains=every_domain(), limits=Limits(groups=1))
    assert graph.impact(lineage.conn, TENANT, [A2]).scopes == {"B", "C"}
    # a base that has it in one scope and not in the other lacks it there
    cut = lineage.graph(domains=every_domain()).impact(lineage.conn, TENANT, [A2], {"A": 1, "C": 1})
    assert cut.scopes == {"B"}


def test_a_group_too_large_for_the_bound_is_not_read_in_part(lineage: LineageWorld) -> None:
    for name in "abc":
        lineage.records.accept(name, group="together")
    graph = lineage.graph(domains=every_domain(), limits=Limits(nodes=2))
    found = graph.impact(lineage.conn, TENANT, [ACTIVATION])
    assert not found.held and found.scopes == {"A"} and found.counts == Counts(3, 0, 3, 0)
    assert "group together" not in lineage.records.asked


def test_a_group_that_cannot_be_read_is_counted_and_held_apart(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    lineage.records.accept("b")
    lineage.records.accept("c", assertion("b"))
    lineage.records.unreadable.add("group-b")
    graph = lineage.graph(domains=every_domain())
    found = graph.impact(lineage.conn, TENANT, [assertion("a")])
    assert found.counts == Counts(3, 2, 0, 1) and not found.affected
    assert found.uncertain == {assertion(n): frozenset({"unread"}) for n in "bc"}


@pytest.mark.parametrize("asked", range(1, 12))
def test_the_time_bound_covers_groups_programs_and_domains(
    lineage: LineageWorld, asked: int
) -> None:
    """Whichever call it ends before, the answer says so and is never that nothing rests on it."""
    lineage.records.accept("a")
    lineage.records.accept("b", scope="B")
    made: Node = ("Export", "e", "1")
    domains = every_domain(exports=[edge(made, A2)])
    graph = lineage.graph(domains=domains, limits=Limits(seconds=asked), clock=Ticks())
    found = graph.impact(lineage.conn, TENANT, [A2])
    assert found.stopped == "seconds" and not found.complete and not found.none
    assert made in found.affected or "exports" in found.uncovered or found.scopes
    # what a program rests on is held too, if there was no time to read it
    if "artifact activation-1" not in lineage.records.asked and assertion("b") in found.held:
        assert found.uncertain[assertion("b")] == frozenset({"unread", "parent_not_read"})


def test_no_program_is_read_after_the_bound(
    lineage: LineageWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    lineage.records.accept("a")
    ticks, read = Ticks(), lineage.records.group

    def slow(*args: Any) -> Any:
        ticks.now = 1000.0
        return read(*args)

    monkeypatch.setattr(lineage.records, "group", slow)
    graph = lineage.graph(domains=every_domain(), limits=Limits(seconds=100), clock=ticks)
    found = graph.impact(lineage.conn, TENANT, [A2])
    assert lineage.records.asked[-1] == "group group-a" and found.stopped == "seconds"
    assert found.uncertain[ACTIVATION] == frozenset({"unread"}) and not found.complete


def test_an_ended_pass_never_loses_a_domain_it_did_not_ask(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    slow = every_domain()
    ticks = Ticks()
    slow["canonical_bundles"].before = lambda name: setattr(ticks, "now", 1000.0)
    graph = lineage.graph(domains=slow, limits=Limits(seconds=100), clock=ticks)
    found = graph.impact(lineage.conn, TENANT, [A2])
    # one had its last word after the bound: it is asked nothing more, and so is no other
    assert found.stopped == "seconds" and not found.none
    assert set(found.uncovered) == set(DOMAINS) - {"identity_resolution", "canonical_bundles"}


@pytest.mark.parametrize("value", [0, -1, float("inf"), float("nan"), None, True, "5"])
def test_a_bound_is_finite_and_positive(value: Any) -> None:
    with pytest.raises(ValueError, match="finite positive"):
        Limits(nodes=value)


# --- the base ---------------------------------------------------------------------------------
def test_a_stated_base_counts_only_what_was_accepted_by_it(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    lineage.records.accept("b")
    lineage.records.accept("c", scope="B")
    graph = lineage.graph(domains=every_domain())
    found = graph.impact(lineage.conn, TENANT, [ACTIVATION], {"A": 1})
    assert set(found.affected) == {assertion("a")}
    assert found.scopes == {"B"} and not found.complete  # the base does not say what is there


@pytest.mark.parametrize(
    ("answer", "code"),
    [(None, "knowledge_vector_unavailable"), (False, "inconsistent_knowledge_vector")],
)
def test_an_incoherent_or_unknown_base_is_refused(
    lineage: LineageWorld, answer: Any, code: str
) -> None:
    lineage.records.accept("a")
    lineage.records.incoherent = answer
    with pytest.raises(Exception, match=code):
        lineage.graph().impact(lineage.conn, TENANT, [ACTIVATION], {"A": 1})


# --- the index ----------------------------------------------------------------------------------
def indexed(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    lineage.records.accept("b", assertion("a"))
    lineage.records.accept("c", assertion("b"), scope="B")
    lineage.records.accept("d")


def test_a_proved_index_answers_what_a_full_scan_of_the_manifests_does(
    lineage: LineageWorld,
) -> None:
    indexed(lineage)
    records = lineage.records
    proved = lineage.graph(coverage=coverage_of(records))
    for root in (assertion("a"), assertion("b"), ACTIVATION, ("SemanticProgram", "program-1", "1"),
                 ("C201.NativeObservationV2", "observation-d", "")):  # fmt: skip
        by_index = proved.impact(lineage.conn, TENANT, [root])
        full = full_impact(lineage.graph().graph(lineage.conn, TENANT, [root]), [root])
        assert by_index.basis == "index" and full.basis == "manifests"
        # what these rows never hold is said: attachments, and a manifest's other children
        assert differences(by_index, full) == ("coverage",)
        assert set(by_index.uncovered) - set(full.uncovered) == {
            "SupportAttachment", "DependencyManifest"}  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"complete": False}, "index_incomplete"),
        ({"complete": 1}, "index_incomplete"),
        ({"codec": "another/1"}, "index_codec_differs"),
        ({"parent_scopes": frozenset({"A"})}, "index_scope_uncovered"),
        ({"knowledge": {"A": 2, "B": 1}}, "index_cut_differs"),
        ({"knowledge": {"A": 4, "B": 1}}, "index_cut_differs"),
        ({"checksum": "0" * 64}, "index_checksum_differs"),
    ],
)
def test_an_index_that_does_not_prove_its_coverage_is_not_believed(
    lineage: LineageWorld, changes: Any, problem: str
) -> None:
    indexed(lineage)
    coverage = coverage_of(lineage.records, **changes)
    lineage.records.answers["index"] = []  # and its rows say that nothing rests on anything
    found = lineage.graph(coverage=coverage).impact(lineage.conn, TENANT, [assertion("a")])
    assert found.basis == "manifests" and problem in found.index_problems
    assert {assertion("b"), assertion("c")} == set(found.affected)


def test_an_empty_or_short_index_is_never_an_empty_answer(lineage: LineageWorld) -> None:
    indexed(lineage)
    whole = lineage.records.index(None, TENANT, {"A": 9, "B": 9}, 10**6)
    for rows in ([], [e for e in whole if e.child != assertion("c")]):
        lineage.records.answers["index"] = rows
        coverage = coverage_of(lineage.records)  # it even has the checksum of those rows
        found = lineage.graph(coverage=coverage).impact(lineage.conn, TENANT, [assertion("a")])
        assert found.index_problems == ("index_children_differ",)
        assert {assertion("b"), assertion("c")} == set(found.affected)


@pytest.mark.parametrize("current", [None, "raises", object()])
def test_a_coverage_owner_that_says_nothing_proves_nothing(
    lineage: LineageWorld, current: Any
) -> None:
    indexed(lineage)

    class Owner:
        def current(self, conn: Any, tenant_id: str) -> Any:
            if current == "raises":
                raise RuntimeError("synthetic")
            return current

    found = lineage.graph(coverage=Owner()).impact(lineage.conn, TENANT, [assertion("a")])
    assert found.index_problems == ("index_coverage_unproved",) and found.affected


def test_an_index_beyond_the_bound_is_left_for_the_bounded_scan(lineage: LineageWorld) -> None:
    indexed(lineage)
    count = len(lineage.records.index(None, TENANT, {"A": 9, "B": 9}, 10**6))
    coverage = coverage_of(lineage.records)
    for edges, basis in ((count, "index"), (count - 1, "manifests")):
        graph = lineage.graph(coverage=coverage, limits=Limits(edges=edges))
        assert graph.impact(lineage.conn, TENANT, [ACTIVATION]).basis == basis


# --- the consumer domains -----------------------------------------------------------------------
def test_every_domain_that_nobody_answers_for_is_said(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    assert lineage.graph().impact(lineage.conn, TENANT, [R]).uncovered == DOMAINS
    connected = every_domain()
    del connected["backups"]
    assert lineage.graph(domains=connected).impact(lineage.conn, TENANT, [R]).uncovered == (
        "backups",)  # fmt: skip
    with pytest.raises(ValueError, match="no such consumer domain"):
        lineage.graph(domains={"else": Domain()})


def test_a_domain_is_asked_again_for_what_another_one_added(lineage: LineageWorld) -> None:
    a = lineage.records.accept("a")
    query, export, copy = ("QueryResult", "q", "1"), ("Export", "e", "1"), ("Copy", "c", "1")
    domains = every_domain(query_results=[edge(query, a)], exports=[edge(export, query)],
                           delivered_copies=[edge(copy, export)])  # fmt: skip
    found = lineage.graph(domains=domains).impact(lineage.conn, TENANT, [ACTIVATION])
    assert {a, query, export, copy} <= set(found.affected) and found.complete


OUT: Node = ("Copy", "c", "1")


@pytest.mark.parametrize("answer", [
    None, "text", [object()], [edge(A, R)], {},
    [edge(OUT, R)],  # of a parent that nobody asked about
    [edge(assertion("x"), A2)], [edge(("SupportAttachment", "x", "1"), A2)],  # not its nodes
    [edge(("F3.SourceRecordHandle", "h", ""), A2)],
    [Edge(OUT, A2, "membership", "whatever", "/status")], [Edge(OUT, A2, "seen", "evidence", "/")],
    [Edge(OUT, A2, "value", "policy", "/")], [Edge(OUT, A2, "selection", "evidence", None)],  # type: ignore[arg-type]
    [edge(("Copy", "", "1"), A2)], [edge(("Copy", "c", None), A2)],  # type: ignore[arg-type]
    [edge(("Copy", "c"), A2)], [edge(OUT, A2), edge(("Copy", "c ", "1"), A2)],  # type: ignore[arg-type]
])  # fmt: skip
def test_a_domain_that_answers_anything_else_is_not_covered(
    lineage: LineageWorld, answer: Any
) -> None:
    lineage.records.accept("a")
    domains = every_domain()
    domains["exports"].answers["dependents"] = answer
    found = lineage.graph(domains=domains).impact(lineage.conn, TENANT, [ACTIVATION])
    assert found.uncovered == ("exports",) and not found.none
    assert set(found.held) == {A2}  # nor is any part of it believed
    domains["exports"].answers.clear()
    domains["exports"].fails.add("dependents")
    assert not lineage.graph(domains=domains).impact(lineage.conn, TENANT, [R]).none


def test_a_domain_that_answers_more_than_the_bound_is_not_covered(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    domains = every_domain(exports=[edge(("Copy", str(n), "1"), A2) for n in range(200)])
    said = lineage.graph(domains=domains, limits=Limits(edges=150))
    assert said.impact(lineage.conn, TENANT, [ACTIVATION]).uncovered == ("exports",)
    said = lineage.graph(domains=domains, limits=Limits(edges=200))
    assert said.impact(lineage.conn, TENANT, [ACTIVATION]).uncovered == ()


def test_an_endless_domain_is_ended_and_said(lineage: LineageWorld) -> None:
    class Endless:
        def dependents(self, conn: Any, tenant: str, parents: Any, cut: Any, most: int) -> Any:
            return [edge(("Copy", f"{p[1]}+", "1"), p) for p in parents]

    lineage.records.accept("a")
    domains = every_domain() | {"exports": Endless()}
    found = lineage.graph(domains=domains).impact(lineage.conn, TENANT, [ACTIVATION])
    assert "exports" in found.uncovered and not found.complete


def test_a_manifest_edge_of_another_child_counts_too(lineage: LineageWorld) -> None:
    lineage.records.accept("a")
    projection: Node = ("Projection", "p", "1")
    lineage.records.beside["group-a"] = [manifest_edge(projection, assertion("a"), "membership",
                                                       "projection")]  # fmt: skip
    found = lineage.graph().impact(lineage.conn, TENANT, [ACTIVATION])
    assert projection in found.affected


def test_an_artifact_that_a_manifest_follows_is_read_with_every_field_it_names(
    lineage: LineageWorld,
) -> None:
    lineage.records.accept("a")
    first: Node = ("Projection", "p", "1")
    second: Node = ("Projection", "q", "1")
    stated = manifest_edge(first, A2, "membership", "projection")
    stated["field_selectors"] = ["/one", "/two"]
    follows = manifest_edge(second, first, "membership", "projection")
    lineage.records.commit("plan", "A", artifacts=[first, second], edges=[stated, follows])
    graph = lineage.graph(domains=every_domain())
    assert graph.impact(lineage.conn, TENANT, [("entity_anchor", "elsewhere", "")]).none
    found = graph.impact(lineage.conn, TENANT, [A2])
    assert set(found.affected) == {first, second} and found.complete
    assert {e.selector for e in found.affected[first]} == {"/one", "/two"}


@pytest.mark.parametrize("by", ["itself", "another", "nobody"])
def test_an_artifact_is_read_only_where_the_change_that_accepted_it_describes_it(
    lineage: LineageWorld, by: str
) -> None:
    """What anybody else says of it is an edge, and does not end the doubt."""
    labels: Node = ("LabelSet", "l", "1")
    policy, unrelated = ("F1.FieldPolicy", "fp", "1"), ("TrainingSet", "t", "1")
    a = lineage.records.accept("a", manifest_edge(A2, labels, "label", "calibration"))
    if by == "another":
        lineage.records.commit("labels", "A", artifacts=[labels])  # its manifest says nothing
    graph = lineage.graph(domains=every_domain())
    held = {labels: frozenset({"parent_not_read"}), a: frozenset({"parent_not_read"})}
    assert graph.impact(lineage.conn, TENANT, [unrelated]).uncertain == held
    lineage.records.commit("later", "A", edges=[manifest_edge(labels, policy, "control", "policy")],
                           artifacts=[labels] if by == "itself" else [])  # fmt: skip
    found = graph.impact(lineage.conn, TENANT, [unrelated])
    assert found.none == (by == "itself")
    assert found.uncertain == ({} if by == "itself" else held)
    # one more that speaks of it neither helps nor harms
    lineage.records.commit("last", "A", edges=[manifest_edge(labels, policy, "control", "policy")])
    assert graph.impact(lineage.conn, TENANT, [unrelated]).uncertain == found.uncertain
    below = graph.impact(lineage.conn, TENANT, [policy])
    assert set(below.affected) == {labels, a}  # whoever says so
    for root in (unrelated, policy):
        whole = graph.graph(lineage.conn, TENANT, [root])
        assert differences(impact(whole, [root]), full_impact(whole, [root])) == ()


def test_the_change_of_an_assertion_does_not_speak_for_what_the_assertion_rests_on(
    lineage: LineageWorld,
) -> None:
    labels: Node = ("LabelSet", "l", "1")
    a = lineage.records.accept("a", manifest_edge(A2, labels, "label", "calibration"))
    lineage.records.beside["group-a"] = [
        manifest_edge(labels, ("F1.FieldPolicy", "fp", "1"), "control", "policy")]  # fmt: skip
    found = lineage.graph(domains=every_domain()).impact(
        lineage.conn, TENANT, [("TrainingSet", "t", "1")])  # fmt: skip
    assert set(found.uncertain) == {labels, a} and not found.none


def test_a_generation_reference_is_exact() -> None:
    held = coverage_of(LineageWorld().records).current(None, TENANT)
    assert held.generation == VersionRef("ReverseIndexGeneration", "generation-1", "1", "d" * 64)
