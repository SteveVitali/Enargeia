"""What a reader may be told of a lineage and of an impact: a withheld record is held for, and
never told of (ADR-296)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import Answer, Limits, Question, answer
from engine.codec import VersionRef
from engine.semantic_acceptance import AssertionIdentity
from tests.support.causal_lineage import LineageWorld, assertion, manifest_edge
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
    cut = VersionRef("CommitGroupReceipt", f"group-{last}", "1", "c" * 64)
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
    other = VersionRef("CommitGroupReceipt", "group-e", "1", "d" * 64)
    assert refusal(lambda: told(world, "a", asked("a", "e", cut=other))) == ("absent", "cut_absent")
    world.use.denied.add("use-e")
    assert refusal(lambda: told(world, "a", asked("a", "e"))) == ("absent", "cut_absent")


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
    up = asked("d", "e", direction="inbound")
    above = ids(told(world, "d", up).above)
    assert {"a", "b", "c", "observation-d", "observation-b"} <= set(above)
    assert "observation-a" not in above  # four steps up
    assert above.index("c") < above.index("b") < above.index("a")
    shallow = ids(told(world, "d", replace(up, depth=1)).above)
    assert "c" in shallow and "b" not in shallow and "observation-c" not in shallow
    only = ids(told(world, "d", replace(up, roles=frozenset({"selection"}))).above)
    assert {"c", "b", "a"} <= set(only) and "observation-d" not in only
    world.use.denied.add("use-b")
    above = ids(told(world, "d", up).above)
    assert "c" in above and not {"a", "b", "observation-b"} & set(above)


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


def test_what_is_beyond_the_stated_nodes_is_not_even_read(world: LineageWorld) -> None:
    beyond = ("invalid", "answer_exceeds_stated_limits")
    down = reading(world)
    world.records.asked.clear()
    assert refusal(lambda: down.ask(named("a"), asked("a", "e", nodes=2))) == beyond
    read = [one for one in world.records.asked if one == "group group-d"]
    assert len(read) == 1  # by the graph alone
    up = asked("d", "e", direction="inbound", nodes=3, roles=frozenset({"model"}))
    assert told(world, "d", up).above == ()  # nothing in this role, so nothing is left out
    up = replace(up, roles=frozenset({"selection"}))
    assert refusal(lambda: reading(world).ask(named("d"), up)) == beyond


def test_withheld_ones_do_not_use_up_the_stated_nodes(world: LineageWorld) -> None:
    world.use.denied |= {"use-b", "use-c"}
    down = reading(world)
    world.records.asked.clear()
    found = down.ask(named("a"), asked("a", "e", nodes=2))
    assert ids(answer(found, down.verdicts).below) == ["d"]
    read = [one for one in world.records.asked if one == "group group-b"]
    assert len(read) == 1  # by the graph alone: what is withheld is not read to be told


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
