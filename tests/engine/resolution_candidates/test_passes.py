"""The search in memory: which pairs, and a whole account of what was not searched."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import pytest

from engine.resolution_candidates.accounting import Block
from engine.resolution_candidates.declared import Side
from engine.resolution_candidates.inputs import ABSENT, unseen_value
from engine.resolution_candidates.passes import Eligible, Room, keys_of, search
from tests.support.resolution_candidates import (
    LINK,
    PERMIT_TYPE,
    feature,
    frame_of,
    one_pass,
    pairs_of,
    rows_by,
    schema_problems,
    searched,
    stated,
)

LICENCE = ("License", "1")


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
    by_epoch = one_pass("by-epoch", qualifiers=["epoch"])
    found = run(features, by_epoch)
    assert pairs_of(found) == [("c", "d")]
    also = run(features, by_epoch, one_pass())  # the other pass compares each of them
    assert pairs_of(also) == list(combinations("abcd", 2))
    for one in (found, also):  # whether a and b have an epoch, and which, nobody knows
        rows = [r for r in one["passes"] if r["pass_id"] == "by-epoch"]
        assert {(r["status"], r["unsearched_pair_count"]) for r in rows} == {("partial", None)}
        assert rows[-1]["eligible_records"] == 2 and not one["algorithm_complete"]


def test_a_number_without_the_wanted_qualifier_is_open_whatever_another_pass_has() -> None:
    features = [feature("a", "7"), feature("a", target="r"), feature("c", "7", epoch="2026"),
                feature("c", target="q")]  # fmt: skip
    by_epoch = one_pass("by-epoch", qualifiers=["epoch"])
    found = run(features, by_epoch, one_pass("by-link", LINK))
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    # an issuer that is no text is a part that is lacking too
    nobodys = run([feature("a", "7", issuer=""), feature("c", "7", issuer="")])
    assert (nobodys["pairs"], nobodys["outcome"]) == ([], "incomplete_search")


def test_two_entities_with_a_key_in_different_passes_are_compared_by_none() -> None:
    """The declared passes are complete, and the rows say how many each has no key of
    (D-RES02A-4 (8))."""
    features = [feature("a", "7"), feature("b", target="r")]
    found = run(features, one_pass(), one_pass("by-link", LINK))
    assert (found["outcome"], found["algorithm_complete"]) == (
        "no_candidates_in_searched_frame", True
    )  # fmt: skip
    rows = rows_by(found)
    for name in ("by-number", "by-link"):
        row = rows[name, "no-key"]
        assert (row["eligible_records"], row["missing_feature_records"]) == (1, 1)


@pytest.mark.parametrize(
    "other", [{"asserts": False}, {"stated": False}, {"predicate": ("predicate.text", "1")}]
)
def test_an_entity_without_a_key_in_any_pass_is_an_overflow(other: dict[str, Any]) -> None:
    """09 §5.1: another supported partition or explicit overflow. Nobody compared it."""
    features = [feature("a", "7"), feature("b", "7"), feature("c", "7", **other)]
    found = run(features)
    row = rows_by(found)["by-number", "no-key"]
    assert (row["status"], row["unsearched_pair_count"]) == ("overflow", 2)
    assert pairs_of(found) == [("a", "b")] and total(found, "missing_feature_records") == 1
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    none = run(features[1:])
    assert (none["pairs"], none["outcome"]) == ([], "incomplete_search")
    linked = [*features, feature("c", target="r")]  # now the other pass looks at it
    also = run(linked, one_pass(), one_pass("by-link", LINK))
    assert also["algorithm_complete"] and also["outcome"] == "candidates"


def test_one_entity_without_a_key_is_looked_at_by_nobody_though_it_makes_no_pair() -> None:
    found = run([feature("a", "7", asserts=False)])
    row = rows_by(found)["by-number", "no-key"]
    assert (row["status"], row["unsearched_pair_count"]) == ("partial", 0)
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)


def test_a_value_that_the_index_does_not_hold_leaves_every_partition_open() -> None:
    """It may belong to any key, so nobody can say of one of them that all its pairs are here."""
    found = run([feature("a", "7"), feature("b", "7", held=False)])
    rows = {(r["status"], r["unsearched_pair_count"]) for r in found["passes"]}
    assert rows == {("partial", None)} and len(found["passes"]) == 3
    assert total(found, "missing_feature_records") == 0
    assert all(row["continuation_ref"] is None for row in found["passes"])
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)
    also = run([feature("a", "7"), feature("b", "7"), feature("b", "9", held=False)])
    assert pairs_of(also) == [("a", "b")] and also["outcome"] == "incomplete_search"
    row = rows_by(also)["by-number", "no-key"]  # b is there for the value that is unseen
    assert (row["eligible_records"], row["missing_feature_records"]) == (1, 0)
    # and a key that was left says so, without a number that it does not know
    features = [feature(e, "7") for e in "abc"] + [feature("d", "7", held=False)]
    left = run(features, one_pass(max_key_records=2, partitions=1))
    assert [(r["status"], r["unsearched_pair_count"]) for r in left["passes"]] == [
        ("overflow", None), ("partial", None)
    ]  # fmt: skip


def test_an_entity_that_is_unseen_in_one_pass_is_in_the_open_rows_of_that_pass_only() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("b", target="r", held=False),
                feature("a", target="r")]  # fmt: skip
    found = run(features, one_pass(), one_pass("by-link", LINK))
    rows = {(r["pass_id"], r["status"]) for r in found["passes"]}
    assert rows == {("by-number", "complete"), ("by-link", "partial")}
    assert not found["algorithm_complete"]


@pytest.mark.parametrize(
    ("polarity", "state", "held", "expected"),
    [
        ("asserts", "present", True, False),
        ("asserts", "present", False, True),
        *(("asserts", state, held, False) for state in sorted(ABSENT) for held in (True, False)),
        *(("asserts", state, held, True)
          for state in ("unavailable", "unknown", "policy_omitted") for held in (True, False)),
        ("denies", "present", False, False),
        ("denies", "unavailable", False, False),
        ("unknown", "present", True, True),
        ("unknown", "explicit_null", True, True),
    ],
)  # fmt: skip
def test_only_a_true_absence_says_that_there_is_no_value(
    polarity: str, state: str, held: bool, expected: bool
) -> None:
    assert unseen_value(polarity, state, held=held) is expected


def test_a_pair_that_two_passes_give_is_one_with_both_of_them() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("a", target="r"),
                feature("b", target="r")]  # fmt: skip
    found = run(features, one_pass(), one_pass("by-link", LINK))
    assert found["algorithm_complete"]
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
    features = [feature("a", "7"), feature("b", "7"), feature("x", "7", kind=LICENCE),
                feature("y", "7", kind=LICENCE)]  # fmt: skip
    found = run(features, ordered=True, right=Side(LICENCE, "fixture"))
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
    ("bound", "outcome"),
    [
        ({"passes": [one_pass(max_pairs=2)]}, "incomplete_search"),  # the policy's
        ({"octets": 1500}, "incomplete_search"),  # what one document can hold
        ({"limits": {"max_candidate_pairs": 2}}, "deferred_budget"),  # the task's own
        ({"limits": {"max_bytes": 1500}}, "deferred_budget"),
    ],
)
def test_pairs_that_do_not_fit_a_limit_are_left_by_whole_keys(
    bound: dict[str, Any], outcome: str
) -> None:
    features = [feature(f"{n}{e}", str(n)) for n in range(4) for e in "ab"]
    found = run(features, *bound.pop("passes", ()), **bound)
    made = len(found["pairs"])
    assert 0 < made < 4 and made + total(found, "unsearched_pair_count") == 4
    assert found["outcome"] == outcome
    assert all(row["continuation_ref"] is None for row in found["passes"])


def test_a_limit_that_lets_nothing_be_found_is_an_incomplete_search() -> None:
    """Check 3 has one word for it, whatever stopped it."""
    found = run([feature("a", "7"), feature("b", "7")], limits={"max_candidate_pairs": 0})
    assert (found["pairs"], found["outcome"]) == ([], "incomplete_search")


def test_the_pairs_of_the_partitions_before_count_against_the_policy() -> None:
    """One key in each of two partitions, and a pass that may make one pair."""
    declared = one_pass(partitions=2, max_pairs=1)
    features = [feature(f"{n:02}{e}", str(n)) for n in range(40) for e in "ab"]
    found = run(features, declared)
    made = [row["generated_pairs"] for row in found["passes"]]
    assert sum(made) == 1 and total(found, "unsearched_pair_count") == 39
    assert min(row["eligible_records"] for row in found["passes"][:2]) > 0


def test_a_pair_that_is_there_already_takes_no_room() -> None:
    """Two keys give one pair, or two passes do, and the task may hold one."""
    features = [feature(e, n) for e in "ab" for n in ("7", "8")]
    found = run(features, one_pass(partitions=1), limits={"max_candidate_pairs": 1})
    assert found["algorithm_complete"] and len(found["pairs"]) == 1
    features = [feature("a", "7"), feature("b", "7"), feature("a", target="r"),
                feature("b", target="r")]  # fmt: skip
    also = run(features, one_pass(), one_pass("by-link", LINK), limits={"max_candidate_pairs": 1})
    assert also["algorithm_complete"] and len(also["pairs"]) == 1


def test_no_pair_is_made_of_a_key_before_the_policy_lets_it() -> None:
    """A key of more records than a key may have is counted, and its pairs are never built."""
    features = [feature(f"e{n:04}", "common") for n in range(3_000)]
    frame = frame_of([one_pass(partitions=1, max_key_records=10)], features=features)
    populations = frame.populations(features)
    (declared,) = frame.policy.passes
    keys = keys_of([declared], features, populations)["by-number"]
    found: Block = search(declared, "keys-00", keys, populations, Room(1000, 10**6, 600), 0)
    assert found.pairs == {} and found.account.unsearched == 3_000 * 2_999 // 2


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


def test_a_run_that_was_not_recorded_is_no_deferred_one_though_it_has_pairs() -> None:
    features = [feature("a", "7"), feature("b", "7")]
    found = run(features, one_pass(partitions=1), rows=1, recorded=False)
    assert pairs_of(found) == [("a", "b")]
    assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)


def test_a_partition_that_was_searched_says_whether_it_met_a_value_without_a_key() -> None:
    """One that was not searched has an unknown number for another reason."""
    features = [feature("a", "7"), feature("b", "7", held=False)]
    frame = frame_of(features=features)
    for rows, unseen in ((0, False), (1, True), (None, True)):
        assert stated(frame, features, rows=rows, rest="waiting").unseen is unseen
    seen = features[:1]
    assert stated(frame_of(features=seen), seen, rows=1).unseen is False


def test_partitions_that_may_not_be_searched_any_more_are_blocked() -> None:
    found = run([feature("a", "7"), feature("b", "7")], rows=0, rest="blocked")
    assert {(r["status"], r["continuation_ref"]) for r in found["passes"]} == {("blocked", None)}
    assert found["outcome"] == "incomplete_search"


def test_no_population_is_no_search_and_never_no_match() -> None:
    found = run([], one_pass(), one_pass("near", "spatial_neighbourhood"))
    rows = [(r["partition_id"], r["status"], r["unsearched_pair_count"]) for r in found["passes"]]
    assert rows == [("all", "blocked", None), ("all", "unavailable", None)]
    assert found["outcome"] == "incomplete_search"


@pytest.mark.parametrize("kind", [PERMIT_TYPE, LICENCE])
def test_one_side_without_anybody_is_no_search_either(kind: tuple[str, str]) -> None:
    """Whatever the other side has, there is nobody to compare it with."""
    features = [feature("a", "7", kind=kind), feature("b", "7", kind=kind)]
    for rows in (None, 0):  # searched, and before the job has come to it
        found = run(features, ordered=True, right=Side(LICENCE, "fixture"), rows=rows)
        assert [(r["partition_id"], r["status"]) for r in found["passes"]] == [("all", "blocked")]
        assert found["passes"][0]["eligible_records"] == 2
        assert found["passes"][0]["continuation_ref"] is None
        assert (found["outcome"], found["algorithm_complete"]) == ("incomplete_search", False)


@pytest.mark.parametrize(
    ("there", "entities", "pairs", "lacking"),
    [
        (Eligible(5, None, ordered=False), 5, 10, ()),
        (Eligible(5, None, ordered=True), 5, 20, ()),
        (Eligible(2, 3, ordered=True), 5, 6, ()),
        (Eligible(0, None, ordered=False), 0, 0, ("population",)),
        (Eligible(0, 3, ordered=True), 3, 0, ("left side",)),
        (Eligible(2, 0, ordered=True), 2, 0, ("right side",)),
        (Eligible(0, 0, ordered=True), 0, 0, ("left side", "right side")),
    ],
)
def test_how_much_there_is_to_search(
    there: Eligible, entities: int, pairs: int, lacking: tuple[str, ...]
) -> None:
    assert (there.entities, there.pairs, there.lacking) == (entities, pairs, lacking)


@pytest.mark.parametrize("ordered", [True, False])
@pytest.mark.parametrize("right", [None, Side(LICENCE, "fixture")])
def test_the_eligible_pairs_are_those_that_one_key_of_all_would_give(
    ordered: bool, right: Side | None
) -> None:
    """Asked of the pairs themselves: no record is one with itself."""
    features = [feature(e, "7") for e in "abc"]
    features += [feature(e, "7", kind=LICENCE) for e in "xy"] if right else []
    frame = frame_of(features=features, ordered=ordered or right is not None, right=right)
    populations = frame.populations(features)
    made = populations.pairs(populations.all)
    assert len(made) == populations.pairs_of(populations.all) == frame.eligible.pairs
    assert all(a != b for a, b in made) and len(set(made)) == len(made)


def test_an_entity_of_another_identity_scope_is_not_in_the_population() -> None:
    features = [feature("a", "7"), feature("b", "7"), feature("c", "7", identity_scope="other")]
    assert pairs_of(run(features)) == [("a", "b")]
    assert features[0].type == PERMIT_TYPE
