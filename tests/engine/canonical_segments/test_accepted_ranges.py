"""Which commits one set may hold, and how a longer range is cut (ADR-334). The rows are answers in
memory; the database tests read accepted ones."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_segments import Bounds, Cohort, Range, Retention, cohorts
from engine.canonical_segments.accepted import read_content
from tests.support.canonical_segments import answering

K, L, L2 = Retention("keep", "1"), Retention("leave", "1"), Retention("leave", "2")


def stated(retention: Retention, scope: str = "A") -> list[dict[str, Any]]:
    """The participants of a change, one of them under ``retention``."""

    def participant(scope_id: str, kept: Retention) -> dict[str, Any]:
        bindings = [
            {"gate_act": "derive", "retention_ref": {"id": "no", "version": "0"}},
            {"gate_act": "store", "retention_ref": kept.to_json()},
        ]
        return {"scope_id": scope_id, "current_policy_bindings": bindings}

    return [participant("other", Retention("elsewhere", "9")), participant(scope, retention)]


def commits(*policies: Retention | None) -> list[tuple[Any, ...]]:
    """One commit for each policy from 1 on; ``None``: no group made it."""
    return [
        (at, None, None, None) if kept is None else (at, f"g{at}", f"g{at}", stated(kept))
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
    found = refusal(
        lambda: read_content(answering(rows), "t1", Range("A", 0, len(rows)), Bounds())
    )  # fmt: skip
    assert found == ("segment_retention_mixed", "invalid")


def test_a_commit_of_a_group_that_the_tenant_does_not_see_is_anothers() -> None:
    rows = [*commits(K), (2, "g2", None, None)]
    assert refusal(lambda: cut(rows)) == ("segment_range_of_another_tenant", "forbidden")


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
