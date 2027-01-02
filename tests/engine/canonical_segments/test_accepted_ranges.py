"""Which commits one set may hold, and how a longer range is cut (ADR-334). The rows are answers in
memory; the database tests read accepted ones."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import ContentLimits
from engine.canonical_segments import Bounds, Cohort, Range, Retention, accepted, cohorts
from engine.canonical_segments.accepted import commits_of, read_keys, retention_of
from engine.canonical_segments.content import index_entry
from tests.support.canonical_segments import (
    answering,
    assertion_row,
    closure_row,
    entity_row,
)

K, L, L2 = Retention("keep", "1"), Retention("leave", "1"), Retention("leave", "2")


def commits(*policies: Retention | None) -> list[tuple[Any, ...]]:
    """One commit for each policy from 1 on, with what its change stated to store the scope's
    records under; ``None``: no group made it."""
    return [
        (at, None, None, None) if kept is None else (at, f"g{at}", f"g{at}", [kept.to_json()])
        for at, kept in enumerate(policies, start=1)
    ]


def refusal(act: Callable[[], object]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.disposition


def cut(rows: list[tuple[Any, ...]], **bounds: int) -> tuple[Cohort, ...]:
    return cohorts(answering(rows), "t1", Range("A", 0, max(len(rows), 1)), Bounds(**bounds))


@pytest.mark.parametrize(
    ("policies", "expected"),
    [
        ((None, K, K), (Cohort(0, 3, K),)),
        ((K, None, L), (Cohort(0, 2, K), Cohort(2, 3, L))),
        ((K, L, K, None), (Cohort(0, 1, K), Cohort(1, 2, L), Cohort(2, 4, K))),
        ((L, L2), (Cohort(0, 1, L), Cohort(1, 2, L2))),
        ((None, None), (Cohort(0, 2, None),)),
    ],
    ids=["the first commit", "one between", "back again", "another version", "no group at all"],
)
def test_a_range_is_cut_where_the_policy_changes(policies: Any, expected: Any) -> None:
    assert cut(commits(*policies)) == expected


@pytest.mark.parametrize("policies", [(K, L), (L, L2), (None, K, None, L)])
def test_two_policies_are_never_in_one_set(policies: Any) -> None:
    rows = commits(*policies)
    asked = Range("A", 0, len(rows))
    found = refusal(lambda: retention_of(asked, commits_of(answering(rows), "t1", asked, Bounds())))
    assert found == ("segment_retention_mixed", "invalid")


def test_a_commit_of_another_tenant_is_told_like_one_that_is_missing() -> None:
    rows = [*commits(K), (2, "g2", None, None)]
    missing = refusal(lambda: cohorts(answering(commits(K)), "t1", Range("A", 0, 2)))
    assert refusal(lambda: cut(rows)) == missing == ("segment_commits_missing", "unavailable")


@pytest.mark.parametrize("policies", [[], [K.to_json(), L.to_json()]], ids=["none", "two"])
def test_a_change_states_one_policy_for_the_scope(policies: Any) -> None:
    assert refusal(lambda: cut([(1, "g1", "g1", policies)])) == ("retention_not_one", "invalid")


def test_a_group_without_its_change_is_unavailable() -> None:
    assert refusal(lambda: cut([(1, "g1", "g1", None)]))[0] == "accepted_change_missing"


@pytest.mark.parametrize("rows", [commits(K, K)[1:], commits(K, K, K)[::2], []])
def test_every_commit_of_the_range_is_there(rows: Any) -> None:
    conn, asked = answering(rows), Range("A", 0, 3)
    assert refusal(lambda: cohorts(conn, "t1", asked)) == ("segment_commits_missing", "unavailable")


def test_more_commits_than_the_bound_are_not_read() -> None:
    assert cut(commits(K, K), commits=2) == (Cohort(0, 2, K),)
    assert refusal(lambda: cut(commits(K, K, K), commits=2))[0] == "segment_exceeds_bound"


@pytest.mark.parametrize(("after", "upto"), [(1, 1), (2, 1), (-1, 1), (0, True), (0, 1.0)])
def test_a_range_is_of_commits(after: Any, upto: Any) -> None:
    assert refusal(lambda: Range("A", after, upto)) == ("segment_range_invalid", "invalid")


# --- what is read of a range ------------------------------------------------------------------


def test_an_assertion_that_no_group_gave_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(accepted, "read_accepted", lambda *_: ())
    act = lambda count: accepted._assertions(  # noqa: E731
        answering([(count,)]), "t1", Range("A", 0, 2), ["g1"], None, ContentLimits()
    )
    assert act(0) == ([], [])
    assert refusal(lambda: act(1)) == ("accepted_rows_differ", "unavailable")


def test_the_limits_of_the_validator_reach_the_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    given = []
    monkeypatch.setattr(accepted, "read_accepted", lambda *asked: given.append(asked))
    conn, limits = answering([(0,)]), ContentLimits(max_items=7)
    accepted._assertions(conn, "t1", Range("A", 0, 2), ["g1"], None, limits)
    assert given == [(conn, "t1", "g1", limits)]


def test_a_record_without_a_use_is_no_record_of_nothing() -> None:
    def parts(*row: Any) -> Any:
        return accepted.stored_parts(answering([row]), Range("A", 0, 2))

    one, two = {"id": "r", "version": "1"}, {"id": "p", "version": "2"}
    assert parts([one], [two]) == {
        ("resource_versions", "r", "1"), ("field_policy_versions", "p", "2"),
    }  # fmt: skip
    for row in (([], [two]), ([one], []), (None, [two]), ([one], None)):
        assert refusal(lambda row=row: parts(*row)) == ("accepted_rows_differ", "unavailable")


def test_what_no_file_holds_is_counted_by_kind_and_an_attachment_once() -> None:
    rows = [("SupportAttachment", 2), ("NativeHandleAttachment", 1), ("D201.SourceRecordHandleV2", 0),
            ("NativeHandleAttachment", 3)]  # fmt: skip
    found = accepted.left_out(answering(rows), Range("A", 0, 2))
    assert found == {"SupportAttachment": 2, "NativeHandleAttachment": 3}


def test_what_an_index_says_of_a_record_is_told_by_its_row_alone() -> None:
    """Without the body, and the same as from the record itself."""
    asserted, entity = assertion_row("one"), entity_row("place")
    closed = closure_row("one", 1, 2)
    answers = iter([[(*asserted[:3], asserted[8])], [entity], [closed]])
    conn: Any = SimpleNamespace(
        execute=lambda *_: SimpleNamespace(fetchall=lambda: next(answers))
    )  # fmt: skip
    assert read_keys(conn, Range("A", 0, 2), 10) == [
        index_entry("assertions", asserted), index_entry("entities", entity),
        index_entry("closures", closed),
    ]  # fmt: skip
    more = answering([(*asserted[:3], asserted[8])] * 2)
    assert refusal(lambda: read_keys(more, Range("A", 0, 2), 1))[0] == "segment_exceeds_bound"
