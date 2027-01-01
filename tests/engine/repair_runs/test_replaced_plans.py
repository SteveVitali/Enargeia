"""What a plan that takes the place of another, in the same run or in an heir's, may leave out and
let go."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest

from engine.causal_lineage import (
    TRIGGERS,
    Classified,
    DependencyGraph,
    Edge,
    Graph,
    Node,
    contain,
    impact,
)
from engine.repair_runs import GraphImpacts, NewPlan, Replan, RunView, StoredHolds, rows
from tests.support.canonical_commits import TENANT
from tests.support.causal_lineage import every_domain, manifest_edge
from tests.support.repair_rows import RowsWorld
from tests.support.repair_runs import (
    FREE,
    ROOT_NODE,
    RepairWorld,
    new_plan,
    node_plan,
    the_change,
)

from .support import GraphWorld, refused

CONN: Any = None
MISTAKE: Node = ("AssertionVersion", "onne", "1")
RECORD: Node = ("LabelSet", "labels", "1")
ELSEWHERE = "another-tenant"


def held(world: RepairWorld) -> Any:
    return StoredHolds().held(world.conn, TENANT)


def naming(over: GraphWorld, named: list[Node], *asked: Node, **members: Any) -> NewPlan:
    """A plan that holds what all of ``asked`` reach, and names only ``named`` as its roots."""
    found, graph = over.graph.impact_and_graph(CONN, TENANT, asked)
    plan = contain(found, Classified(TRIGGERS["source_correction"]), graph.scope_of, graph.read)
    return new_plan(plan, roots=named, **members)


# --- a root that is left out ---------------------------------------------------------------------


@dataclass(frozen=True)
class Left:
    """The root beside ``one`` that the next plan does not name, what was accepted before the
    first plan and what happens before the next one."""

    root: Node = MISTAKE
    before: Callable[[GraphWorld], Any] = lambda over: None
    since: Callable[[GraphWorld], Any] = lambda over: None
    dropped: bool = False


def no_answer(over: Any) -> None:
    over.graph = None  # whatever is asked of it raises


CASES = {
    "nothing ever had the name": Left(dropped=True),
    "only something else was accepted since": Left(
        since=lambda over: over.accept("unrelated"), dropped=True
    ),
    "another tenant has it, and nobody is told": Left(
        since=lambda over: over.records.accept("onne", tenant=ELSEWHERE), dropped=True
    ),
    "it was accepted": Left(before=lambda over: over.accept("onne")),
    "it was accepted after the first plan": Left(since=lambda over: over.accept("onne")),
    "it was accepted and cannot be read now": Left(
        before=lambda over: over.accept("onne"),
        since=lambda over: over.records.unreadable.add("group-onne"),
    ),
    "something else cannot be read": Left(
        before=lambda over: over.accept("other"),
        since=lambda over: over.records.unreadable.add("group-other"),
    ),
    "something rests on it": Left(since=lambda over: over.accept("rests", MISTAKE)),
    "of its kind nobody can tell": Left(root=RECORD),
    "nobody answers": Left(since=no_answer),
}


@pytest.mark.parametrize("handed", [False, True])
@pytest.mark.parametrize("case", CASES)
def test_only_a_root_that_nothing_ever_had_the_name_of_is_left_out(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch, case: str, handed: bool
) -> None:
    left, over = CASES[case], GraphWorld(in_memory, monkeypatch)
    one = over.accept("one")
    left.before(over)
    run = in_memory.go(in_memory.request(over.plan(one, left.root)), "contained")
    name = {"name": "next"} if handed else {"version": "2"}
    plan = naming(over, [one], one, left.root, **name)  # it holds the same
    other = in_memory.another_job()
    if handed:
        heir = in_memory.request(plan, run="next", effect="next-1", actor=other)
        in_memory.go(heir, "contained", actor=other)
    else:
        run = in_memory.go(run, "stale")
    left.since(over)

    def replaced() -> RunView:
        if handed:
            return in_memory.go(run, "cancelled", replacement="next")
        return in_memory.go(run, "contained", replan=Replan("effect-2", plan))

    if left.dropped:
        assert replaced().state == ("cancelled" if handed else "contained")
    else:
        code = "replacement_unfit" if handed else "plan_drops_roots"
        assert refused(replaced, in_memory) == code


def test_a_repair_that_named_a_root_by_mistake_comes_to_its_end(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    over = GraphWorld(in_memory, monkeypatch)
    one, free = over.accept("one"), over.accept("free")
    first = over.plan(one, MISTAKE)
    assert first.plan["impact_complete"] is False
    assert over.plan(one, RECORD).plan["impact_complete"] is True  # so that one may well stay
    run = in_memory.go(in_memory.request(first), "contained", "stale")
    run = in_memory.go(run, "contained", replan=Replan("effect-2", over.plan(one, version="2")))
    assert held(in_memory).blocks(one) and not held(in_memory).blocks(free)
    run = in_memory.go(run, "planning", "planned", "staging", "ready", change=the_change())
    in_memory.accept()
    run = in_memory.go(in_memory.go(run, "committed", change=the_change()), "propagating")
    in_memory.settle(run)
    in_memory.commits.x("UPDATE g2_contract.outbox SET state = 'done'")
    assert in_memory.go(run, "completed").state == "completed"


@pytest.mark.parametrize(("never", "state"), [({ROOT_NODE}, "contained"), (set(), ""), (None, "")])
def test_the_owner_of_the_impact_says_which_root_nothing_had_the_name_of(
    repairs: RepairWorld, never: Any, state: str
) -> None:
    run = repairs.request(new_plan(roots=[ROOT_NODE, MISTAKE]))
    run = repairs.go(run, "contained", "stale")
    other = repairs.another_job()
    taking = repairs.request(new_plan(name="next", roots=[MISTAKE]), run="next", effect="next-1",
                             actor=other)  # fmt: skip
    repairs.go(taking, "contained", actor=other)
    repairs.fixture.never = None if never is None else frozenset(never)
    again = Replan("effect-2", new_plan(version="2", roots=[MISTAKE]))
    if state:
        assert repairs.go(run, "contained", replan=again).state == state
        return
    assert refused(lambda: repairs.go(run, "contained", replan=again), repairs) == (
        "plan_drops_roots"
    )
    assert refused(lambda: repairs.go(run, "cancelled", replacement="next"), repairs) == (
        "replacement_unfit"
    )


@dataclass(frozen=True)
class OneGraph:
    """The dependency graph, as it was read."""

    found: Graph

    def impact_and_graph(self, conn: Any, tenant_id: str, roots: Any, cut: Any = None) -> Any:
        return impact(self.found, roots), self.found


SUPPORT: Node = ("SupportAttachment", "seen", "1")


@pytest.mark.parametrize(
    ("members", "shown"),
    [
        ({}, {MISTAKE, SUPPORT}),
        ({"uncovered": ("exports",)}, None),  # what rests on a name may be there
        ({"uncovered": ("SupportAttachment",)}, None),  # as on the index
        ({"read": frozenset({MISTAKE})}, {SUPPORT}),
        ({"accepted_in": {SUPPORT: "group-1"}}, {MISTAKE}),
        ({"scopes": frozenset({"B"})}, None),
        ({"stopped": "seconds"}, None),
        ({"unread": {FREE: "accepted_rows_differ"}}, None),
    ],
)
def test_what_the_graph_can_tell_of_a_name_that_it_did_not_read(members: Any, shown: Any) -> None:
    graph: Any = OneGraph(Graph(**{"cut": {"A": 1}, "read": frozenset(), "edges": frozenset()}
                                | members))  # fmt: skip
    asked = frozenset({MISTAKE, SUPPORT, RECORD})
    assert GraphImpacts(graph).never_accepted(CONN, TENANT, asked) == shown


@pytest.mark.parametrize(
    ("root", "code"),
    [
        (("AssertionVersion", "one", ""), "root_version_missing"),
        (("entity_anchor", "one", "1"), "root_version_unknown"),
        (("AssertionVersion", " one", "1"), "root_malformed"),
    ],
)
def test_a_root_that_no_record_can_have_the_name_of_is_refused(
    in_memory: RowsWorld, root: Node, code: str
) -> None:
    """The dependency graph would refuse every question about it."""
    plan = new_plan(roots=[ROOT_NODE, root])
    assert refused(lambda: in_memory.request(plan), in_memory) == code


COPY: Node = ("Export", "copy", "1")


class Silent:
    """A consumer domain that gives no answer."""

    def dependents(self, *_asked: Any) -> None:
        return None


@pytest.mark.parametrize("handed", [False, True])
def test_no_root_is_left_out_while_a_domain_does_not_answer(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch, handed: bool
) -> None:
    """A copy rests on the mistaken name, and only its own domain could say so."""
    over = GraphWorld(in_memory, monkeypatch)
    one = over.accept("one")
    domains = every_domain(exports=[Edge(COPY, MISTAKE, "membership", "projection", "/x")])
    over.graph = DependencyGraph(over.records, domains=domains)
    run = in_memory.go(in_memory.request(over.plan(one, MISTAKE)), "contained")
    name = {"name": "next"} if handed else {"version": "2"}
    plan = naming(over, [one], one, MISTAKE, **name)
    if handed:
        other = in_memory.another_job()
        heir = in_memory.request(plan, run="next", effect="next-1", actor=other)
        in_memory.go(heir, "contained", actor=other)
    else:
        run = in_memory.go(run, "stale")
    again = Replan("effect-2", plan)
    for exports in (domains["exports"], Silent()):
        over.graph = DependencyGraph(over.records, domains=domains | {"exports": exports})
        if handed:
            code = refused(lambda: in_memory.go(run, "cancelled", replacement="next"), in_memory)
            assert code == "replacement_unfit"
        else:
            code = refused(lambda: in_memory.go(run, "contained", replan=again), in_memory)
            assert code == "plan_drops_roots"
    assert held(in_memory).blocks(COPY)


# --- what a plan lets go -------------------------------------------------------------------------


def test_a_plan_that_holds_everything_lets_no_closed_domain_go(in_memory: RowsWorld) -> None:
    """Whatever it says of a domain, it calls nothing clear, so nothing has to be proven."""
    closed = node_plan("source_correction", known=(), domains=["exports"])
    run = in_memory.go(in_memory.request(new_plan(closed)), "contained", "stale")
    everything = new_plan(node_plan("source_correction", known=()), version="2")
    assert everything.plan["impact_complete"] is False
    run = in_memory.go(run, "contained", replan=Replan("effect-2", everything))
    assert run.state == "contained" and held(in_memory).blocks(("Export", "any", "1"), "exports")


def described(over: GraphWorld) -> tuple[Node, Node]:
    """A root, and an assertion that rests on ``RECORD`` and not on the root."""
    root = over.accept("r")
    source = manifest_edge(RECORD, ("F1.SourceResource", "s", "1"))
    over.records.commit("makes", "A", tenant=TENANT, artifacts=[RECORD], edges=[source])
    return root, over.accept("a", RECORD)


def describe_again(over: GraphWorld, root: Node) -> None:
    """Another change says that ``RECORD`` rests on the root, and so does the assertion."""
    over.records.commit("again", "A", tenant=TENANT, edges=[manifest_edge(RECORD, root)])


def whole(root: Node, base: dict[str, int], *, recorded: bool, **members: Any) -> NewPlan:
    """Everything is held. Only the plan names the base, unless it is ``recorded`` too."""

    def name_base(body: dict[str, Any]) -> None:
        body["base_snapshot"] = [{"scope_id": s, "sequence": n} for s, n in base.items()]

    plan = node_plan("source_correction", held=(), known=(), base=base if recorded else {},
                     scopes=["A"])  # fmt: skip
    return new_plan(plan, roots=[root], change=name_base, **members)


@pytest.mark.parametrize("grown", [False, True])
def test_a_new_plan_lets_nothing_go_that_is_reached_now(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch, grown: bool
) -> None:
    """At its own base, which is no older, nothing was known of it yet."""
    over = GraphWorld(in_memory, monkeypatch)
    root, rests = described(over)
    early, base = over.plan(root, version="2"), over.graph.base(CONN, TENANT, None)
    run = in_memory.go(in_memory.request(whole(root, base, recorded=True)), "contained", "stale")
    replan = Replan("effect-2", early)
    if not grown:
        over.accept("unrelated")
        in_memory.go(run, "contained", replan=replan)
        assert not held(in_memory).blocks(rests)
        return
    describe_again(over, root)
    assert refused(lambda: in_memory.go(run, "contained", replan=replan), in_memory) == (
        "impact_grew"
    )
    assert held(in_memory).blocks(rests)
    late = Replan("effect-2", over.plan(root, version="2"))
    in_memory.go(run, "contained", replan=late)
    assert held(in_memory).blocks(rests)


def test_the_base_of_a_plan_counts_where_its_record_has_none(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    over = GraphWorld(in_memory, monkeypatch)
    root, rests = described(over)
    early, before = over.plan(root, version="2"), over.graph.base(CONN, TENANT, None)
    describe_again(over, root)
    last = over.graph.base(CONN, TENANT, None)
    assert before != last
    run = in_memory.request(whole(root, last, recorded=False))
    run = in_memory.go(run, "contained", "stale")
    other = in_memory.another_job()
    older = whole(root, before, recorded=False, name="next")
    in_memory.go(in_memory.request(older, run="next", effect="next-1", actor=other), "contained",
                 actor=other)  # fmt: skip
    assert refused(lambda: in_memory.go(run, "cancelled", replacement="next"), in_memory) == (
        "replacement_unfit"
    )
    for plan in (early, whole(root, before, recorded=False, version="2")):
        replan = Replan("effect-2", plan)
        assert refused(lambda r=replan: in_memory.go(run, "contained", replan=r), in_memory) == (
            "plan_base_older"
        )
    assert held(in_memory).blocks(rests)
    same = Replan("effect-2", whole(root, last, recorded=False, version="2"))
    assert in_memory.go(run, "contained", replan=same).state == "contained"


# --- the scopes of an acceptance -----------------------------------------------------------------


@pytest.mark.parametrize("named", ["A", b"A", None, 1, ["A", ""], ["A", 1], ["A\0"], iter(["A"])])
def test_the_scopes_of_a_change_are_a_collection_of_names(in_memory: RowsWorld, named: Any) -> None:
    """A text alone would be read as its letters, and lock nothing."""
    plan = new_plan(node_plan("source_correction", complete=True))
    run = in_memory.ready(in_memory.request(plan), change=the_change())
    in_memory.conn.log.clear()
    code = refused(
        lambda: in_memory.runs.require_acceptable(
            in_memory.conn, in_memory.actor(), run.run_id, the_change(), named
        ),
        in_memory,
    )
    assert code in ("scopes_malformed", "identifier_malformed")
    assert not any("control_scope" in text for text in in_memory.conn.log)


def test_the_acting_scope_is_taken_with_those_of_the_change(
    in_memory: RowsWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kernel takes it too, and an acceptance that owns both has them in one order."""
    plan = new_plan(node_plan("source_correction", complete=True))
    run = in_memory.ready(in_memory.request(plan), change=the_change())
    taken: list[list[str]] = []
    monkeypatch.setattr(rows, "take_scopes", lambda conn, scopes: taken.append(sorted(scopes)))
    for named in (["B"], ("A", "B")):
        in_memory.runs.require_acceptable(
            in_memory.conn, in_memory.actor(), run.run_id, the_change(), named
        )
    assert taken == [["A", "B"]] * 2
