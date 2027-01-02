"""What is proved of a whole set before it is sealed: unique keys, references, closures, lineage
and both indexes, over what the scope has already and what is staged. The records are in memory; the
database tests show the same over accepted rows."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import KINDS, LAYOUTS, Range
from engine.canonical_segments import validation as rules
from engine.canonical_segments.content import index_rows, ordered, semantic_digest
from engine.canonical_segments.files import open_file, write_file
from engine.semantic_acceptance import ASSERTION
from tests.support.canonical_segments import (
    answering,
    closure_row,
    content_of,
    edge_row,
    entity_row,
    on_assertion,
)

ASKED = Range("A", 1, 2)
NAMES = {kind: f"segment-{kind}" for kind in KINDS}
BASE = {(ASSERTION, "old", "1"): 1, ("entity_anchor", "place", ""): 1}
ON_PLACE = ("entity_anchor", "place", "")


def rows_of(**parts: Any) -> dict[str, Any]:
    content = content_of(known_from=2, **parts).rows
    return {**content, **index_rows(content, NAMES, 2)}


def check(rows: Mapping[str, Any], base: Any = None, conn: Any = None) -> Any:
    return rules.require_union(conn or answering([]), ASKED, rows, BASE if base is None else base)


def refusal(act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.detail


def test_a_set_that_stands_with_the_ones_before_it() -> None:
    counted = check(rows_of(
        edges=[edge_row("one", on_assertion("old"), 2), edge_row("one", on_assertion("two"), 2),
               edge_row("two", ON_PLACE, 2)],
        closures=[closure_row("old", 1, 2)], entities=[entity_row("new", 2)],
    ))  # fmt: skip
    assert counted == {
        "keys_unique_in_scope": 7,  # three assertions, a closure, an entity and the two before
        "one_open_version": 4, "references_resolved": 3, "closures_resolved": 1,
        "lineage_acyclic": 3,
    }  # fmt: skip


def test_two_versions_of_one_assertion_are_not_open_at_once() -> None:
    """08 §4: duplicate incompatible heads, by whatever set the other one is in."""
    again = {**BASE, (ASSERTION, "one", "0"): 1}
    assert refusal(lambda: check(rows_of(), again)) == ("segment_heads_duplicate", "one")
    closed = {**again, ("assertion_closure", "one", "0"): 2}
    assert check(rows_of(), closed)["one_open_version"] == 4
    both = {**BASE, (ASSERTION, "old", "2"): 1}
    assert refusal(lambda: check(rows_of(), both)) == ("segment_heads_duplicate", "old")
    assert check(rows_of(closures=[closure_row("old", 1, 2)]), both)["one_open_version"] == 4


def test_the_same_identity_twice_is_refused_wherever_the_first_one_is() -> None:
    """D201-V16: one duplicated logical ID, whatever the counts say."""
    again = {**BASE, (ASSERTION, "one", "1"): 1}
    assert refusal(lambda: check(rows_of(), again)) == ("segment_key_duplicate", "one")
    once = rows_of()["assertions"]
    with pytest.raises(CommitRefusal, match="segment_key_duplicate"):
        ordered(LAYOUTS["assertions"], [*once, once[0]])
    closed = {**BASE, ("assertion_closure", "old", "1"): 1}
    found = refusal(lambda: check(rows_of(closures=[closure_row("old", 1, 2)]), closed))
    assert found == ("segment_key_duplicate", "old")


def test_rows_in_another_order_are_refused() -> None:
    rows = rows_of()
    rows["lineage"] = rows["lineage"][::-1]
    assert refusal(lambda: check(rows))[0] == "segment_rows_unordered"


@pytest.mark.parametrize(
    "closure",
    [closure_row("nobody", 1, 2), closure_row("old", 2, 3), closure_row("one", 2, 2)],
    ids=["of nothing", "of another beginning", "before it began"],
)
def test_a_closure_closes_something_that_was_accepted_before_it(closure: Any) -> None:
    found = refusal(lambda: check(rows_of(closures=[closure])))
    assert found[0] == "segment_closure_unresolved"


@pytest.mark.parametrize("parent", [on_assertion("nobody"), ("entity_anchor", "nowhere", "")])
def test_a_reference_to_nothing_is_refused(parent: Any) -> None:
    found = refusal(lambda: check(rows_of(edges=[edge_row("one", parent, 2)])))
    assert found == ("segment_reference_missing", parent[1])


def test_a_parent_of_this_scope_was_there_before_what_rests_on_it() -> None:
    rows = rows_of(edges=[edge_row("one", on_assertion("old"), 2)])
    later = {**BASE, (ASSERTION, "old", "1"): 3}
    assert refusal(lambda: check(rows, later)) == ("segment_reference_missing", "old")


def test_an_edge_of_something_that_is_not_here_is_refused() -> None:
    rows = rows_of(edges=[edge_row("old", known_from=1)])
    assert refusal(lambda: check(rows)) == ("segment_reference_missing", "old")


def test_an_assertion_that_rests_on_nothing_is_refused() -> None:
    """D201-V16: a missing selection edge."""
    rows = rows_of()
    rows["lineage"] = rows["lineage"][1:]
    assert refusal(lambda: check(rows))[0] == "segment_lineage_missing"


def test_a_circle_of_derivation_is_refused() -> None:
    edges = [edge_row("one", on_assertion("two"), 2), edge_row("two", on_assertion("one"), 2)]
    assert refusal(lambda: check(rows_of(edges=edges)))[0] == "segment_lineage_cycle"


@pytest.mark.parametrize(("known", "frontier", "stands"),
                         [(4, {"A": 2, "B": 4}, True), (5, {"A": 2, "B": 4}, False),
                          (4, {"A": 2}, False), (4, None, False)])  # fmt: skip
def test_a_parent_in_another_scope_was_accepted_by_the_cut_of_the_commit(
    known: int, frontier: Any, stands: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = []
    monkeypatch.setattr(
        rules, "stored_frontier", lambda conn, cut: asked.append(cut) or frontier
    )  # fmt: skip
    rows = rows_of(edges=[edge_row("one", on_assertion("there"), 2, scope="B")])
    conn = answering([("there", "1", "B", known)])
    if stands:
        check(rows, conn=conn)
    else:
        assert refusal(lambda: check(rows, conn=conn)) == ("segment_reference_missing", "there")
    assert asked == [("A", 2)]


# --- the indexes ------------------------------------------------------------------------------


def followed(rows: Mapping[str, Any]) -> Any:
    files = {
        kind: open_file(LAYOUTS[kind], write_file(LAYOUTS[kind], rows[kind], row_group_rows=2),
                        records=len(rows[kind]))
        for kind in KINDS
    }  # fmt: skip
    return rules.require_index_followed(files, rows, NAMES)


def full() -> dict[str, Any]:
    return rows_of(entities=[entity_row("new", 2)], closures=[closure_row("old", 1, 2)])


def test_each_entry_leads_to_its_record_and_each_record_has_one() -> None:
    assert followed(full()) == {"index_entries_followed": 5 + 3}


def _changed(index: str, column: str, value: Any, at: int = 0) -> Callable[[dict[str, Any]], None]:
    def change(rows: dict[str, Any]) -> None:
        entry = list(rows[index][at])
        place = LAYOUTS[index].names.index(column)
        assert entry[place] != value
        entry[place] = value
        rows[index] = (*rows[index][:at], tuple(entry), *rows[index][at + 1 :])

    return change


def _dropped(index: str) -> Callable[[dict[str, Any]], None]:
    def change(rows: dict[str, Any]) -> None:
        rows[index] = rows[index][:-1]

    return change


@pytest.mark.parametrize(
    "change",
    [
        _changed("key_index", "row", 1), _changed("key_index", "row", 7),
        _changed("key_index", "row", -1), _changed("key_index", "row_group", 1),
        _changed("key_index", "segment_id", "segment-lineage"),
        _changed("key_index", "segment_id", "segment-of-another-set"),
        _changed("key_index", "semantic_hash", "0" * 64),
        _changed("key_index", "record_id", "onf"), _changed("key_index", "known_from", 1),
        _changed("reverse_index", "row", 1), _changed("reverse_index", "role", "control"),
        _changed("reverse_index", "parent_id", "native-v2-2"),
        _changed("reverse_index", "segment_id", "segment-assertions"),
        _dropped("key_index"), _dropped("reverse_index"),
    ],
)  # fmt: skip
def test_an_index_that_is_wrong_in_one_place_is_refused(
    change: Callable[[dict[str, Any]], None],
) -> None:
    rows = full()
    change(rows)
    code = refusal(lambda: followed(rows))[0]
    assert code in {"segment_index_differs", "segment_bytes_differ"}


def test_two_entries_of_one_record_do_not_hide_one_that_has_none() -> None:
    rows = full()
    rows["key_index"] = (rows["key_index"][0], *rows["key_index"][:-1])
    assert refusal(lambda: followed(rows))[0] == "segment_index_differs"


# --- the sets before --------------------------------------------------------------------------


def _sealed(name: str, upto: int, keys: Any) -> Any:
    """A set as far as its key index is asked for."""
    layout = LAYOUTS["key_index"]
    index = SimpleNamespace(records=len(keys), semantic_digest=semantic_digest(layout, keys))
    return SimpleNamespace(set_id=name, asked=Range("A", 0, upto), segments={"key_index": index})


def test_the_records_of_the_sets_before_are_those_of_the_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = index_rows(content_of(["one", "two"], entities=[entity_row("place")]).rows, NAMES, 9)
    second = index_rows(content_of(["three"], known_from=3).rows, NAMES, 9)
    sets = [_sealed("first", 2, first["key_index"]), _sealed("second", 4, second["key_index"])]
    now = [row[:5] for row in (*second["key_index"], *first["key_index"])]
    monkeypatch.setattr(rules, "read_keys", lambda conn, asked, most: [*now])
    conn: Any = object()
    assert rules.keys_before(conn, "A", [], 10) == {}
    assert rules.keys_before(conn, "A", sets, 10) == {
        (ASSERTION, "one", "1"): 1, (ASSERTION, "two", "1"): 1, ON_PLACE: 1,
        (ASSERTION, "three", "1"): 3,
    }  # fmt: skip
    sealed = [*now]
    late = (*now[0][:3], 2, now[0][4])  # of the other set by what the row says now
    for changed in (sealed[1:], [*sealed, (ASSERTION, "more", "1", 2, "0" * 64)],
                    [(*sealed[0][:4], "0" * 64), *sealed[1:]], [late, *sealed[1:]]):  # fmt: skip
        now[:] = changed
        code = refusal(lambda: rules.keys_before(conn, "A", sets, 10))[0]
        assert code == "segment_records_differ"
