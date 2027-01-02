"""What a blocking policy and a resolution task may say: read whole or refused at a place."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.resolution_candidates import FAMILIES, RUNNABLE, UNAVAILABLE, decode_passes, decode_task
from tests.support.resolution_candidates import LINK, one_pass, schema_problems, task_body


def refused(act: Callable[[], Any]) -> tuple[str, str]:
    with pytest.raises(CommitRefusal) as caught:
        act()
    return caught.value.code, caught.value.detail


def test_every_family_is_runnable_or_says_why_it_is_not() -> None:
    assert set(FAMILIES) == set(RUNNABLE) | set(UNAVAILABLE)
    assert not set(RUNNABLE) & set(UNAVAILABLE)
    assert all(reason.startswith("no_") for reason in UNAVAILABLE.values())


def test_a_task_of_the_closed_shape_is_read_whole() -> None:
    body = task_body()
    assert schema_problems(body, "ResolutionTask") == []
    found = decode_task(body)
    assert found.body() == body and found.vector == (("A", 2), ("B", 2))
    assert (found.max_pairs, found.max_input_records) == (1000, 1000)


WRONG_TASKS = {
    "a member more": (lambda b: b.update(extra=1), "/"),
    "a member less": (lambda b: b.pop("effect_key"), "/"),
    "another contract": (lambda b: b.update(contract_type="CandidateRun"), "/contract_type"),
    "no scope": (lambda b: b.update(base_snapshot=[]), "/base_snapshot"),
    "a scope twice": (lambda b: b["base_snapshot"].append({"scope_id": "A", "sequence": 9}),
                      "/base_snapshot"),
    "an empty ID": (lambda b: b.update(task_id=""), "/task_id"),
    "a long ID": (lambda b: b.update(task_id="x" * 257), "/task_id"),
    "a relation without version": (lambda b: b["relation"].pop("version"), "/relation"),
    "a digest that is none": (lambda b: b["policy_ref"].update(digest="A"), "/policy_ref"),
    "a program without schema": (lambda b: b["feature_program_ref"].pop("schema_version"),
                                 "/feature_program_ref"),
    "a negative limit": (lambda b: b["limits"].update(max_bytes=-1), "/limits/max_bytes"),
    "a limit that is no count": (lambda b: b["limits"].update(max_elapsed_ms=True),
                                 "/limits/max_elapsed_ms"),
    "no moment": (lambda b: b["limits"].update(expires_at="soon"), "/limits/expires_at"),
    "a moment of no zone": (lambda b: b["limits"].update(expires_at="2099-01-01T00:00:00"),
                            "/limits/expires_at"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG_TASKS)
def test_what_is_not_the_task_is_refused_at_its_place(case: str) -> None:
    change, pointer = WRONG_TASKS[case]
    body = task_body()
    change(body)
    assert refused(lambda: decode_task(body)) == ("task_shape", pointer)


def test_a_narrower_valid_time_is_refused_and_not_ignored() -> None:
    """Nothing that has landed compares two extents (D-RES02A-3)."""
    extent = {"shape": "unknown", "lower": None, "upper": None, "lower_state": "unknown",
              "upper_state": "unknown", "bounds": "[)",
              "uncertainty_reason": "not stated"}  # fmt: skip
    body = task_body(valid_scope=extent)
    assert schema_problems(body, "ResolutionTask") == []
    assert refused(lambda: decode_task(body)) == ("valid_scope_unsupported", "/valid_scope")


@pytest.mark.parametrize(
    "stated",
    [
        {"shape": "change_window"},
        {"lower_state": "unknown"},
        {"upper_state": "unknown"},
        {"lower": {"domain": "date", "literal": "2026-01-01", "precision": "day",
                   "timezone_basis": None}},
        {"upper": {"domain": "date", "literal": "2026-01-01", "precision": "day",
                   "timezone_basis": None}},
        {"uncertainty_reason": "the end is not known"},
    ],
)  # fmt: skip
def test_an_end_or_a_doubt_beside_the_whole_time_is_not_passed_over(stated: Any) -> None:
    extent = task_body()["valid_scope"] | stated
    found = refused(lambda: decode_task(task_body(valid_scope=extent)))
    assert found in {("valid_scope_unsupported", "/valid_scope"), ("task_shape", "/valid_scope")}


def test_the_passes_of_a_policy_are_read_in_their_order() -> None:
    named = [one_pass("a", qualifiers=["epoch", "program"]), one_pass("b", "spatial_neighbourhood")]
    first, second = decode_passes(named)
    assert (first.pass_id, first.qualifiers) == ("a", ("program", "epoch"))
    assert first.unavailable is None
    assert second.unavailable == "no_rule_that_normalizes_a_geometry_is_registered"


WRONG_PASSES = {
    "none": ([], "/passes"),
    "one ID twice": ([one_pass(), one_pass()], "/passes"),
    "too many rows": ([one_pass(str(n), partitions=64) for n in range(4)], "/passes"),
    "another family": ([one_pass(family="fuzzy")], "/passes/0/family"),
    "no predicate": ([one_pass(predicate=None)], "/passes/0/predicate"),
    "another qualifier": ([one_pass(qualifiers=["issuer"])], "/passes/0/qualifiers"),
    "a qualifier of a link": ([one_pass("l", LINK, qualifiers=["epoch"])],
                              "/passes/0/qualifiers"),
    "no partition": ([one_pass(partitions=0)], "/passes/0/partitions"),
    "a key of one record": ([one_pass(max_key_records=1)], "/passes/0/max_key_records"),
    "more pairs than a run holds": ([one_pass(max_pairs=100_001)], "/passes/0/max_pairs"),
}  # fmt: skip


@pytest.mark.parametrize("case", WRONG_PASSES)
def test_what_is_no_policy_is_refused_at_its_place(case: str) -> None:
    given, pointer = WRONG_PASSES[case]
    assert refused(lambda: decode_passes(given)) == ("blocking_policy_shape", pointer)
