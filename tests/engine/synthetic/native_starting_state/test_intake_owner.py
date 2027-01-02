"""The semantic-intake owner's static consumption rules on the sealed parent packet (ADR-210 §1):
the journey's committed packet conflicts with them, the conflict is pinned exactly
(``SOURCE_CONFLICTS``, D-DATA00J2-3) and never vouched for, and any other refusal is a problem."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_intake import BATCH_LOCATOR_PREFIX, STREAM_REF_KIND
from engine.synthetic.native_starting_state import (
    SOURCE_CONFLICTS,
    NativeStartingState,
    StartingStateProblem,
    selection_problems,
)
from engine.synthetic.native_starting_state.owners import intake_problems
from tests.engine.synthetic.mutations import put, reported
from tests.engine.synthetic.native_starting_state.support import resealed

INTAKE = "owner:semantic_intake"


def _intake(selection: dict[str, Any]) -> list[StartingStateProblem]:
    return intake_problems(
        selection["/parent_packet"],
        selection["/consumer_receipt_boundary"],
        selection["/accepted_batch"],
        selection["/native_observations"],
    )


def test_the_owner_refuses_the_committed_packet_exactly_as_pinned(
    owned_selection: dict[str, Any],
) -> None:
    """The owner's admission and batch rules refuse the journey's packet on its locators, and
    the receipt's ``accepted`` is therefore not the owner's."""
    assert tuple(_intake(owned_selection)) == SOURCE_CONFLICTS
    assert [p.detail for p in SOURCE_CONFLICTS] == [
        "admission_locator_mismatch",
        "batch_locator_mismatch",
        "accepted, but the intake owner rejects the packet",
    ]


def test_the_state_carries_the_pinned_conflicts_and_passes_only_with_them(
    native_state: NativeStartingState,
) -> None:
    assert native_state.source_conflicts == SOURCE_CONFLICTS
    assert native_state.passed is True
    assert "not vouched for" in native_state.qualification


def test_the_stream_kind_conflict_stands_behind_the_locators(
    owned_selection: dict[str, Any],
) -> None:
    """With both locators spelled as the owner requires, its next rule refuses the stream kind;
    with that too, the owner's static rules accept the packet (the rest needs unowned bodies)."""
    packet = owned_selection["/parent_packet"]
    packet["accepted_batch"]["evidence_locator"] = BATCH_LOCATOR_PREFIX + "D203-batch"
    packet["admission"]["evidence_locator"] = "f1-use-evaluation:semantic-author-use"
    assert [(p.pointer, p.detail) for p in _intake(owned_selection)] == [
        ("/parent_packet/accepted_batch", "batch_stream_mismatch"),
        ("/consumer_receipt_boundary/status", "accepted, but the intake owner rejects the packet"),
    ]
    packet["stream_ref"]["kind"] = STREAM_REF_KIND
    assert _intake(owned_selection) == []


@pytest.mark.parametrize(
    ("pointer", "value", "problem"),
    [
        pytest.param(
            "/parent_packet/envelope/schema_version",
            "2",
            (INTAKE, "/parent_packet", "envelope_schema_unsupported"),
            id="envelope-version",
        ),
        pytest.param(
            "/parent_packet/policy_epoch",
            "03",
            (INTAKE, "/parent_packet/admission", "admission_locator_mismatch"),
            id="epoch-behind-the-locator",
        ),
        pytest.param(
            "/parent_packet/accepted_batch/id",
            "other-batch",
            (INTAKE, "/parent_packet/accepted_batch", "batch_locator_mismatch"),
            id="batch-id-behind-the-locator",
        ),
    ],
)
def test_the_owners_first_refusal_of_each_rule_is_reported(
    owned_selection: dict[str, Any],
    pointer: str,
    value: Any,
    problem: tuple[str, str, str],
) -> None:
    put(pointer, value)(owned_selection)
    assert problem in reported(_intake(owned_selection))


def test_another_refusal_is_a_problem_not_a_conflict(owned_selection: dict[str, Any]) -> None:
    """An intake refusal that is not pinned is a problem of the selection."""
    resealed(put("/parent_packet/envelope/schema_version", "2"))(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert (INTAKE, "/parent_packet", "envelope_schema_unsupported") in reported(found)


def test_a_pinned_conflict_that_no_longer_holds_is_a_problem(
    owned_selection: dict[str, Any],
) -> None:
    """A selection whose admission locator is the owner's spelling no longer conflicts there: the
    pin changed, so it is reported (the operator's decision, never this factory's)."""
    resealed(
        put("/parent_packet/admission/evidence_locator", "f1-use-evaluation:semantic-author-use")
    )(owned_selection)
    found, _ = selection_problems(owned_selection)
    assert (
        INTAKE,
        "/parent_packet/admission",
        "pinned source conflict no longer holds: admission_locator_mismatch",
    ) in reported(found)


def test_a_receipt_that_is_not_accepted_drops_the_receipt_conflict(
    owned_selection: dict[str, Any],
) -> None:
    put("/consumer_receipt_boundary/status", "rejected")(owned_selection)
    assert [p.detail for p in _intake(owned_selection)] == [
        "admission_locator_mismatch",
        "batch_locator_mismatch",
    ]


def test_a_batch_another_than_the_packets_is_refused_by_the_owner(
    owned_selection: dict[str, Any],
) -> None:
    """The stored batch is the owned one: with the packet's locator spelled as the owner wants
    for another batch id, the owner refuses the identity."""
    packet = owned_selection["/parent_packet"]
    packet["accepted_batch"]["id"] = "other-batch"
    packet["accepted_batch"]["evidence_locator"] = BATCH_LOCATOR_PREFIX + "other-batch"
    assert (INTAKE, "/parent_packet/accepted_batch", "batch_identity_mismatch") in reported(
        _intake(owned_selection)
    )
