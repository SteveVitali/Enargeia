"""Which assertions share an origin (09 §3, §4.3; D202 scenario R17; D-SEM01C-7)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.codec import VersionRef
from engine.reconciliation.dependence import (
    CAPTURE,
    Assignment,
    Node,
    assigned,
    capture_of,
    grouped,
)
from tests.support.deadlines import time_limit
from tests.support.reconciliation import Answers, copied, judged, names, statement, text


def _groups(statements: Any, *assignments: Assignment) -> list[list[str]]:
    return [names(g) for g in grouped(statements, assignments)]


def test_one_capture_read_twice_is_one_origin() -> None:
    first = statement("a", origin="capture-1")
    again = statement("b", origin="capture-1", selector="/fields/other")
    assert _groups([first, again, statement("c")]) == [["a", "b"], ["c"]]


def test_an_assigned_copy_is_followed_through_records_nobody_asserted() -> None:
    a, b, c = (statement(n) for n in "abc")
    assert _groups([a, b, c], copied("a", "x"), copied("b", "x")) == [["a", "b"], ["c"]]
    assert _groups([a, b, c], copied("a", "x"), copied("x", "y"), copied("c", "y")) == [
        ["a", "c"], ["b"],
    ]  # fmt: skip


def test_copies_that_name_each_other_end_somewhere() -> None:
    a, b = statement("a"), statement("b")
    ring = copied("a", "x"), copied("x", "y"), copied("y", "a")
    with time_limit(5):
        assert _groups([a, b], *ring) == [["a"], ["b"]]


def test_a_copy_of_other_members_says_nothing_of_this_one() -> None:
    a, b = statement("a"), statement("b")
    other, this = frozenset({"/fields/other"}), frozenset({"/fields/status"})
    assert _groups([a, b], copied("a", "b", selectors=other)) == [["a"], ["b"]]
    assert _groups([a, b], copied("a", "b", selectors=this)) == [["a", "b"]]
    half = [copied("a", "x", selectors=this), copied("x", "b", selectors=other)]
    assert _groups([a, b], *half) == [["a"], ["b"]]


def test_a_derived_assertion_shares_the_origin_of_what_it_was_derived_from() -> None:
    a, b = statement("a"), statement("b")
    ends = Node("AssertionVersion", "b", "1"), Node(CAPTURE, "capture-a")
    assert _groups([a, b], replace(copied("b", "a"), relation="derived_from", child=ends[0],
                                   parent=ends[1])) == [["a", "b"]]  # fmt: skip


def test_an_assertion_whose_capture_is_unknown_is_its_own_group() -> None:
    lost = replace(statement("a"), origins=None)
    assert _groups([lost, statement("b")]) == [["a"], ["b"]]
    assert "dependence_not_assessed" in judged(lost, statement("b"), assignments=()).reasons


def test_a_capture_attached_later_joins_groups_and_changes_nothing_else() -> None:
    a, b = statement("a"), statement("b")
    joined = replace(a, later=frozenset({"capture-b"}))
    assert _groups([joined, b]) == _groups([joined, b], copied("b", "x")) == [["a", "b"]]
    alone, together = judged(a, b), judged(joined, b)
    assert (alone.state, alone.alternatives) == (together.state, together.alternatives)
    this, other = (frozenset({f"/fields/{n}"}) for n in ("status", "other"))
    late = replace(a, later=frozenset({"capture-later"}))
    assert _groups([late, b], copied("later", "b", selectors=this)) == [["a", "b"]]
    assert _groups([late, b], copied("later", "b", selectors=other)) == [["a"], ["b"]]


def test_the_capture_of_an_observation_is_the_original_it_names() -> None:
    assert capture_of({"id": "o", "origin_observation_id": None}) == "o"
    assert capture_of({"id": "o", "origin_observation_id": "c"}) == "c"


def test_the_answer_never_says_that_groups_are_independent() -> None:
    a, b = statement("a", text("x")), statement("b", text("x"))
    assessed = judged(a, b, assignments=())
    assert "independence_unknown" in assessed.reasons
    assert "dependence_not_assessed" not in assessed.reasons
    assert "dependence_not_assessed" in judged(a, b).reasons
    assert judged(a, b, assignments=[copied("a", "b")]).reasons == ()


def _ask(answer: Any, cut: dict[str, int] | None = None) -> Any:
    conn: Any = None
    return assigned(Answers(answer), conn, "t", [statement("a")], cut or {"A": 1})


@pytest.mark.parametrize(
    "answer",
    [
        None, "ab", [copied("a", "b")], (object(),), RuntimeError("lost"),
        (replace(copied("a", "b"), evidence=()),),
        (replace(copied("a", "b"), relation="same_host"),),  # type: ignore[arg-type]
        (replace(copied("a", "b"), child="capture-a"),),  # type: ignore[arg-type]
        (replace(copied("a", "b"), known=None),),  # type: ignore[arg-type]
        (replace(copied("a", "b"), evidence=("http://one.example",)),),  # type: ignore[arg-type]
    ],
)  # fmt: skip
def test_an_owner_that_does_not_answer_exactly_has_said_nothing(answer: Any) -> None:
    assert _ask(answer) == (None, False)


def test_an_assignment_counts_from_the_commit_that_recorded_it() -> None:
    late = replace(copied("a", "b"), known=("A", 2))
    assert _ask((copied("a", "b"), late)) == ((copied("a", "b"),), True)
    assert _ask((late,), {"A": 2}) == ((late,), True)


def test_one_recorded_in_a_scope_the_cut_does_not_name_is_not_dropped_in_silence() -> None:
    own = replace(copied("a", "b"), known=("D", 1))
    assert _ask((copied("a", "b"), own)) == ((copied("a", "b"),), False)
    assert _ask((own,), {"A": 1, "D": 1}) == ((own,), True)
    conn: Any = None
    asked = [statement("a")]
    assert assigned(Answers((own,)), conn, "t", asked, None) == ((own,), True)  # the latest state


def test_a_deadlock_stays_a_deadlock_and_no_owner_is_no_assessment() -> None:
    conn: Any = None
    with pytest.raises(psycopg.errors.DeadlockDetected):
        _ask(psycopg.errors.DeadlockDetected())
    assert assigned(None, conn, "t", [], {}) == (None, False)


def test_the_owner_is_asked_about_the_assertions_and_their_captures() -> None:
    owner, conn = Answers(()), None
    a = replace(statement("a"), later=frozenset({"later"}))
    assigned(owner, conn, "t", [a, statement("b", origin="capture-a")], {"A": 1})  # type: ignore[arg-type]
    ((nodes, cut),) = owner.asked
    assert nodes == (
        Node("AssertionVersion", "a", "1"), Node("AssertionVersion", "b", "1"),
        Node(CAPTURE, "capture-a"), Node(CAPTURE, "later"),
    )  # fmt: skip
    assert cut == {"A": 1} and VersionRef("AssertionVersion", "a", "1", "a" * 64)
