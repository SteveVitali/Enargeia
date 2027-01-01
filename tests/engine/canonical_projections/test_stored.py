"""What one reading refuses, and which vector may be read (ADR-317 §2, ADR-321 §§1 and 5). The
statements themselves are shown only by the database tests."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Bounds, require_every_scope, stored
from engine.canonical_projections.stored import read_rows, require_vector
from tests.support.canonical_projections import TENANT, body, read_row

CUT = (("A", 1),)
NEVER: Any = SimpleNamespace(execute=lambda *_: pytest.fail("nothing more is asked"))


def answering(*answers: list[Any]) -> Any:
    """A connection that gives these rows, one list for each statement."""
    left = list(answers)

    def execute(query: bytes, values: Any = None) -> Any:
        rows = left.pop(0)
        return SimpleNamespace(fetchall=lambda: rows, fetchone=lambda: rows[0] if rows else None)

    return SimpleNamespace(execute=execute)


def stored_as(name: str, **changes: Any) -> tuple[Any, ...]:
    row = read_row(name, body())
    return tuple((dict(row.columns) | changes).get(column) for column in stored._COLUMNS)


def refused(act: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code


def test_rows_that_moved_while_they_were_read_are_refused() -> None:
    rows = [stored_as("a"), stored_as("b")]
    found = read_rows(answering([(2, 20, 2)], rows), TENANT, CUT, Bounds())
    assert [row.accepted.identity.assertion_id for row in found] == ["a", "b"]
    moved = answering([(2, 20, 2)], rows[:1])
    assert refused(lambda: read_rows(moved, TENANT, CUT, Bounds())) == "accepted_rows_moved"


def test_a_row_under_another_lineage_than_its_change_is_not_its_bodys() -> None:
    """``lineage_ref`` is bound by no key, no trigger and no receipt (ADR-321 §5)."""
    rows = [stored_as("a"), stored_as("b", index_lineage="another")]
    found = read_rows(answering([(2, 20, 2)], rows), TENANT, CUT, Bounds())
    assert [row.state for row in found] == ["held", "not_projected"]
    assert found[1].operators == ()


@pytest.mark.parametrize(
    ("held", "bounds"),
    [((3, 0, 0), Bounds(assertions=2)), ((0, 0, 3), Bounds(groups=2)),
     ((0, 11, 0), Bounds(octets=10))],
)  # fmt: skip
def test_more_than_one_reading_may_take_is_refused_before_a_body_is_read(
    held: tuple[int, int, int], bounds: Bounds
) -> None:
    conn = answering([held])
    assert refused(lambda: read_rows(conn, TENANT, CUT, bounds)) == "projection_exceeds_bound"


def test_a_long_reading_keeps_the_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    """One heartbeat before the statements and one after each ``BEAT_ROWS`` rows."""
    monkeypatch.setattr(stored, "BEAT_ROWS", 2)
    beats: list[int] = []
    rows = [stored_as(name) for name in "abcde"]
    conn = answering([(5, 50, 5)], rows)
    read_rows(conn, TENANT, CUT, Bounds(), lambda: beats.append(1))
    assert len(beats) == 1 + 3


@pytest.mark.parametrize(
    ("vector", "result", "code"),
    [((), "coherent", "vector_unbuildable"),
     (tuple((f"s{n:03}", 1) for n in range(257)), "coherent", "vector_too_wide"),
     (CUT, "unavailable", "knowledge_vector_unavailable"),
     (CUT, "incoherent", "inconsistent_knowledge_vector")],
)  # fmt: skip
def test_a_vector_that_cannot_be_read_says_why(
    monkeypatch: pytest.MonkeyPatch, vector: Any, result: str, code: str
) -> None:
    monkeypatch.setattr(stored, "validate_vector", lambda *_: SimpleNamespace(result=result))
    assert refused(lambda: require_vector(NEVER, vector, Bounds())) == code


def test_a_scope_first_used_after_the_cut_is_no_fault_of_a_recorded_vector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only whoever chooses a vector asks for every scope (ADR-321 §1)."""
    monkeypatch.setattr(stored, "validate_vector", lambda *_: SimpleNamespace(result="coherent"))
    require_vector(NEVER, CUT, Bounds())
    chosen = answering([("A",), ("B",)], [("A",)])
    missing = refused(lambda: require_every_scope(chosen, TENANT, CUT))
    assert missing == "vector_scope_missing"
    require_every_scope(chosen, TENANT, CUT)
