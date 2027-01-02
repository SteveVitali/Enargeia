"""Acceptance proposals: the exact staged batch and parse manifest, and the
``NativeAcceptancePolicyBinding`` sidecar checked against the separate recorded ``store``
evaluation (AC2; C201 ``x_native_bridge`` ``exact_policy_act_binding``/``acceptance_sidecar_join``;
R2-reject-acceptance-act-mismatch, R2-exact-actual-act)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from engine.native_acceptance import AcceptanceRefusal, StagedBatch, store_binding_problems
from tests.support.native_acceptance import IntakeWorld, permits, problems
from tests.support.native_contracts import REALM
from tests.support.use_policy import resource_json

Doc = dict[str, Any]


def _staged(world: IntakeWorld) -> StagedBatch:
    return world.stage(world.staged_run(permits(1)))


def test_a_proposal_records_only_what_the_kernel_admitted(comparable_world: IntakeWorld) -> None:
    """A proposal is recorded with the deciding job the kernel admitted; a refused admission
    records nothing and leaves the batch proposable."""
    world = comparable_world
    staged = _staged(world)
    assert problems(world.binding(staged), "NativeAcceptancePolicyBinding") == []

    def refused(_: object) -> str:
        raise AcceptanceRefusal("conflict", "budget_exhausted")

    with pytest.raises(AcceptanceRefusal):
        world.propose(staged, admit=refused)
    assert world.intake.proposals_of(REALM, staged.batch_id) == ()
    proposal = world.propose(staged)
    assert proposal.job_id == "job-A" and proposal.state == "pending"
    current = world.intake.staged(REALM, staged.batch_id, tenant_id=world.tenant)
    assert current is not None and current.state == "proposed"
    with pytest.raises(AcceptanceRefusal) as again:
        world.propose(staged)
    assert again.value.code == "batch_proposed"


def _extract_binding(world: IntakeWorld, staged: StagedBatch) -> Doc:
    return world.binding(staged, evaluation_id=world.extract_review)


def _gate_act(world: IntakeWorld, staged: StagedBatch) -> Doc:
    binding = world.binding(staged)
    binding["policy_binding"]["gate_act"] = "extract"
    return binding


def _other_batch(world: IntakeWorld, staged: StagedBatch) -> Doc:
    return world.binding(staged) | {"batch_id": "native-batch-other"}


def _other_decision(world: IntakeWorld, staged: StagedBatch) -> Doc:
    return world.binding(staged) | {"acceptance_decision_ref": "acceptance-decision-other"}


def _forged_evaluation(world: IntakeWorld, staged: StagedBatch) -> Doc:
    binding = world.binding(staged)
    binding["policy_binding"]["f1_evaluation"]["valid_until"] = "2099-01-01T00:00:00Z"
    return binding


def _forged_epoch(world: IntakeWorld, staged: StagedBatch) -> Doc:
    binding = world.binding(staged)
    binding["policy_binding"]["current_policy_epoch_at_gate"] += 1
    return binding


def _forged_retention(world: IntakeWorld, staged: StagedBatch) -> Doc:
    binding = world.binding(staged)
    binding["policy_binding"]["retention_ref"] = {"id": "another-retention", "version": "1"}
    return binding


def _missing(world: IntakeWorld, staged: StagedBatch) -> Doc:
    binding = world.binding(staged)
    del binding["policy_binding"]
    return binding


@pytest.mark.parametrize(
    ("make", "kind", "code"),
    [
        pytest.param(_missing, "invalid", "binding_missing", id="sidecar-missing"),
        pytest.param(_extract_binding, "invalid", "wrong_act:store", id="extract-as-store"),
        pytest.param(_gate_act, "invalid", "wrong_act:store", id="gate-act-mismatch"),
        pytest.param(_other_batch, "invalid", "binding_batch_differs", id="another-batch"),
        pytest.param(_other_decision, "invalid", "binding_decision_differs", id="another-decision"),
        pytest.param(
            _forged_evaluation,
            "invalid",
            "store_evaluation_differs",
            id="evaluation-not-the-recorded-one",
        ),
        pytest.param(_forged_epoch, "stale", "policy_epoch_changed", id="epoch-at-gate"),
        pytest.param(_forged_retention, "invalid", "binding_differs", id="retention-differs"),
    ],
)
def test_a_wrong_or_missing_sidecar_is_refused_before_anything_is_recorded(
    comparable_world: IntakeWorld,
    make: Callable[[IntakeWorld, StagedBatch], Doc],
    kind: str,
    code: str,
) -> None:
    """AC2: the sidecar must name exactly the staged batch and its acceptance decision, bind the
    actual ``store`` act (never the observations' ``extract`` grant) at the current epoch and be
    exactly the F2 binding the recorded store evaluation makes; anything else is refused and no
    job is admitted."""
    world = comparable_world
    staged = _staged(world)
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged, binding=make(world, staged))
    assert (refused.value.kind, refused.value.code) == (kind, code)
    assert world.admitted == []
    current = world.intake.staged(REALM, staged.batch_id, tenant_id=world.tenant)
    assert current is not None and current.state == "staged"


def test_a_store_evaluation_judged_stale_after_a_policy_change_is_refused(
    comparable_world: IntakeWorld,
) -> None:
    """A sidecar captured before the policy epoch moved is refused stale: a new evaluation at
    the current epoch is needed."""
    world = comparable_world
    staged = _staged(world)
    binding = world.binding(staged)
    world.acquisition.contracts.desk.policy.record_resource(
        resource_json("R-later"), actor="agent", now=world.tick()
    )
    with pytest.raises(AcceptanceRefusal) as refused:
        world.propose(staged, binding=binding)
    assert (refused.value.kind, refused.value.code) == ("stale", "policy_epoch_changed")


def test_the_extraction_receipts_must_be_exactly_the_staged_parse_manifest(
    comparable_world: IntakeWorld,
) -> None:
    """A proposal cites exactly the staged batch's parse manifest; another digest, an extra or a
    missing receipt is refused."""
    world = comparable_world
    staged = _staged(world)
    forged = copy.deepcopy(staged.extraction_ref()) | {"digest": "0" * 64}
    for receipts in ([], [forged], [staged.extraction_ref(), staged.extraction_ref()]):
        with pytest.raises(AcceptanceRefusal) as refused:
            world.propose(staged, receipts=receipts)
        assert refused.value.code == "extraction_receipt_mismatch"


def test_the_sidecar_decoder_names_every_problem() -> None:
    """The closed decoder reports unknown and missing members and a policy binding the one
    validator refuses, with their pointers."""
    found = store_binding_problems(
        {"batch_id": "", "policy_binding": {"gate_act": "store"}, "extra": 1}, "/input"
    )
    pointers = {p for p, _ in found}
    assert {"/input/extra", "/input/acceptance_decision_ref", "/input/captured_at",
            "/input/batch_id"} <= pointers  # fmt: skip
    assert any(p.startswith("/input/policy_binding") for p in pointers)
