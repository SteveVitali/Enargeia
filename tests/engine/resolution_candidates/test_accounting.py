"""The one check of a candidate run, against the oracles of D202, and the words of an outcome."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.resolution_candidates import outcome_of, pair_id, run_problems
from engine.resolution_candidates.accounting import Account, require_run
from engine.resolution_candidates.declared import Side
from tests.support.canonical_commits import d202_scenario
from tests.support.canonical_content import d202_example
from tests.support.resolution_candidates import (
    feature,
    frame_of,
    one_pass,
    pairs_of,
    schema_problems,
    searched,
)

SHAPE, MISCOUNTED = 3, 4  # schema examples of D202-fixtures.json


def example(index: int = SHAPE) -> dict[str, Any]:
    found: dict[str, Any] = d202_example(index)["instance"]
    return found


def test_the_designed_run_holds_and_the_miscounted_one_does_not() -> None:
    assert schema_problems(example(), "CandidateRun") == [] and run_problems(example()) == ()
    assert schema_problems(example(MISCOUNTED), "CandidateRun") == []
    assert run_problems(example(MISCOUNTED)) == (
        "candidate_count_is_not_the_number_of_unique_pairs",
    )
    with pytest.raises(CommitRefusal, match="candidate_run_inconsistent"):
        require_run(example(MISCOUNTED))


def test_the_library_gives_the_designed_run_for_its_inputs() -> None:
    """The oracle's pair, count, account and outcome, from two entities of one exact key."""
    wanted = example()
    features = [feature(e, "k", kind=("Site", "1"), identity_scope="synthetic-scope",
                        name="a1") for e in "AB"]  # fmt: skip
    frame = frame_of([one_pass("exact_scoped_key", partitions=1)], features=features,
                     left=Side(("Site", "1"), "synthetic-scope"))  # fmt: skip
    found = searched(frame, features)
    assert pairs_of(found) == pairs_of(wanted)
    for member in ("left", "right", "relation", "generating_pass_ids"):
        assert found["pairs"][0][member] == wanted["pairs"][0][member]
    (row, _), (told,) = found["passes"], wanted["passes"]
    same = set(told) - {"partition_id", "index_generation_ref"}
    assert {m: row[m] for m in same} == {m: told[m] for m in same}
    for member in ("candidate_count", "algorithm_complete", "outcome", "true_link_recall_claim"):
        assert found[member] == wanted[member]


def test_a_required_feature_that_is_unavailable_is_an_incomplete_search() -> None:
    """Scenario R24."""
    scenario = d202_scenario(23)
    assert scenario["id"] == "R24" and scenario["expected"]["outcome"] == "incomplete_search"
    found = searched(frame_of([one_pass("near", "spatial_neighbourhood")]), [])
    features = [feature("a", "7")]
    also = searched(frame_of([one_pass(), one_pass("near", "spatial_neighbourhood")],
                             features=features), features)  # fmt: skip
    for run in (found, also):
        assert run["candidate_count"] == scenario["input"]["candidate_count"]
        assert run["outcome"] == scenario["expected"]["outcome"]
        assert run["algorithm_complete"] is False


def test_two_copies_are_one_pair_and_no_claim_of_two_sources() -> None:
    """Scenario R21, as far as a search goes: who counts independent sources is another."""
    scenario = d202_scenario(20)
    assert scenario["id"] == "R21" and scenario["input"]["copy_of"] == {"B": "A"}
    features = [feature(e, "7") for e in scenario["input"]["sources"]]
    found = searched(frame_of(features=features), features)
    assert pairs_of(found) == [("A", "B")]
    assert "source" not in " ".join(found) and "group" not in " ".join(found)


def first(run: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = run["pairs"][0]
    return found


WRONG: dict[str, tuple[Callable[[dict[str, Any]], Any], str]] = {
    "a count": (lambda r: r.update(candidate_count=0),
                "candidate_count_is_not_the_number_of_unique_pairs"),
    "a pair twice": (lambda r: (r["pairs"].append(first(r) | {"id": "again"}),
                                r.update(candidate_count=2)),
                     "candidate_count_is_not_the_number_of_unique_pairs"),
    "one with itself": (lambda r: first(r).update(right=first(r)["left"]),
                        "a_pair_joins_a_record_with_itself"),
    "no such pass": (lambda r: first(r).update(generating_pass_ids=["other"]),
                     "a_pair_names_a_pass_that_is_not_in_the_account"),
    "a partition twice": (lambda r: r["passes"].append(dict(r["passes"][0])),
                          "a_partition_is_in_the_account_twice"),
    "an overflow": (lambda r: r["passes"][0].update(status="overflow", unsearched_pair_count=3),
                    "complete_with_a_partition_that_is_not"),
    "an unknown number": (lambda r: r["passes"][0].update(unsearched_pair_count=None),
                          "complete_with_a_partition_that_is_not"),
    "some left": (lambda r: r["passes"][0].update(unsearched_pair_count=1),
                  "complete_with_a_partition_that_is_not"),
    "nothing found, as if it were all": (
        lambda r: r.update(pairs=[], candidate_count=0, algorithm_complete=False,
                           outcome="no_candidates_in_searched_frame"),
        "an_empty_incomplete_frame_is_no_incomplete_search"),
    "another word": (lambda r: r.update(outcome="no_candidates_in_searched_frame"),
                     "the_outcome_is_not_what_the_account_says"),
    "a claim of recall": (lambda r: r.update(true_link_recall_claim=1.0), "recall_is_claimed"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG)
def test_each_thing_that_a_run_may_not_say_is_found(case: str) -> None:
    change, problem = WRONG[case]
    run = example()
    change(run)
    assert problem in run_problems(run)


def row(status: Any, unsearched: int | None, *, resumes: bool = False) -> Account:
    return Account("p", status, 2, 0, 0, 0, unsearched, status, resumes)


@pytest.mark.parametrize(
    ("pairs", "accounts", "expected"),
    [
        (1, [row("complete", 0)], (True, "candidates")),
        (0, [row("complete", 0)], (True, "no_candidates_in_searched_frame")),
        (0, [row("complete", 0), row("unavailable", None)], (False, "incomplete_search")),
        (1, [row("complete", 0), row("unavailable", None)], (False, "incomplete_search")),
        (1, [row("overflow", 3)], (False, "incomplete_search")),
        (1, [row("partial", None, resumes=True)], (False, "deferred_budget")),
        (0, [row("partial", None, resumes=True)], (False, "incomplete_search")),
        (1, [row("partial", None)], (False, "incomplete_search")),
        (0, [row("blocked", None)], (False, "incomplete_search")),
    ],
)
def test_the_word_of_an_outcome(
    pairs: int, accounts: list[Account], expected: tuple[bool, str]
) -> None:
    assert outcome_of(pairs, accounts) == expected


def test_a_pair_has_one_name_in_every_run_of_its_relation() -> None:
    same = ("same_identity", "1")
    assert pair_id(same, ("a", "b")) == pair_id(same, ("a", "b"))
    names = {pair_id(same, ("a", "b")), pair_id(same, ("b", "a")),
             pair_id(("same_identity", "2"), ("a", "b")), pair_id(same, ("ab", ""))}  # fmt: skip
    assert len(names) == 4
