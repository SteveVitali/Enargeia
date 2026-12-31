"""Which assertions share an origin (09 §3, §4.3; D202 scenario R17; D-SEM01C-7)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.codec import VersionRef
from engine.reconciliation.dependence import CAPTURE, Assignment, Node, assigned, grouped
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
    assert _ask(answer) is None


def test_an_assignment_counts_from_the_commit_that_recorded_it() -> None:
    late = replace(copied("a", "b"), known=("A", 2))
    assert _ask((copied("a", "b"), late)) == (copied("a", "b"),)
    assert _ask((late,), {"A": 2}) == (late,)
    assert _ask((late,), {"B": 9}) == ()


def test_a_deadlock_stays_a_deadlock_and_no_owner_is_no_assessment() -> None:
    conn: Any = None
    with pytest.raises(psycopg.errors.DeadlockDetected):
        _ask(psycopg.errors.DeadlockDetected())
    assert assigned(None, conn, "t", [], {}) is None


def test_the_owner_is_asked_about_the_assertions_and_their_captures() -> None:
    owner, conn = Answers(()), None
    assigned(owner, conn, "t", [statement("a"), statement("b", origin="capture-a")], {"A": 1})  # type: ignore[arg-type]
    ((nodes, cut),) = owner.asked
    assert nodes == (
        Node("AssertionVersion", "a", "1"), Node("AssertionVersion", "b", "1"),
        Node(CAPTURE, "capture-a"),
    )  # fmt: skip
    assert cut == {"A": 1} and VersionRef("AssertionVersion", "a", "1", "a" * 64)
