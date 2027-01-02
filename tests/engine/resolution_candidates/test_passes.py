"""The search in memory: which pairs, and a whole account of what was not searched."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import pytest

from engine.resolution_candidates.declared import Side
from tests.support.resolution_candidates import (
    PERMIT_TYPE,
    feature,
    frame_of,
    one_pass,
    pairs_of,
    rows_by,
    schema_problems,
    searched,
)

LINK = "native_cross_reference"


def run(features: list[Any], *passes: dict[str, Any], **options: Any) -> dict[str, Any]:
    limits = options.pop("limits", None)
    kept = {k: options.pop(k) for k in ("ordered", "right") if k in options}
    frame = frame_of(passes or None, features=features, limits=limits, **kept)
    found = searched(frame, features, **options)
    assert schema_problems(found, "CandidateRun") == []
    return found


def total(found: dict[str, Any], member: str) -> int:
    return sum(row[member] for row in found["passes"])


def test_two_entities_of_one_scoped_number_are_one_pair() -> None:
    found = run([feature("b", "7"), feature("a", "7"), feature("c", "8")])
    assert (pairs_of(found), found["outcome"]) == ([("a", "b")], "candidates")
    assert found["algorithm_complete"] and found["true_link_recall_claim"] is None
    (pair,) = found["pairs"]
    assert pair["generating_pass_ids"] == ["by-number"]
    assert [r["id"] for r in pair["feature_input_refs"]] == ["a-7", "b-7"]
    assert all(row["unsearched_pair_count"] == 0 for row in found["passes"])


def test_the_same_number_of_another_issuer_joins_nothing() -> None:
    found = run([feature("a", "7"), feature("b", "7", issuer="state")])
    assert (found["pairs"], found["outcome"]) == ([], "no_candidates_in_searched_frame")


def test_a_qualifier_that_is_not_stated_is_no_key_and_joins_no_other() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("c", "7", epoch="2026"),
                feature("d", "7", epoch="2026")]  # fmt: skip
    found = run(features, one_pass(qualifiers=["epoch"]))
    assert pairs_of(found) == [("c", "d")]
    none = rows_by(found)["by-number", "no-key"]
    assert (none["missing_feature_records"], none["status"]) == (2, "complete")
    assert pairs_of(run(features)) == list(combinations("abcd", 2))


@pytest.mark.parametrize("other", [{"asserts": False}, {"predicate": ("predicate.text", "1")}])
def test_what_does_not_assert_the_key_is_no_key(other: dict[str, Any]) -> None:
    found = run([feature("a", "7"), feature("b", "7", **other)])
    assert found["pairs"] == [] and total(found, "missing_feature_records") == 1


def test_a_value_that_the_index_does_not_hold_leaves_the_search_open() -> None:
    """Nobody can say what it would have joined, so it is not counted as one that is missing."""
    found = run([feature("a", "7"), feature("b", "7", held=False)])
    row = rows_by(found)["by-number", "no-key"]
    assert (row["status"], row["unsearched_pair_count"]) == ("partial", None)
    assert row["missing_feature_records"] == 0 and row["continuation_ref"] is None
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    also = run([feature("a", "7"), feature("b", "7"), feature("b", "9", held=False)])
    assert pairs_of(also) == [("a", "b")] and also["outcome"] == "incomplete_search"


def test_a_pair_that_two_passes_give_is_one_with_both_of_them() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("a", target="r"),
                feature("b", target="r")]  # fmt: skip
    found = run(features, one_pass(), one_pass("by-link", LINK))
    (pair,) = found["pairs"]
    assert pair["generating_pass_ids"] == ["by-number", "by-link"]
    assert len(pair["feature_input_refs"]) == 4 and found["candidate_count"] == 1
    assert total(found, "generated_pairs") == 2 and total(found, "duplicate_pairs") == 0


def test_a_pair_that_two_keys_of_a_partition_give_is_counted_as_a_duplicate() -> None:
    features = [feature(e, n) for e in "ab" for n in ("7", "8")]
    found = run(features, one_pass(partitions=1))
    row = rows_by(found)["by-number", "keys-00"]
    assert (row["generated_pairs"], row["duplicate_pairs"]) == (2, 1)
    assert len(found["pairs"]) == 1


def test_a_relation_with_a_direction_keeps_both_and_no_record_meets_itself() -> None:
    features = [feature("a", "7"), feature("b", "7")]
    found = run(features, ordered=True)
    assert pairs_of(found) == [("a", "b"), ("b", "a")]
    assert len({p["id"] for p in found["pairs"]}) == 2


def test_two_populations_are_paired_across_only() -> None:
    licence = ("License", "1")
    features = [feature("a", "7"), feature("b", "7"), feature("x", "7", kind=licence),
                feature("y", "7", kind=licence)]  # fmt: skip
    found = run(features, ordered=True, right=Side(licence, "fixture"))
    assert pairs_of(found) == [("a", "x"), ("a", "y"), ("b", "x"), ("b", "y")]
    assert {p["right"]["type"]["id"] for p in found["pairs"]} == {"License"}


def test_a_key_of_too_many_records_is_left_whole_and_counted() -> None:
    features = [feature(f"e{n}", "common") for n in range(5)]
    features += [feature("a", "7"), feature("b", "7")]
    found = run(features, one_pass(max_key_records=4))
    assert pairs_of(found) == [("a", "b")]  # and not the first N of the common one
    assert total(found, "unsearched_pair_count") == 10
    assert [r["status"] for r in found["passes"]].count("overflow") == 1
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)


@pytest.mark.parametrize(
    "bound",
    [{"passes": [one_pass(max_pairs=2)]}, {"limits": {"max_candidate_pairs": 2}},
     {"octets": 1500}],
)  # fmt: skip
def test_pairs_that_do_not_fit_a_limit_are_left_by_whole_keys(bound: dict[str, Any]) -> None:
    features = [feature(f"{n}{e}", str(n)) for n in range(4) for e in "ab"]
    found = run(features, *bound.pop("passes", ()), **bound)
    made = len(found["pairs"])
    assert 0 < made < 4 and made + total(found, "unsearched_pair_count") == 4
    assert found["outcome"] == "incomplete_search"


def test_the_search_finds_exactly_the_pairs_that_share_a_key() -> None:
    """Against every pair of the population, looked at one by one."""
    numbers = {f"e{n:02}": {str(n % 7), str(n % 5 + 10)} for n in range(40)}
    features = [feature(e, n) for e, held in numbers.items() for n in sorted(held)]
    expected = [(a, b) for a, b in combinations(sorted(numbers), 2) if numbers[a] & numbers[b]]
    for partitions in (1, 3, 64):
        found = run(features, one_pass(partitions=partitions))
        assert pairs_of(found) == expected and found["outcome"] == "candidates"
        assert total(found, "missing_feature_records") == 0
        assert len(found["passes"]) == partitions + 1


def test_the_order_of_the_inputs_changes_nothing() -> None:
    features = [feature(f"e{n}", str(n % 3)) for n in range(9)]
    assert run(features) == run(features[::-1])


def test_partitions_that_were_not_reached_are_told_as_left() -> None:
    features = [feature("a", "7"), feature("b", "7")]
    found = run(features, one_pass(), one_pass("by-link", LINK), rows=3)
    rows = [r for r in found["passes"] if r["pass_id"] == "by-link"]
    assert {(r["status"], r["unsearched_pair_count"]) for r in rows} == {("partial", None)}
    assert all(r["continuation_ref"] == found["task_ref"] for r in rows)
    assert found["outcome"] == "deferred_budget" and not found["algorithm_complete"]
    # the same with nothing found yet: check 3 has one word for it
    empty = run(features, one_pass("by-link", LINK), one_pass(), rows=3)
    assert (empty["pairs"], empty["outcome"]) == ([], "incomplete_search")


def test_partitions_that_may_not_be_searched_any_more_are_blocked() -> None:
    found = run([feature("a", "7"), feature("b", "7")], rows=0, rest="blocked")
    assert {(r["status"], r["continuation_ref"]) for r in found["passes"]} == {("blocked", None)}
    assert found["outcome"] == "incomplete_search"


def test_no_population_is_no_search_and_never_no_match() -> None:
    found = run([], one_pass(), one_pass("near", "spatial_neighbourhood"))
    rows = [(r["partition_id"], r["status"], r["unsearched_pair_count"]) for r in found["passes"]]
    assert rows == [("all", "blocked", None), ("all", "unavailable", None)]
    assert found["outcome"] == "incomplete_search"


def test_an_entity_of_another_identity_scope_is_not_in_the_population() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("c", "7", identity_scope="other")]
    assert pairs_of(run(features)) == [("a", "b")]
    assert PERMIT_TYPE == features[0].type
