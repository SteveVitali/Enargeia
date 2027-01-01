"""One change is told whole or not at all, by whoever asks for any part of it (ADR-308 §1)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.content_inspection import ABSENT, UNKNOWN, Change, Partly, Reading, Under
from tests.support.content_inspection import ContentWorld, content, effect, pinning, support
from tests.support.normalization import AT
from tests.support.release_holds import FixtureHolds
from tests.support.semantic_eligibility import TENANT

MANIFEST, PART = ("ContentManifest", "m", "1"), ("PartitionContent", "p-1", "1")
LATER = ("SupportAttachment", "later", "1")
ASKS: dict[str, Callable[[Reading], Any]] = {
    "commit": lambda r: r.commit("g"),
    "partition": lambda r: r.partition(PART),
    "manifest bytes": lambda r: r.artifact(MANIFEST),
    "partition bytes": lambda r: r.artifact(PART),
    "attachment bytes": lambda r: r.artifact(LATER),
}


@pytest.fixture
def world() -> ContentWorld:
    """Two partitions of one change: two assertions, and support of a third that it did not
    accept."""
    world = ContentWorld()
    parts = [
        content("PartitionContent", "p-0", [effect("a")], partition_id="0"),
        content("PartitionContent", "p-1", [effect("b")], [support("later", "c")],
                partition_id="1"),
    ]  # fmt: skip
    world.records.accept("g", pinning("m", parts), *parts)
    return world


def reading(world: ContentWorld, tenant: str = TENANT) -> Reading:
    return world.reader().reading(world.conn, tenant, AT)


def refusals(world: ContentWorld, tenant: str = TENANT) -> set[tuple[str, str]]:
    """The one refusal of each way to ask, or ``told``."""
    said = set()
    for ask in ASKS.values():
        try:
            ask(reading(world, tenant))
            said.add(("told", ""))
        except CommitRefusal as refusal:
            said.add((refusal.disposition, refusal.code))
    return said


def released(world: ContentWorld) -> str:
    change: Change = world.records.changes[TENANT, "g"]
    try:
        world.reader().released(world.conn, TENANT, change, lambda conn: AT)
    except CommitRefusal as refusal:
        return refusal.disposition
    return "told"


def test_what_may_be_told_is_told_by_every_way_to_ask(world: ContentWorld) -> None:
    assert refusals(world) == {("told", "")}
    assert released(world) == "told"


@pytest.mark.parametrize("ended", ["use-a", "use-b", "use-c", "change-g"])
def test_one_record_that_may_not_be_told_leaves_nothing_to_tell(
    world: ContentWorld, ended: str
) -> None:
    """Also of the partition that does not hold it, whose siblings its manifest counts."""
    never = ContentWorld()
    world.use.denied.add(ended)
    assert refusals(world) == refusals(never) == {("absent", ABSENT)}
    assert released(world) == "absent"


@pytest.mark.parametrize("node", ["assertion-a", "assertion-b", "later", "c"])
def test_an_open_repair_that_holds_one_record_holds_all(world: ContentWorld, node: str) -> None:
    world.holds = FixtureHolds(lambda asked: asked[1] == node)
    assert refusals(world) == {("absent", ABSENT)}
    assert released(world) == "absent"


@pytest.mark.parametrize("unknown", ["use-a", "use-c", "change-g"])
def test_where_nobody_can_say_it_is_unavailable(world: ContentWorld, unknown: str) -> None:
    world.use.unknown.add(unknown)
    assert refusals(world) == {("unavailable", UNKNOWN)}
    assert released(world) == "unavailable"


@pytest.mark.parametrize("holds", [None, FixtureHolds(lambda node: "no")])
def test_without_an_answer_about_open_repairs_nothing_is_told(
    world: ContentWorld, holds: Any
) -> None:
    world.holds = holds
    assert refusals(world) == {("unavailable", UNKNOWN)}


def test_what_may_not_be_told_wins_over_what_nobody_can_say(world: ContentWorld) -> None:
    world.use.unknown.add("use-a")
    world.use.denied.add("use-b")
    assert refusals(world) == {("absent", ABSENT)}


def test_a_scope_whose_change_states_no_use_is_unavailable(world: ContentWorld) -> None:
    under = world.records.changes[TENANT, "g"].under
    world.records.alter("g", under=(Under("A", None, under[0].nodes), *under[1:]))
    assert refusals(world) == {("unavailable", UNKNOWN)}


def test_of_a_change_without_any_use_nothing_is_told(world: ContentWorld) -> None:
    world.records.alter("g", under=())
    assert refusals(world) == {("unavailable", UNKNOWN)}


def test_the_last_judgement_has_the_current_witness_and_not_only_the_stored_rows(
    world: ContentWorld,
) -> None:
    world.witness = lambda conn, scope_id: None
    assert refusals(world) == {("told", "")}
    assert released(world) == "unavailable"


def test_another_tenants_content_and_what_was_never_accepted_are_one_answer(
    world: ContentWorld,
) -> None:
    assert refusals(world, "t2") == {("absent", ABSENT)}
    world.records.groups.clear()  # the bodies are stored, as staged ones are
    world.records.changes.clear()
    assert refusals(world) == {("absent", ABSENT)}


@pytest.mark.parametrize("asked", ["change", "accepting", "artifact", "inspected"])
@pytest.mark.parametrize("wrong", [RuntimeError, "a word", 0])
def test_a_store_that_raises_or_answers_another_type_said_nothing(
    world: ContentWorld, asked: str, wrong: Any
) -> None:
    if wrong is RuntimeError:
        world.records.fails.add(asked)
    else:
        world.records.answers[asked] = wrong
    if asked == "accepting" and wrong == "a word":
        return  # a group of that name does not exist
    ways = refusals(world) - {("told", "")}
    assert ways == {("unavailable", UNKNOWN)}


def test_rows_that_do_not_say_who_may_be_told_are_no_refusal_of_their_own(
    world: ContentWorld,
) -> None:
    """The refusal of such rows would say that there is a change, and how large."""
    world.records.before = lambda name: (_ for _ in ()).throw(
        CommitRefusal("content_exceeds_read_bound", "unavailable")
    ) if name == "change" else None  # fmt: skip
    assert refusals(world) == {("unavailable", UNKNOWN)}


def test_a_use_is_judged_once_for_all_its_records(world: ContentWorld) -> None:
    records, same = ContentWorld(), effect("x")["current_policy_binding"]
    effects = [effect(f"e-{n}", current_policy_binding=copy.deepcopy(same)) for n in range(3)]
    records.records.accept("g", content("ContentManifest", "m", effects))
    under = records.records.changes[TENANT, "g"].under
    nodes = tuple(n for u in under[1:] for n in u.nodes)
    records.records.alter("g", under=(under[0], Under("A", same, nodes)))
    held = list[Any]()
    records.holds = FixtureHolds(lambda node: held.append(node) or False)
    reading(records).commit("g")
    assert [one for one, _ in records.use.judged].count("use-x") == 1
    assert set(nodes) <= set(held)


@pytest.mark.parametrize(
    "named", [MANIFEST, PART, ("PartitionContent", "p-0", "1"), ("CommitGroupReceipt",
                                                                  "receipt:g", "1")],
)  # fmt: skip
def test_an_open_repair_that_names_the_content_itself_holds_all_of_it(
    world: ContentWorld, named: Any
) -> None:
    """By whichever way it is asked for, and in the last judgement too."""
    world.holds = FixtureHolds(lambda node: False, lambda node, _: node == named)
    assert refusals(world) == {("absent", ABSENT)}
    assert released(world) == "absent"


def test_an_open_repair_that_only_never_heard_of_the_content_hides_nothing(
    world: ContentWorld,
) -> None:
    """``blocks`` holds whatever the graph never read, and it reads no manifest and no receipt."""
    unread = {"ContentManifest", "PartitionContent", "CommitGroupReceipt"}
    world.holds = FixtureHolds(lambda node: node[0] in unread)
    assert refusals(world) == {("told", "")}
    assert released(world) == "told"


def test_a_change_without_records_is_told_and_held_by_name_alone() -> None:
    empty = ContentWorld()
    empty.records.accept("g", content("ContentManifest", "m"))
    for holds, said in (
        (FixtureHolds(lambda node: True), "told"),  # nothing in it is a record to ask about
        (FixtureHolds(lambda node: True, lambda node, _: node == MANIFEST), "absent"),
        (FixtureHolds(lambda node: False, lambda node, _: None), "unavailable"),
    ):
        empty.holds = holds
        try:
            reading(empty).commit("g")
            found = "told"
        except CommitRefusal as refusal:
            found = refusal.disposition
        assert (found, released(empty)) == (said, said)
    empty.holds = FixtureHolds(lambda node: False)
    empty.use.denied.add("change-g")
    with pytest.raises(CommitRefusal, match="absent"):
        reading(empty).commit("g")


@pytest.mark.parametrize(("scope", "said"), [("A", "absent"), ("B", "absent"), ("C", "told")])
def test_a_repair_that_holds_a_whole_scope_holds_what_the_change_has_there(
    scope: str, said: str
) -> None:
    """Of a change of A and B without records: in A its manifest and its receipt, in B only the
    receipt, which is every member's."""
    world = ContentWorld()
    world.records.accept("g", content("ContentManifest", "m"))
    world.records.alter("g", members={"A": 1, "B": 7})
    world.holds = FixtureHolds(lambda node: False, lambda node, scope_id: scope_id == scope)
    try:
        reading(world).commit("g")
        found = "told"
    except CommitRefusal as refusal:
        found = refusal.disposition
    assert (found, released(world)) == (said, said)


def test_a_record_is_asked_about_once_in_a_pass_however_many_uses_let_it_out(
    world: ContentWorld,
) -> None:
    """Every use is still judged, and the one answer about a record counts for the whole."""
    under = world.records.changes[TENANT, "g"].under
    nodes = under[0].nodes
    more = [effect(f"more-{n}")["current_policy_binding"] for n in range(5)]
    world.records.alter("g", under=(*under, *(Under("A", use, nodes) for use in more)))
    asked = list[Any]()
    world.holds = FixtureHolds(lambda node: asked.append(node) or False)
    reading(world).commit("g")
    assert nodes == (LATER,) and len(asked) == len(set(asked)) == 4
    judged = [one for one, _ in world.use.judged]
    assert {f"use-more-{n}" for n in range(5)} <= set(judged) and len(judged) == len(set(judged))
    asked.clear()
    assert released(world) == "told" and len(asked) == 4
    world.holds = FixtureHolds(lambda node: node == LATER)
    assert refusals(world) == {("absent", ABSENT)} and released(world) == "absent"
    world.holds = FixtureHolds(lambda node: False)
    world.use.denied.add("use-more-4")
    assert refusals(world) == {("absent", ABSENT)}


def test_without_an_owner_of_repairs_nobody_knows_whether_one_names_it() -> None:
    """A change without records is asked nothing else about repairs."""
    world = ContentWorld()
    world.records.accept("g", content("ContentManifest", "m"))
    for holds in (None, SimpleNamespace(held=lambda *_: None)):
        world.holds = holds
        with pytest.raises(CommitRefusal) as refused:
            reading(world).commit("g")
        assert (refused.value.disposition, refused.value.code) == ("unavailable", UNKNOWN)


def test_an_owner_that_does_not_say_whether_it_names_it_said_nothing(world: ContentWorld) -> None:
    class Blocks:
        """One that answers the older question alone."""

        def held(self, conn: Any, tenant: str) -> Blocks:
            return self

        def blocks(self, node: Any, domain: str | None = None) -> bool:
            return False

    for holds in (Blocks(), FixtureHolds(lambda node: False, lambda node, _: 0)):
        world.holds = holds
        assert refusals(world) == {("unavailable", UNKNOWN)}
        assert released(world) == "unavailable"


def test_an_ended_use_wins_over_what_could_not_be_read(world: ContentWorld) -> None:
    """Beyond a bound, or where rows disagree: as far as the uses were read."""
    change = world.records.changes[TENANT, "g"]
    partly: Any = Partly(change.under, change.content)
    world.records.changes[TENANT, "g"] = partly
    assert refusals(world) == {("unavailable", UNKNOWN)}
    world.holds = FixtureHolds(lambda node: False, lambda node, _: node == MANIFEST)
    assert refusals(world) == {("absent", ABSENT)}
    world.holds = FixtureHolds(lambda node: node == LATER)
    assert refusals(world) == {("absent", ABSENT)}
    world.holds = None  # and over repairs that nobody can name
    world.use.denied.add("use-b")
    assert refusals(world) == {("absent", ABSENT)}


def test_every_scope_is_observed_first_in_ascending_order(world: ContentWorld) -> None:
    """In which all owners take the scopes' rows: the last judgement waits for no one in a ring."""
    under = world.records.changes[TENANT, "g"].under
    moved = (Under("C", under[0].use, under[0].nodes), Under("B", *_rest(under[1])), *under[2:])
    world.records.alter("g", under=moved, members={"A": 1, "B": 1, "C": 1})
    seen = list[str]()
    witness = world.witness
    world.witness = lambda conn, scope_id: (seen.append(scope_id), witness(conn, scope_id))[1]
    assert released(world) in ("told", "unavailable")
    assert seen == ["A", "B", "C"]


def _rest(under: Under) -> tuple[Any, Any]:
    return under.use, under.nodes
