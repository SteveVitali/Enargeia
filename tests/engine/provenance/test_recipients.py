"""Recipient repair duties: known versus unknown reach, real notices, never remote erasure."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.provenance import RecordRejected, accept_repair, repair_problems
from engine.use_policy import Evaluation, evaluate_use, thaw
from tests.support.use_policy import T0, World


def repair(**change: Any) -> dict[str, Any]:
    base = {
        "recipient_scope": "known_direct",
        "recipient_ref": "tenant-a",
        "prior_delivery_ids": ["delivery-1"],
        "affected_publication_refs": [],
        "requested_action": "withdraw",
        "obligation_state": "awaiting_policy",
        "notice_evaluation": None,
        "transport_delivery_ids": [],
        "fulfilled_extent": None,
        "pending_owner_next_action": "the notice owner evaluates notify_correction",
        "retention_disposition_ref": {"id": "RD-recipients", "version": "1"},
        "limitations": [],
    }
    return base | change


@pytest.fixture
def notice() -> Evaluation:
    """A real permitting ``notify_correction`` evaluation from the sole evaluator."""
    world = World()
    world.decide(act="notify_correction", channels=("correction_notice",))
    request = world.request(
        act="notify_correction", channels=("correction_notice",), entitlement=None
    )
    found = evaluate_use(request, world.registry, world.control, T0)
    assert isinstance(found, Evaluation) and found.result == "permit"
    return found


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        pytest.param(
            {"recipient_ref": None},
            "known_recipient_needs_permitted_ref_and_retention",
            id="known-without-ref",
        ),
        pytest.param(
            {"recipient_scope": "unknown_onward"},
            "unknown_recipient_has_no_invented_identity",
            id="invented-onward-identity",
        ),
        pytest.param(
            {
                "recipient_scope": "unavailable_history",
                "recipient_ref": None,
                "obligation_state": "fulfilled_to_defined_extent",
                "transport_delivery_ids": ["d"],
                "fulfilled_extent": "all",
            },
            "uncontrolled_recipient_is_never_fulfilled",
            id="unknown-fulfilled",
        ),
        pytest.param(
            {"obligation_state": "queued"},
            "notice_needs_real_notify_correction_evaluation",
            id="queued-without-notice",
        ),
        pytest.param(
            {"obligation_state": "failed", "pending_owner_next_action": None},
            "failed_needs_pending_owner_next_action",
            id="failed-without-owner",
        ),
        pytest.param(
            {"obligation_state": "uncontrolled"},
            "uncontrolled_needs_specific_limits",
            id="uncontrolled-without-limits",
        ),
    ],
)
def test_repair_invariants(change: dict[str, Any], problem: str) -> None:
    assert problem in repair_problems(repair(**change))
    with pytest.raises(RecordRejected):
        accept_repair(repair(**change), None)


def test_a_permitted_notice_is_exactly_the_sealed_evaluation(notice: Evaluation) -> None:
    """Fulfilment names delivery IDs and a defined extent, under the sealed evaluation."""
    fulfilled = repair(
        obligation_state="fulfilled_to_defined_extent",
        notice_evaluation=thaw(notice.record),
        transport_delivery_ids=["d-9"],
        fulfilled_extent="notice delivered to the account mailbox",
    )
    assert accept_repair(fulfilled, notice)["obligation_state"] == "fulfilled_to_defined_extent"
    missing = fulfilled | {"transport_delivery_ids": []}
    assert "fulfilled_needs_delivery_ids_and_defined_extent" in repair_problems(missing)


def test_a_copied_or_rewritten_evaluation_is_no_notice_basis(notice: Evaluation) -> None:
    queued = repair(obligation_state="queued", notice_evaluation=thaw(notice.record))
    with pytest.raises(RecordRejected):
        accept_repair(queued, None)
    forged = dataclasses.replace(notice)  # an equal copy is not the sealed object
    with pytest.raises(RecordRejected):
        accept_repair(queued, forged)
    rewritten = thaw(notice.record) | {"reason_codes": ["permitted", "extra"]}
    with pytest.raises(RecordRejected):
        accept_repair(queued | {"notice_evaluation": rewritten}, notice)


def test_a_serve_evaluation_is_not_a_notice(policy_world: World) -> None:
    serve = evaluate_use(policy_world.request(), policy_world.registry, policy_world.control, T0)
    assert isinstance(serve, Evaluation)
    queued = repair(obligation_state="queued", notice_evaluation=thaw(serve.record))
    assert "notice_evaluation_is_not_a_permitted_notify_correction" in repair_problems(queued)


def test_an_unknown_onward_duty_stays_uncontrolled() -> None:
    accept_repair(
        repair(
            recipient_scope="unknown_onward",
            recipient_ref=None,
            retention_disposition_ref=None,
            obligation_state="uncontrolled",
            pending_owner_next_action=None,
            limitations=["onward copies outside control"],
        ),
        None,
    )
