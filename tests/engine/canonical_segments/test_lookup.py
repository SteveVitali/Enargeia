"""Exact reading through the indexes: what is there, what is not, and what nobody can say. The sets
are in memory and recorded by nobody; the database tests read sealed ones."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import (
    KINDS,
    LAYOUTS,
    ROWS,
    Bounds,
    Range,
    SegmentReader,
    SegmentSet,
    Traffic,
    lookup,
    stores,
)
from engine.canonical_segments.accepted import Content
from engine.canonical_segments.content import ordered, semantic_digest
from engine.canonical_segments.files import write_file
from engine.canonical_segments.sealing import sha256_of
from engine.canonical_segments.sets import Segment
from engine.canonical_segments.staging import planned_files
from engine.canonical_segments.stores import StoreCalls
from engine.causal_lineage import Edge, checksum_problem, proof_problems
from engine.codec import VersionRef, parse
from engine.schemas import json_instance
from engine.semantic_acceptance import AssertionIdentity
from tests.support.canonical_commits import gates
from tests.support.canonical_segments import (
    PARENT,
    STORE,
    FixtureStore,
    closure_row,
    content_of,
    edge_row,
    entity_row,
    file_names,
    on_assertion,
)

CONN: Any = object()
ONE, TWO, LATER, NOBODY = (AssertionIdentity(n, "1") for n in ("one", "two", "later", "nobody"))


def memory_set(name: str, asked: Range, content: Content, store: FixtureStore) -> SegmentSet:
    """A set as ``read_sets`` gives it, its files in the store."""
    planned, segments = file_names(name), {}
    for file in planned_files(content, planned, Bounds()):
        p = planned[file.kind]
        store.put(p["location"], file.data, 1.0)
        segments[file.kind] = Segment(
            file.kind, p["segment_id"], p["object_id"], p["location"], None, sha256_of(file.data),
            len(file.data), len(file.rows), file.semantic_digest, STORE, True,
        )  # fmt: skip
    ref = VersionRef("SegmentManifest", name, "1", "1" * 64)
    return SegmentSet(name, asked, ref, ref, segments, {})


class Scope:
    """Scope A with two sets: three assertions and an entity at A:1, and one more at A:3 that rests
    on ``one`` and closes ``two``."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.store = FixtureStore()
        first = content_of(entities=[entity_row("place")])
        second = content_of(
            ["later"], known_from=3, closures=[closure_row("two", 1, 3)],
            edges=[edge_row("later", on_assertion("one"), 3, role="inference")],
        )  # fmt: skip
        self.sets = (
            memory_set("first", Range("A", 0, 2), first, self.store),
            memory_set("second", Range("A", 2, 4), second, self.store),
        )
        self.epochs = [3]  # what control says, the last one from then on
        self.reader = SegmentReader(self.store, gates())
        self.traffic = Traffic()
        monkeypatch.setattr(lookup, "read_sets", lambda *_: self.sets)
        monkeypatch.setattr(lookup, "require_open", self.open)

    def open(self, conn: Any, given: Any, tenant_id: str, scope_id: str) -> Any:
        return (self.epochs.pop(0) if len(self.epochs) > 1 else self.epochs[0]), None

    def read(self, cut: int, *names: AssertionIdentity) -> Any:
        return self.reader.assertions(CONN, "t1", "A", cut, names, self.traffic)

    def location(self, at: int, kind: str) -> str:
        return self.sets[at].segments[kind].location


@pytest.fixture
def scope(monkeypatch: pytest.MonkeyPatch) -> Scope:
    return Scope(monkeypatch)


def refusal(act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.disposition


def test_an_assertion_is_found_by_its_exact_key_with_its_exact_body(scope: Scope) -> None:
    found = scope.read(4, ONE, LATER)
    for name, known in ((ONE, 1), (LATER, 3)):
        row = next(r for r in content_of([name.assertion_id], known_from=known).rows["assertions"])
        held = found[name]
        assert (held.identity, held.scope_id, held.known_from) == (name, "A", known)
        assert held.envelope() == json_instance(parse(row[-1]))
        assert held.envelope()["semantic_digest"] == row[-3]
        assert held.authority == ROWS  # the rows count, and this is a copy of them


def test_what_has_no_entry_is_not_there_and_nothing_like_it_is_told(scope: Scope) -> None:
    near = (NOBODY, AssertionIdentity("on", "1"), AssertionIdentity("one", "2"),
            AssertionIdentity("one ", "1"), AssertionIdentity("two", ""))  # fmt: skip
    assert set(scope.read(4, *near).values()) == {None}


def test_at_an_earlier_cut_nothing_later_is_known(scope: Scope) -> None:
    assert scope.read(2, LATER)[LATER] is None
    assert scope.read(2, TWO)[TWO].closure is None
    assert scope.read(3, TWO)[TWO].closure.known_to == 3
    assert scope.reader.resting_on(CONN, "t1", "A", 2, [on_assertion("one")]) == {
        on_assertion("one"): ()
    }


def test_an_entity_is_found_by_its_id(scope: Scope) -> None:
    found = scope.reader.entities(CONN, "t1", "A", 4, ["place", "elsewhere"])
    assert found["elsewhere"] is None
    assert found["place"] is not None and found["place"].type_id == "Permit"


def test_what_rests_on_a_parent_is_found_in_every_set(scope: Scope) -> None:
    asked = [PARENT, on_assertion("one"), ("C201.NativeObservationV2", "native-v2", "")]
    found = scope.reader.resting_on(CONN, "t1", "A", 4, asked)
    expected = [Edge(on_assertion(n), PARENT, "value", "evidence", "/support/0")
                for n in ("later", "one", "three", "two")]  # fmt: skip
    assert found[PARENT] == tuple(expected)
    assert [(e.child[1], e.role) for e in found[asked[1]]] == [("later", "inference")]
    assert found[asked[2]] == ()


def test_a_source_record_is_found_under_both_of_its_kinds(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    new, old = (f"{kind}.SourceRecordHandle" for kind in ("D201", "F3"))
    new += "V2"
    edges = [edge_row("one", (new, "record", ""), selector="/a"),
             edge_row("two", (old, "record", ""), selector="/b")]  # fmt: skip
    one = memory_set("both", Range("A", 0, 1), content_of(edges=edges), scope.store)
    monkeypatch.setattr(lookup, "read_sets", lambda *_: (one,))
    found = scope.reader.resting_on(
        CONN, "t1", "A", 1, [(new, "record", ""), (old, "record", "")]
    )  # fmt: skip
    for edges_found in found.values():
        assert [e.child[1] for e in edges_found] == ["one", "two"]


def test_the_coverage_is_believed_by_the_rule_of_the_lineage_owner(scope: Scope) -> None:
    coverage = scope.reader.index_coverage(CONN, "t1", "A", 2)
    edges = [e for r in ("one", "three", "two") for e in scope.reader.resting_on(
        CONN, "t1", "A", 2, [PARENT])[PARENT] if e.child[1] == r]  # fmt: skip
    assert proof_problems(coverage, ["A"], {"A": 2}) == ()
    assert checksum_problem(coverage, edges) == ()
    assert checksum_problem(coverage, edges[1:]) != ()
    assert proof_problems(coverage, ["A", "B"], {"A": 2, "B": 1}) != ()
    assert proof_problems(coverage, ["A"], {"A": 3}) != ()


# --- unknown is never none --------------------------------------------------------------------


@pytest.mark.parametrize("cut", [5, 400])
def test_a_cut_that_no_set_covers_is_unavailable(scope: Scope, cut: int) -> None:
    expected = ("segment_coverage_incomplete", "unavailable")
    assert refusal(lambda: scope.read(cut, NOBODY)) == expected


def test_a_scope_without_sets_is_unavailable_and_not_empty(scope: Scope) -> None:
    scope.sets = ()
    assert refusal(lambda: scope.read(1, ONE))[0] == "segment_coverage_incomplete"


@pytest.mark.parametrize("cut", [0, -1, True, "1", 1.0])
def test_a_cut_is_a_commit(scope: Scope, cut: Any) -> None:
    assert refusal(lambda: scope.read(cut, ONE)) == ("segment_range_invalid", "invalid")


@pytest.mark.parametrize("fault", ["damage", "truncate", "lose"])
@pytest.mark.parametrize(("at", "kind"), [(0, "key_index"), (1, "key_index"), (0, "assertions")])
def test_a_file_that_is_not_what_was_sealed_answers_nothing(
    scope: Scope, fault: str, at: int, kind: str
) -> None:
    """D201-V15: also when the other set, the other files and the rows are there."""
    getattr(scope.store, fault)(scope.location(at, kind))
    code = "segment_bytes_missing" if fault == "lose" else "segment_bytes_differ"
    assert refusal(lambda: scope.read(4, ONE)) == (code, "unavailable")


def test_a_valid_file_of_another_set_is_no_substitute(scope: Scope) -> None:
    for kind in KINDS:
        scope.store.replace(scope.location(1, kind), scope.store.now(scope.location(0, kind)))
    assert refusal(lambda: scope.read(4, LATER))[0] == "segment_bytes_differ"


@pytest.mark.parametrize(
    "answer", [TimeoutError(), b"octets", False], ids=["raises", "bare octets", "false"]
)
def test_a_store_that_says_nothing_makes_everything_unavailable(scope: Scope, answer: Any) -> None:
    scope.store.answers = answer
    assert refusal(lambda: scope.read(4, NOBODY))[0] == "segment_store_unavailable"


def _with(scope: Scope, at: int, kind: str, **changes: Any) -> None:
    sets = [*scope.sets]
    changed = replace(sets[at].segments[kind], **changes)
    sets[at] = replace(sets[at], segments={**sets[at].segments, kind: changed})
    scope.sets = tuple(sets)


@pytest.mark.parametrize("changes", [{"available": False}, {"store_id": "another-store"}])
@pytest.mark.parametrize("kind", KINDS)
def test_one_object_that_may_not_be_read_closes_its_whole_set(
    scope: Scope, kind: str, changes: Any
) -> None:
    """Whatever the question needs: a key that is there and one that is not are answered alike."""
    _with(scope, 1, kind, **changes)
    assert scope.read(2, ONE)[ONE] is not None  # the set before is no part of that
    scope.store.answers = AssertionError("the store was asked")
    expected = ("segment_object_unavailable", "unavailable")
    for name in (ONE, LATER, NOBODY):
        assert refusal(lambda name=name: scope.read(4, name)) == expected


def test_a_file_that_is_larger_than_the_bound_is_not_fetched(scope: Scope) -> None:
    scope.reader = replace(scope.reader, bounds=Bounds(file_octets=100))
    assert refusal(lambda: scope.read(4, ONE))[0] == "segment_exceeds_bound"
    assert scope.traffic.gets == 0


def test_a_file_that_is_too_large_once_it_is_decoded_is_not_called_damaged(scope: Scope) -> None:
    scope.reader = replace(scope.reader, bounds=Bounds(decoded_octets=100))
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_exceeds_bound", "unavailable")


def test_what_was_asked_of_the_store_is_counted_also_if_nothing_is_told(scope: Scope) -> None:
    scope.read(2, NOBODY)
    index = scope.sets[0].segments["key_index"]
    assert (scope.traffic.gets, scope.traffic.octets_received) == (1, index.byte_length)
    scope.store.truncate(index.location)
    refusal(lambda: scope.read(2, NOBODY))
    assert (scope.traffic.gets, scope.traffic.octets_received) == (2, 2 * index.byte_length - 1)
    assert scope.store.seconds and max(scope.store.seconds[-2:]) <= scope.reader.seconds


def test_a_question_waits_only_so_long_for_the_store(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = iter(range(0, 1_000, 20))
    monkeypatch.setattr(stores, "_clock", lambda: float(next(now)))
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_store_unavailable", "unavailable")


def _rewritten(scope: Scope, at: int, kind: str, change: Callable[[Any], Any]) -> None:
    """Put other rows in a file, and let the set name that file: a set that was sealed wrongly."""
    location = scope.location(at, kind)
    layout, segment = LAYOUTS[kind], scope.sets[at].segments[kind]
    calls = StoreCalls(scope.store, 1.0)
    rows = lookup.open_segment(calls, scope.sets[at], kind, Bounds()).rows()
    data = write_file(layout, changed := tuple(change(rows)))
    scope.store.replace(location, data)
    _with(scope, at, kind, sha256=sha256_of(data), byte_length=len(data), records=len(changed),
          semantic_digest=semantic_digest(layout, changed))  # fmt: skip
    assert segment.sha256 != sha256_of(data)


def _with_value(at: int, place: int, value: Any) -> Callable[[Any], Any]:
    def change(rows: Any) -> Any:
        row = [*rows[at]]
        assert row[place] != value
        row[place] = value
        return [*rows[:at], tuple(row), *rows[at + 1 :]]

    return change


@pytest.mark.parametrize(
    ("kind", "change"),
    [
        ("key_index", lambda rows: rows[::-1]),
        ("key_index", lambda rows: [rows[0], *rows]),
        ("key_index", _with_value(0, 4, "0" * 64)),  # the hash
        ("key_index", _with_value(0, 7, 1)),  # the row
        ("key_index", _with_value(0, 5, "segment-of-nobody")),
        ("assertions", _with_value(0, 10, b"{}")),
        ("assertions", _with_value(0, 9, "0" * 64)),
        ("assertions", _with_value(0, 2, 2)),
    ],
    ids=["another order", "an entry twice", "another hash", "another row", "another file",
         "no envelope", "another record digest", "another commit"],
)  # fmt: skip
def test_a_sealed_file_is_judged_again_by_whoever_reads_it(
    scope: Scope, kind: str, change: Callable[[Any], Any]
) -> None:
    _rewritten(scope, 0, kind, change)
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_bytes_differ", "unavailable")


def test_one_key_in_two_sets_is_no_answer(scope: Scope) -> None:
    again = memory_set("again", Range("A", 4, 5), content_of(["one"], known_from=5), scope.store)
    scope.sets = (*scope.sets, again)
    assert scope.read(4, ONE)[ONE] is not None
    assert refusal(lambda: scope.read(5, ONE))[0] == "segment_records_differ"


def test_what_changed_while_the_store_was_read_is_not_told(scope: Scope) -> None:
    scope.epochs = [3, 4]
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_view_moved", "stale")
    scope.epochs = [4]
    assert scope.read(4, ONE)[ONE] is not None


def test_an_object_that_was_restricted_while_it_was_read_is_not_told(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = scope.sets
    _with(scope, 0, "assertions", available=False)
    answers = iter((before, scope.sets))
    monkeypatch.setattr(lookup, "read_sets", lambda *_: next(answers))
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_object_unavailable", "unavailable")


def test_a_set_that_came_while_the_store_was_read_is_noticed(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = replace(scope.sets[1], manifest=replace(scope.sets[1].manifest, digest="2" * 64))
    answers = iter((scope.sets, (scope.sets[0], other)))
    monkeypatch.setattr(lookup, "read_sets", lambda *_: next(answers))
    assert refusal(lambda: scope.read(4, ONE)) == ("segment_view_moved", "stale")


def test_a_closure_of_another_beginning_is_damage(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = content_of(["one", "two"], closures=[closure_row("two", 2, 3)])
    one = memory_set("closed", Range("A", 0, 3), content, scope.store)
    monkeypatch.setattr(lookup, "read_sets", lambda *_: (one,))
    assert scope.read(2, TWO)[TWO].closure is None
    assert refusal(lambda: scope.read(3, TWO)) == ("segment_bytes_differ", "unavailable")


def test_inside_one_set_nothing_is_known_before_its_commit(
    scope: Scope, monkeypatch: pytest.MonkeyPatch
) -> None:
    early, late = content_of(["one"]), content_of(["later"], known_from=3)
    rows = {kind: ordered(LAYOUTS[kind], [*early.rows[kind], *late.rows[kind]])
            for kind in early.rows}  # fmt: skip
    rows["closures"] = (closure_row("one", 1, 3),)
    one = memory_set("both", Range("A", 0, 3), replace(early, rows=rows), scope.store)
    monkeypatch.setattr(lookup, "read_sets", lambda *_: (one,))
    at = {cut: scope.read(cut, ONE, LATER) for cut in (1, 2, 3)}
    assert at[1] == at[2] and at[2][LATER] is None and at[2][ONE].closure is None
    assert at[3][LATER] is not None and at[3][ONE].closure.known_to == 3
    edges = {cut: scope.reader.resting_on(CONN, "t1", "A", cut, [PARENT])[PARENT] for cut in (2, 3)}
    assert [e.child[1] for e in edges[2]] == ["one"]
    assert [e.child[1] for e in edges[3]] == ["later", "one"]
