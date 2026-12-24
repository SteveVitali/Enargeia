"""The documents native acceptance builds or decodes closed, checked against their pinned
definitions with the one validator over an extended registry (D-DISC03C-2)."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.native_acceptance import CLAIMS, rebaseline_problems
from engine.native_acceptance.documents import (
    batch_body,
    claims,
    comparison_class,
    decision_class,
    decision_document,
)
from tests.support.native_acceptance import IntakeWorld, permits, problems

NOW = datetime(2026, 12, 24, 6, tzinfo=UTC)


def test_every_decision_is_a_pinned_f2_acceptance_decision(comparable_world: IntakeWorld) -> None:
    """Each F2 decision value builds an ``AcceptanceDecision`` the pinned F2 definition accepts,
    whose claims never include complete absence, cessation or historical completeness."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1)))
    binding = world.binding(staged)["policy_binding"]
    for decision in ("accept_comparable", "accept_observation", "reject", "quarantine", "suspend"):
        allowed, blocked = claims(decision, "not_observed_in_declared_view_only")
        document = decision_document(
            decision_id="d-1", run_id="r-1", batch_id="b-1", assessment_id="c-1",
            decision=decision, allowed=allowed, blocked=blocked, reasons=["why"], decided_at=NOW,
            expected_head=None, fence=3, binding=binding,
            accepted_batch_id="b-1" if decision.startswith("accept") else None,
        )  # fmt: skip
        assert problems(document, "AcceptanceDecision", document="F2") == []
        assert {"complete_absence", "real_world_cessation", "historical_completeness"} <= set(
            blocked
        )
        assert set(allowed) | set(blocked) == set(CLAIMS)


@pytest.mark.parametrize(
    ("state", "comparison", "partitions", "expected"),
    [
        pytest.param(
            "staged", "comparable_frame", ["validated"], "accept_comparable", id="comparable"
        ),
        pytest.param(
            "staged", "positive_observation_only", ["validated"], "accept_observation", id="sweep"
        ),
        pytest.param("partial", "blocked", ["validated", "partial"], "reject", id="partial"),
        pytest.param("partial", "blocked", ["quarantined"], "quarantine", id="quarantined"),
        pytest.param("suspended", "blocked", ["planned"], "suspend", id="suspended"),
        pytest.param("failed", "blocked", ["failed"], "reject", id="failed"),
    ],
)
def test_a_run_decides_only_what_its_coverage_supports(
    state: str, comparison: str, partitions: list[str], expected: str
) -> None:
    """C201 I06: only a staged run is accepted; an incomplete run is rejected, quarantined or
    suspended, never narrowed into a smaller success."""
    assert decision_class(state, comparison, partitions) == expected


@pytest.mark.parametrize(
    ("complete", "provable", "widened", "conflicting", "expected"),
    [
        pytest.param(True, True, False, False, "comparable_frame", id="comparable"),
        pytest.param(True, False, False, False, "positive_observation_only", id="mutable"),
        pytest.param(True, True, True, False, "positive_observation_only", id="widened"),
        pytest.param(True, True, False, True, "positive_observation_only", id="key-conflict"),
        pytest.param(False, True, False, False, "blocked", id="incomplete"),
    ],
)
def test_comparison_needs_a_complete_provable_unwidened_frame_without_conflict(
    complete: bool, provable: bool, widened: bool, conflicting: bool, expected: str
) -> None:
    assert comparison_class(complete, provable, widened, conflicting) == expected


def test_the_batch_body_is_a_registered_native_accepted_batch(
    comparable_world: IntakeWorld,
) -> None:
    """The batch body binds every member in order (its manifest hash changes with the members)
    and is accepted by the registered C201 definition."""
    world = comparable_world
    staged = world.stage(world.staged_run(permits(1, 2)))
    values: dict[str, Any] = {
        "batch_id": staged.batch_id, "stream_ref": staged.stream_ref, "epoch": "e",
        "frame_id": "f", "run_id": staged.run_id, "observations": staged.observations,
        "decision_id": staged.decision_id, "coverage_id": "c", "accepted_at": NOW,
        "policy_epoch": 3, "prior_head": None, "outbox_id": "o",
    }  # fmt: skip
    body = batch_body(**values)
    assert problems(body, "NativeAcceptedBatchV2") == []
    reordered = batch_body(**(values | {"observations": staged.observations[::-1]}))
    assert reordered["manifest_hash"] != body["manifest_hash"]


def _draft() -> dict[str, Any]:
    ref = {"schema_uri": "urn:x", "kind": "StreamContract", "id": "s", "version": "1",
           "digest": "a" * 64}  # fmt: skip
    return {
        "name": "rebaseline", "version": "1", "expected_previous": None, "stream_ref": ref,
        "previous_checkpoint_ref": ref | {"kind": "Checkpoint"},
        "new_frame": {
            "id": "frame-2", "kind": "full_snapshot",
            "selection_ref": {"kind": "RunPlan", "id": "r", "version": "1",
                              "digest": {"algorithm": "sha256", "hex": "b" * 64,
                                         "subject": "manifest"}},
            "required_partition_ids": ["p-1"], "optional_partition_ids": [],
            "expected_count": None, "count_basis_refs": [], "source_snapshot_token_ref": None,
            "observation_start": None, "observation_end": None,
        },
        "reason": "the publisher migrated the dataset", "reconciliation_keys": ["PERMIT_NUM"],
        "expected_missingness": "unknown", "source_change_evidence": [], "max_partitions": 4,
        "max_bytes": 1000,
    }  # fmt: skip


def test_a_closed_rebaseline_draft_decodes_and_its_frame_is_a_pinned_frame() -> None:
    draft = _draft()
    assert rebaseline_problems(draft, "/input") == []
    assert problems(draft["new_frame"], "Frame") == []


@pytest.mark.parametrize(
    ("pointer", "value", "code"),
    [
        pytest.param("/max_partitions", 0, "minimum", id="zero-partitions"),
        pytest.param("/expected_missingness", "complete", "enum", id="missingness"),
        pytest.param("/new_frame/kind", "everything", "enum", id="frame-kind"),
        pytest.param("/stream_ref/digest", "x", "pattern", id="ref-digest"),
        pytest.param("/extra", 1, "unknown_member", id="unknown-member"),
    ],
)
def test_a_rebaseline_draft_problem_is_named_by_its_pointer(
    pointer: str, value: object, code: str
) -> None:
    draft = copy.deepcopy(_draft())
    parts = pointer.strip("/").split("/")
    target: Any = draft
    for part in parts[:-1]:
        target = target[part]
    target[parts[-1]] = value
    assert (f"/input{pointer}", code) in rebaseline_problems(draft, "/input")
