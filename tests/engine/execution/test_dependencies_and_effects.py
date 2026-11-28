"""Dependency plans and logical effect identity (G4-JOB-09, G4-JOB-10)."""

from __future__ import annotations

import pytest

from engine.execution import (
    Dependency,
    DependencyResult,
    EffectRecord,
    ExecutionRefusal,
    next_recovery_revision,
    readiness,
    resolve_effect,
    validate_plan,
)
from tests.support.deadlines import time_limit
from tests.support.execution import DIGEST


def dep(job_id: str, predicate: str = "published", *, required: bool = True) -> Dependency:
    return Dependency(job_id, required, predicate, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "plan",
    [
        pytest.param({"a": (dep("b"),), "b": (dep("a"),)}, id="two-cycle"),
        pytest.param({"a": (dep("b"),), "b": (dep("c"),), "c": (dep("a"),)}, id="three-cycle"),
        pytest.param({"a": (dep("a"),)}, id="self"),
        pytest.param({"a": (dep("missing"),)}, id="missing"),
        pytest.param({"a": (dep("b"), dep("b", "captured")), "b": ()}, id="repeated"),
        pytest.param(
            {"a": tuple(dep(f"j{i}") for i in range(101)), **{f"j{i}": () for i in range(101)}},
            id="over-bound",
        ),
    ],
)
def test_a_cyclic_missing_repeated_or_unbounded_plan_is_rejected(plan: dict) -> None:  # type: ignore[type-arg]
    """Missing, cyclic, self, repeated or more than 100 dependencies reject the whole plan."""
    with time_limit(5), pytest.raises(ExecutionRefusal, match=r"^plan_rejected"):
        validate_plan(plan)


def test_a_bounded_acyclic_plan_with_known_jobs_is_accepted() -> None:
    """A diamond over already registered jobs is a valid plan."""
    validate_plan({"a": (dep("b"), dep("c")), "b": (dep("d"),), "c": (dep("d"),)}, frozenset({"d"}))
    validate_plan(
        {"a": tuple(dep(f"j{i}") for i in range(100))}, frozenset(f"j{i}" for i in range(100))
    )


@pytest.mark.parametrize(
    ("achieved", "finished", "expected"),
    [
        pytest.param({}, False, "waiting", id="pending-waits"),
        pytest.param({"captured": DIGEST}, False, "waiting", id="captured-is-not-published"),
        pytest.param(
            {"captured": DIGEST}, True, "blocked_dependency", id="finished-without-predicate"
        ),
        pytest.param({"published": DIGEST}, True, "ready", id="exact-predicate"),
    ],
)
def test_readiness_needs_the_exact_result_predicate(  # G4-JOB-10
    achieved: dict[str, str], finished: bool, expected: str
) -> None:
    """``captured`` never satisfies a ``published`` dependency: it waits, then blocks."""
    results = {"b": DependencyResult(achieved, finished)}  # type: ignore[arg-type]
    assert readiness((dep("b"),), results) == expected


def test_an_expected_digest_mismatch_blocks() -> None:
    """A required predicate achieved with another result digest blocks the dependant."""
    pinned = Dependency("b", True, "published", "b" * 64)
    assert (
        readiness((pinned,), {"b": DependencyResult({"published": DIGEST}, False)})
        == "blocked_dependency"
    )
    assert readiness((pinned,), {"b": DependencyResult({"published": "b" * 64}, True)}) == "ready"


def test_optional_dependencies_never_hold_a_job_back() -> None:
    """An optional dependency that is pending or failed leaves the job ready."""
    results = {"b": DependencyResult({}, True)}
    assert readiness((dep("b", required=False),), results) == "ready"


def test_same_key_different_request_conflicts_even_after_acceptance() -> None:  # G4-JOB-09
    """The fingerprint is compared first: a changed request under the key is a conflict."""
    for state in ("staged", "accepted"):
        record = EffectRecord("k", "f1", state)  # type: ignore[arg-type]
        with pytest.raises(ExecutionRefusal, match=r"^effect_conflict"):
            resolve_effect(record, "k", "f2")


def test_an_identical_accepted_effect_returns_its_prior_result_and_is_never_rebound() -> None:
    """An accepted identical effect resolves to its prior result; rebinding it is refused."""
    record = EffectRecord("k", "f1", "accepted", 2, "result-1")
    assert resolve_effect(record, "k", "f1") == "prior_result"
    with pytest.raises(ExecutionRefusal, match=r"^accepted_never_rebound"):
        next_recovery_revision(record, "f1", revalidated=True, revalidated_fingerprint="f1")


def test_an_unaccepted_identical_effect_rebinds_only_after_unchanged_revalidation() -> None:
    """Rebind is the next revision of the same row, only with full revalidation that leaves the
    logical request unchanged."""
    record = EffectRecord("k", "f1", "staged", 3)
    assert resolve_effect(record, "k", "f1") == "rebind"
    assert resolve_effect(None, "k", "f1") == "new"
    assert next_recovery_revision(record, "f1", revalidated=True, revalidated_fingerprint="f1") == 4
    with pytest.raises(ExecutionRefusal, match=r"^revalidation_required"):
        next_recovery_revision(record, "f1", revalidated=False, revalidated_fingerprint="f1")
    with pytest.raises(ExecutionRefusal, match=r"^effect_conflict"):
        next_recovery_revision(record, "f1", revalidated=True, revalidated_fingerprint="f9")
