"""What a reader may be told of a lineage and of an impact: a withheld record is held for, and
never told of (ADR-296)."""

from __future__ import annotations

import contextlib
import copy
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import Answer, Limits, Question, answer, reads
from engine.semantic_acceptance import ASSERTION, AssertionIdentity
from tests.support.canonical_commits import available_witness
from tests.support.causal_lineage import LineageWorld, assertion, manifest_edge, receipt_of
from tests.support.deadlines import time_limit
from tests.support.normalization import AT
from tests.support.semantic_eligibility import TENANT

ABSENT = ("absent", "artifact_absent")
UNKNOWN = ("unavailable", "artifact_unknown")


def named(name: str) -> AssertionIdentity:
    return AssertionIdentity(name, "1")


def reading(world: LineageWorld, at: datetime = AT, tenant: str = TENANT) -> Any:
    return world.reader().reading(world.conn, tenant, at)


def asked(name: str, last: str, **members: Any) -> Question:
    """Everything that rests on ``name``, as of the group of ``last``."""
    cut = receipt_of(f"group-{last}")
    whole = Question((assertion(name),), cut, "outbound", frozenset(), 3, 200, 500)
    return replace(whole, **members)


def told(world: LineageWorld, name: str, question: Question) -> Answer:
    found = reading(world).ask(named(name), question)
    verdicts = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    return answer(found, verdicts)


def refusal(read: Callable[[], Any]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        read()
    return caught.value.disposition, caught.value.code


def ids(entries: Any) -> list[str]:
    return [node[1] for node, _ in entries]


@pytest.fixture
def world(lineage: LineageWorld) -> LineageWorld:
    """d rests on c, c on b, b on a; e on nothing."""
    a = lineage.records.accept("a")
    b = lineage.records.accept("b", a)
    c = lineage.records.accept("c", b, scope="B")
    lineage.records.accept("d", c)
    lineage.records.accept("e")
    return lineage


# --- one artifact and the list ------------------------------------------------------------------
def test_an_assertion_is_told_with_what_its_body_names(world: LineageWorld) -> None:
    one = reading(world).about(named("b"))
    kinds = {p.node[0] for p in one.parents}
    assert {"C201.NativeObservationV2", "ActivationBinding"} <= kinds
    assert all(p.roles for p in one.parents)
    held = next(h for h in world.records.held if h.row.identity == named("b"))
    assert one.digest == held.accepted.ref.digest
    assert [row.identity for row, _ in one.beside] == [named("a")]
    activation = next(p for p in one.parents if p.node[0] == "ActivationBinding")
    stated = str(held.body)
    assert activation.digest is not None and activation.digest in stated


def test_a_list_has_the_latest_first_and_only_what_may_be_told(world: LineageWorld) -> None:
    rows, unknown = reading(world).listing()
    assert [r.identity.assertion_id for r in rows] == ["e", "d", "c", "b", "a"] and not unknown
    world.use.denied.add("use-c")
    rows, unknown = reading(world).listing()
    assert [r.identity.assertion_id for r in rows] == ["e", "d", "b", "a"] and not unknown
    world.use.unknown.add("use-e")
    rows, unknown = reading(world).listing()
    assert [r.identity.assertion_id for r in rows] == ["d", "b", "a"] and unknown
    rows, _ = reading(world).listing("a")
    assert [r.identity.assertion_id for r in rows] == ["a"]


def test_a_withheld_one_another_tenants_and_none_are_the_same(world: LineageWorld) -> None:
    world.records.accept("theirs", tenant="t2")
    world.use.denied.add("use-a")
    for name in ("a", "theirs", "never"):
        assert refusal(lambda name=name: reading(world).about(named(name))) == ABSENT  # type: ignore[misc]
    world.use.unknown.add("use-b")
    assert refusal(lambda: reading(world).about(named("b"))) == UNKNOWN


def test_a_group_that_cannot_be_read_says_no_more_than_that(world: LineageWorld) -> None:
    world.records.unreadable.add("group-a")
    assert refusal(lambda: reading(world).about(named("a"))) == UNKNOWN


def test_a_parent_that_only_the_manifest_states_is_told_if_it_may_be(world: LineageWorld) -> None:
    frame = ("CoverageManifest", "searched", "1")
    f = assertion("f")
    world.records.accept("f", assertion("a"),
                         manifest_edge(f, frame, "context", "negative_coverage"))  # fmt: skip
    one = reading(world).about(named("f"))
    assert [row.identity for row, _ in one.beside] == [named("a")]
    assert "searched" not in repr([p.node for p in one.parents])  # not named, not said either
    world.use.denied.add("use-a")
    assert reading(world).about(named("f")).beside == ()


# --- a question about the graph -----------------------------------------------------------------
def test_an_impact_is_every_told_assertion_below_nearest_first(world: LineageWorld) -> None:
    found = told(world, "a", asked("a", "e"))
    assert ids(found.below) == ["b", "c", "d"] and found.above == ()
    assert all(digest is not None for _, digest in found.below)


def test_an_impact_stands_at_the_stated_base(world: LineageWorld) -> None:
    assert ids(told(world, "a", asked("a", "b")).below) == ["b"]
    assert refusal(lambda: told(world, "d", asked("d", "a"))) == ("invalid", "root_after_cut")
    for absent in ("never", "f"):
        assert refusal(lambda absent=absent: told(world, "a", asked("a", absent))) == (  # type: ignore[misc]
            "absent", "cut_absent")  # fmt: skip
    exact = receipt_of("group-e")
    for changed in ({"digest": "d" * 64}, {"version": "2"}, {"kind": "Receipt"}, {"id": "group-e"}):
        cut = replace(exact, **changed)  # the ID of the group is no name of its receipt
        found = refusal(lambda cut=cut: told(world, "a", asked("a", "e", cut=cut)))  # type: ignore[misc]
        assert found == ("absent", "cut_absent"), changed
    world.use.denied.add("use-e")
    assert refusal(lambda: told(world, "a", asked("a", "e"))) == ("absent", "cut_absent")
    world.use.denied.clear()
    world.use.unknown.add("use-e")  # nobody can say that it is absent
    assert refusal(lambda: told(world, "a", asked("a", "e"))) == UNKNOWN


def test_what_rests_on_it_through_a_withheld_one_is_held_too(world: LineageWorld) -> None:
    """The withheld one is not told; what it leads to is, as if it rested on the root itself."""
    world.use.denied.add("use-b")
    found = told(world, "a", asked("a", "e"))
    assert ids(found.below) == ["c", "d"]
    assert "use-b" not in repr(found) and "group-b" not in repr(found)
    # depth 1 and 2: the way through b is not counted, which would tell of it
    assert ids(told(world, "a", asked("a", "e", depth=2)).below) == ["c", "d"]


def test_a_withheld_record_changes_nothing_that_is_told() -> None:
    """The whole answer with a withheld record and without it, for every question."""

    def answers(hidden: bool) -> list[Any]:
        world = LineageWorld()
        a = world.records.accept("a")
        world.records.accept("b", a)
        if hidden:
            world.records.accept("hidden", a, scope="Z")
            world.use.denied.add("use-hidden")
        else:
            world.records.commit("group-hidden", "Z")  # the clock runs alike
        rests = [assertion("hidden")] if hidden else []
        world.records.accept("c", a, *rests)
        found = [reading(world).listing(), reading(world).about(named("c"))]
        for name in "abc":
            for direction in ("outbound", "inbound", "both"):
                question = asked(name, "c", direction=direction)
                found.append(told(world, name, question))
        for one in found[1:]:
            assert "hidden" not in repr(one)
        return found

    assert repr(answers(True)) == repr(answers(False))


def test_what_cannot_be_read_is_named_without_a_digest(world: LineageWorld) -> None:
    world.records.unreadable.add("group-c")
    found = told(world, "a", asked("a", "e"))
    assert {node[1]: digest is None for node, digest in found.below} == {
        "b": False, "c": True, "d": False,
    }  # fmt: skip


def test_the_lineage_leads_up_over_told_assertions(world: LineageWorld) -> None:
    up = asked("d", "e", direction="inbound", depth=4)
    above = ids(told(world, "d", up).above)
    assert {"a", "b", "c", "observation-d", "observation-a"} <= set(above)
    assert above.index("c") < above.index("b") < above.index("a") < above.index("observation-a")
    only = ids(told(world, "d", replace(up, roles=frozenset({"selection"}))).above)
    assert {"c", "b", "a"} <= set(only) and "observation-d" not in only
    world.use.denied.add("use-b")
    above = ids(told(world, "d", replace(up, depth=2)).above)
    assert "c" in above and not {"a", "b", "observation-b"} & set(above)


def test_a_lineage_beyond_the_stated_limits_is_refused_never_its_first_part(
    world: LineageWorld,
) -> None:
    beyond = ("invalid", "answer_exceeds_stated_limits")
    up = asked("d", "e", direction="inbound", depth=4, roles=frozenset({"selection"}))
    whole = told(world, "d", replace(up, depth=3)).above
    assert whole == told(world, "d", up).above  # a rests on nothing in this role
    for depth in (1, 2):
        less = replace(up, depth=depth)
        found = refusal(lambda less=less: told(world, "d", less))  # type: ignore[misc]
        assert found == beyond, depth
    for limit, exact in (("nodes", len(whole) + 1), ("edges", len(_pairs(world, "abcd")))):
        assert told(world, "d", replace(up, **{limit: exact})).above == whole
        assert refusal(lambda limit=limit, exact=exact: told(  # type: ignore[misc]
            world, "d", replace(up, **{limit: exact - 1}))) == beyond  # fmt: skip


def _pairs(world: LineageWorld, names: str) -> set[Any]:
    """Each told selection among these, as (child, parent)."""
    return {(name, parent) for name in names
            for one in [reading(world).about(named(name))]
            for parent in (*(p.node for p in one.parents if "selection" in p.roles),
                           *(r.node for r, p in one.beside if "selection" in p.roles))}  # fmt: skip


def test_both_directions_are_held_against_the_limits_together(world: LineageWorld) -> None:
    beyond = ("invalid", "answer_exceeds_stated_limits")
    both = asked("b", "e", direction="both")
    found = told(world, "b", both)
    counted = {assertion("b"), *(n for n, _ in found.below), *(n for n, _ in found.above)}
    assert told(world, "b", replace(both, nodes=len(counted))) == found
    assert refusal(lambda: told(world, "b", replace(both, nodes=len(counted) - 1))) == beyond


def test_an_answer_that_does_not_fit_is_refused_never_cut(world: LineageWorld) -> None:
    beyond = ("invalid", "answer_exceeds_stated_limits")
    assert ids(told(world, "a", asked("a", "e", nodes=4, edges=3)).below) == ["b", "c", "d"]
    for less in ({"nodes": 3}, {"edges": 2}, {"depth": 2}):
        assert refusal(lambda less=less: told(world, "a", asked("a", "e", **less))) == beyond  # type: ignore[misc]


def test_a_deep_fan_in_is_measured_once_a_record() -> None:
    """Forty layers of two, each resting on both of the layer before: 2**40 ways lead down."""
    world = LineageWorld()
    world.records.accept("root")
    layer = [assertion("root")]
    for number in range(40):
        pair = [f"{side}{number}" for side in "ab"]
        for name in pair:
            world.records.accept(name, *layer)
        layer = [assertion(name) for name in pair]
    question = asked("root", "b39", depth=40, edges=500)
    with time_limit(5):
        assert len(told(world, "root", question).below) == 80


def test_a_withheld_record_never_decides_whether_an_answer_fits() -> None:
    """The same limits fit or do not, with a withheld chain between and with a direct edge: a
    refusal tells no more than an answer would."""
    beyond = ("invalid", "answer_exceeds_stated_limits")

    def world(hidden: int) -> LineageWorld:
        found = LineageWorld()
        parent = found.records.accept("a")
        for n in range(3):
            if n < hidden:
                parent = found.records.accept(f"hidden-{n}", parent)
                found.use.denied.add(f"use-hidden-{n}")
            else:
                found.records.commit(f"group-hidden-{n}", "A")
        found.records.accept("b", parent)
        found.records.accept("c", assertion("b"))
        return found

    def outcome(hidden: int, **limits: int) -> Any:
        question = asked("a", "c", **limits)
        with contextlib.suppress(CommitRefusal):
            return told(world(hidden), "a", question).below
        return refusal(lambda: told(world(hidden), "a", question))

    fits: list[Any] = [{"nodes": 3}, {"edges": 2}, {"depth": 2}]
    for limits in fits:
        less = {name: value - 1 for name, value in limits.items()}
        for hidden in range(4):
            assert ids(outcome(hidden, **limits)) == ["b", "c"], (hidden, limits)
            assert outcome(hidden, **less) == beyond, (hidden, less)


def test_the_limits_are_held_against_what_is_told_at_last(world: LineageWorld) -> None:
    """Not against what the snapshot still told: a refusal would then speak of what is withheld."""
    found = reading(world).ask(named("a"), asked("a", "e", nodes=3))
    world.use.denied.add("use-c")
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert ids(answer(found, released).below) == ["b", "d"]


def test_a_withheld_record_does_not_use_up_the_bound_of_a_reading(
    world: LineageWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    question = asked("a", "e")
    world.use.denied.add("use-c")
    read = reading(world)
    cut = read._cut(question.cut)
    monkeypatch.setattr(read, "_cut", lambda receipt: cut)
    monkeypatch.setattr(reads, "READ_MAX", 2)  # b and d are told, c is not
    assert {one.row.identity.assertion_id for one in read.ask(named("a"), question).reached} == {
        "b", "d"}  # fmt: skip


def test_nothing_is_told_through_a_record_that_was_withdrawn_meanwhile(world: LineageWorld) -> None:
    """Also where the body itself names it: its name is told with the body, and no more of it."""
    found = reading(world).ask(named("d"), asked("d", "e", direction="inbound", depth=9))
    (row, parent), *_ = found.root.beside
    root = replace(found.root, parents=(*found.root.parents, parent), beside=())
    found = replace(found, root=root)

    def above(denied: frozenset[str]) -> list[str]:
        world.use.denied |= denied
        released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
        return [node[1] for node, _ in answer(found, released).above if node[0] == ASSERTION]

    name = row.identity.assertion_id
    assert above(frozenset()) == [name, "b", "a"]
    assert above(frozenset({f"use-{name}"})) == [name]


@pytest.mark.parametrize("direction", ["outbound", "inbound"])
def test_a_reading_has_a_bound_of_its_own(
    world: LineageWorld, monkeypatch: pytest.MonkeyPatch, direction: str
) -> None:
    beyond = ("invalid", "answer_exceeds_stated_limits")
    name = {"outbound": "a", "inbound": "d"}[direction]
    question = asked(name, "e", direction=direction, depth=4)
    # three assertions rest on a; d and what it rests on are four
    for most, fits in {"outbound": ((3, True), (2, False)),
                       "inbound": ((4, True), (3, False))}[direction]:  # fmt: skip
        read = reading(world)
        monkeypatch.setattr(reads, "READ_MAX", 1000)
        cut = read._cut(question.cut)
        monkeypatch.setattr(read, "_cut", lambda receipt, cut=cut: cut)
        monkeypatch.setattr(reads, "READ_MAX", most)
        if fits:
            assert read.ask(named(name), question)
        else:
            assert refusal(lambda read=read: read.ask(named(name), question)) == beyond  # type: ignore[misc]


def test_impact_and_lineage_together_show_that_something_is_between(world: LineageWorld) -> None:
    """The cost of naming what must be held (D-RES04A-4): b is the only way from c to a. The
    impact of a names c, the lineage of c does not name a, and so whoever asks both knows that a
    withheld record is there, though not which, and no answer says it."""
    world.use.denied.add("use-b")
    assert "c" in ids(told(world, "a", asked("a", "e")).below)
    up = told(world, "c", asked("c", "e", direction="inbound"))
    assert "a" not in ids(up.above) and "b" not in ids(up.above)
    world.use.denied.clear()
    assert "a" in ids(told(world, "c", asked("c", "e", direction="inbound")).above)


def test_an_impact_is_asked_of_the_artifact_and_never_narrowed(world: LineageWorld) -> None:
    other = asked("a", "e", roots=(assertion("a"), assertion("e")))
    assert refusal(lambda: told(world, "a", other)) == ("invalid", "root_not_of_the_artifact")
    assert refusal(lambda: told(world, "b", asked("a", "e"))) == (
        "invalid", "root_not_of_the_artifact")  # fmt: skip
    for direction in ("outbound", "both"):
        narrow = asked("a", "e", direction=direction, roles=frozenset({"selection"}))
        assert refusal(lambda narrow=narrow: told(world, "a", narrow)) == (  # type: ignore[misc]
            "invalid", "impact_not_narrowed")  # fmt: skip
    with_activation = asked(
        "a", "e", roots=(assertion("a"), ("ActivationBinding", "activation-1", "1"))
    )
    assert set(ids(told(world, "a", with_activation).below)) == {"b", "c", "d", "e"}
    # one that only the manifest names is named by the document too
    beside = asked("c", "e", roots=(assertion("c"), assertion("b")))
    assert ids(told(world, "c", beside).below) == ["d"]
    found = reading(world).ask(named("c"), beside)
    for uses, expected in (
        (world.use.denied, ("invalid", "root_not_of_the_artifact")),
        (world.use.unknown, UNKNOWN),
    ):
        uses.add("use-b")
        released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
        assert refusal(lambda released=released: answer(found, released)) == expected  # type: ignore[misc]
        uses.clear()
    without = replace(with_activation, roots=with_activation.roots[1:])
    assert refusal(lambda: told(world, "a", without)) == ("invalid", "root_not_of_the_artifact")


# --- the second judgement -----------------------------------------------------------------------
def test_everything_is_judged_again_before_it_is_told(world: LineageWorld) -> None:
    found = reading(world).ask(named("a"), asked("a", "e"))
    world.use.denied.add("use-c")
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert ids(answer(found, released).below) == ["b", "d"]
    one = reading(world).about(named("b"))
    world.use.denied.add("use-a")
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert one.beside and released.told(one).beside == ()
    up = reading(world).ask(named("d"), asked("d", "e", direction="inbound"))
    assert ids(answer(up, reading(world).verdicts).above).count("b") == 0  # c is withheld by now
    world.use.denied.clear()
    up = reading(world).ask(named("d"), asked("d", "e", direction="inbound"))
    world.use.denied.add("use-b")
    above = ids(answer(up, reading(world).verdicts).above)
    assert "c" in above and not {"a", "b", "observation-b"} & set(above)
    assert refusal(lambda: answer(found, released)) == ABSENT


def test_the_last_judgement_has_the_current_witness_and_not_only_the_stored_rows(
    world: LineageWorld,
) -> None:
    """The snapshot is judged by its rows. What is released needs somebody who says now that the
    scope's control stands, each scope once and in one order."""
    witnessed: list[str] = []

    def witness(conn: Any, scope_id: str) -> Any:
        witnessed.append(scope_id)
        return None if scope_id == "B" else available_witness(conn, scope_id)

    world.witness = witness
    found = reading(world).ask(named("a"), asked("a", "e"))
    assert "c" in {row.identity.assertion_id for row in found.rows} and not witnessed
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert witnessed == ["A", "B"]
    assert ids(answer(found, released).below) == ["b", "d"]  # c is in B
    world.witness = lambda conn, scope_id: None
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert refusal(lambda: answer(found, released)) == UNKNOWN


def test_a_use_that_cannot_be_judged_is_not_told_and_the_root_is_unknown(
    world: LineageWorld,
) -> None:
    found = reading(world).ask(named("a"), asked("a", "e"))
    world.use.raising["use-b"] = RuntimeError("synthetic")
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert ids(answer(found, released).below) == ["c", "d"]
    world.use.unknown.add("use-a")
    released = world.reader().released(world.conn, TENANT, found.rows, lambda conn: AT)
    assert refusal(lambda: answer(found, released)) == UNKNOWN


def test_a_reader_without_a_use_gate_tells_nothing(world: LineageWorld) -> None:
    reader = replace(world.reader(), use=None)
    found = reader.reading(world.conn, TENANT, AT)
    assert found.listing() == ((), True)
    assert refusal(lambda: found.about(named("a"))) == UNKNOWN


def test_a_pass_that_was_ended_still_names_what_it_came_to(world: LineageWorld) -> None:
    world.options["limits"] = Limits(groups=2)
    found = told(world, "a", asked("a", "e"))
    assert set(ids(found.below)) <= {"b", "c", "d"}  # the route says that it may lack others


def test_the_records_are_not_changed_by_reading(world: LineageWorld) -> None:
    before = copy.deepcopy([(h.row, h.body, h.stated) for h in world.records.held])
    told(world, "a", asked("a", "e", direction="both"))
    assert [(h.row, h.body, h.stated) for h in world.records.held] == before
