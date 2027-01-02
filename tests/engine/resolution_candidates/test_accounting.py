"""The one check of a candidate run, against the oracles of D202, and the words of an outcome."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.resolution_candidates import outcome_of, pair_id, run_problems
from engine.resolution_candidates.accounting import Account, require_run
from engine.resolution_candidates.declared import Side
from engine.resolution_candidates.runs import frame_problems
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
    # the feature itself, of a pass that can be run, is unavailable at the source
    features = [feature(e, "7", held=False) for e in "ab"]
    unavailable = searched(frame_of(features=features), features)
    assert all(row["unsearched_pair_count"] is None for row in unavailable["passes"])
    for run in (found, also, unavailable):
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


def opened(status: str, left: int | None, outcome: str = "incomplete_search") -> Any:
    """The designed run with one row that was not searched whole."""

    def change(run: dict[str, Any]) -> None:
        run["passes"][0].update(status=status, unsearched_pair_count=left)
        run.update(algorithm_complete=False, outcome=outcome)

    return change


def counted(**numbers: Any) -> Any:
    return lambda run: run["passes"][0].update(numbers)


ROW = "a_row_contradicts_itself"
GIVEN = "the_pairs_of_a_pass_are_not_those_of_its_account"
# Accounts of which each member alone is well formed, and the one thing that is false of them.
FALSE: dict[str, tuple[Callable[[dict[str, Any]], Any], str]] = {
    "blocked and nothing left": (opened("blocked", 0), ROW),
    "unavailable and nothing left": (opened("unavailable", 0), ROW),
    "an overflow of nothing": (opened("overflow", 0), ROW),
    "complete and unknown": (opened("complete", None), ROW),
    "open and nothing open": (opened("complete", 0), "open_though_every_partition_is_complete"),
    "more without a key than there are": (counted(missing_feature_records=3), ROW),
    "a pair of a pass that made none": (counted(generated_pairs=0), GIVEN),
    "fewer pairs than were made": (counted(generated_pairs=2), GIVEN),
    "deferred to nowhere": (opened("partial", None, "deferred_budget"),
                            "deferred_and_nowhere_to_go_on"),
    "a continuation of what is complete": (
        lambda r: r["passes"][0].update(continuation_ref=dict(r["task_ref"])),
        "a_continuation_of_what_is_not_left"),
}  # fmt: skip


@pytest.mark.parametrize("case", FALSE)
def test_an_account_that_cannot_be_true_is_refused(case: str) -> None:
    change, problem = FALSE[case]
    run = example()
    change(run)
    assert schema_problems(run, "CandidateRun") == []
    assert run_problems(run) == (problem,)


@pytest.mark.parametrize("duplicates", [1, 2])
def test_the_first_of_a_pair_is_no_duplicate(duplicates: int) -> None:
    """Of one pair that was made, none is. Without it the row says that it found nothing."""
    run = example()
    counted(duplicate_pairs=duplicates)(run)
    assert run_problems(run) == (ROW, GIVEN)
    run.update(pairs=[], candidate_count=0, outcome="no_candidates_in_searched_frame")
    assert ROW in run_problems(run)


def test_a_continuation_goes_on_with_the_same_task() -> None:
    run = example()
    opened("partial", None, "deferred_budget")(run)
    run["passes"][0]["continuation_ref"] = dict(run["task_ref"])
    assert run_problems(run) == ()
    run["passes"][0]["continuation_ref"] = dict(run["frame_ref"])
    assert run_problems(run) == ("a_continuation_of_what_is_not_left",)


TWO = [feature("a", "7"), feature("b", "7")]
LICENCE = ("License", "1")


def swapped(run: dict[str, Any]) -> None:
    pair = first(run)
    pair["left"], pair["right"] = pair["right"], pair["left"]


OF_THE_FRAME: dict[str, tuple[Callable[[dict[str, Any]], Any], str]] = {
    "another task": (lambda r: r["task_ref"].update(id="another"), "it_is_of_another_frame"),
    "another frame": (lambda r: r["frame_ref"].update(id="another"), "it_is_of_another_frame"),
    "another generation": (lambda r: r["passes"][1]["index_generation_ref"].update(id="another"),
                           "it_is_of_another_frame"),
    "a partition less": (lambda r: r["passes"].pop(), "its_partitions_are_not_those_of_the_frame"),
    "more records than there are": (counted(eligible_records=3),
                                    "a_partition_looked_at_more_than_there_is"),
    "more pairs than the policy lets": (counted(generated_pairs=1001),
                                        "a_pass_made_more_pairs_than_it_may"),
    "a pass that can be run": (opened("unavailable", None), "a_pass_that_cannot_be_run_was_run"),
    "the ends the other way": (swapped, "a_pair_is_not_of_the_frame"),
    "an end of another scope": (lambda r: first(r)["left"].update(identity_scope="other"),
                                "a_pair_is_not_of_the_frame"),
    "another relation": (lambda r: first(r)["relation"].update(id="other"),
                         "a_pair_is_not_of_the_frame"),
    "the name of another pair": (lambda r: first(r).update(id="other"),
                                 "a_pair_is_not_of_the_frame"),
    "a limit that left nothing": (opened("overflow", 3, "deferred_budget"),
                                  "deferred_though_no_limit_of_the_task_left_a_pair"),
}  # fmt: skip


@pytest.mark.parametrize("case", OF_THE_FRAME)
def test_an_account_that_cannot_be_true_of_its_frame_is_refused(case: str) -> None:
    change, problem = OF_THE_FRAME[case]
    frame = frame_of([one_pass(partitions=1)], features=TWO)
    run = searched(frame, TWO)
    assert frame_problems(run, frame) == ()
    change(run)
    assert frame_problems(run, frame) == (problem,)


def test_what_a_frame_lets_is_asked_of_the_same_run_under_another_limit() -> None:
    frame = frame_of([one_pass(partitions=1)], features=TWO)
    run = searched(frame, TWO)
    none = frame_of([one_pass(partitions=1)], features=TWO, limits={"max_candidate_pairs": 0})
    assert frame_problems(run, none) == ("there_are_more_pairs_than_there_can_be",)
    opened("overflow", 3, "deferred_budget")(run)
    for limits in ({"max_candidate_pairs": 3}, {"max_bytes": 999_999}):
        used = frame_of([one_pass(partitions=1)], features=TWO, limits=limits)
        assert frame_problems(run, used) == ()


def test_a_side_without_anybody_was_never_searched() -> None:
    frame = frame_of(features=TWO, right=Side(LICENCE, "fixture"), ordered=True)
    run = searched(frame, TWO)
    assert frame_problems(run, frame) == ()
    run["passes"][0]["status"] = "partial"
    assert frame_problems(run, frame) == ("a_side_without_anybody_was_searched",)


@pytest.mark.parametrize("case", WRONG)
def test_each_thing_that_a_run_may_not_say_is_found(case: str) -> None:
    change, problem = WRONG[case]
    run = example()
    change(run)
    assert problem in run_problems(run)


def row(status: Any, unsearched: int | None, **stopped: bool) -> Account:
    return Account("p", status, 2, 0, 0, 0, unsearched, status, **stopped)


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
        (0, [row("partial", 0)], (False, "incomplete_search")),
        (1, [row("complete", 0), row("partial", 0)], (False, "incomplete_search")),
        (1, [row("overflow", 3, spent=True)], (False, "deferred_budget")),
        (0, [row("overflow", 3, spent=True)], (False, "incomplete_search")),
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
