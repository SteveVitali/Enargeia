"""The G4 release guard: digest, time, independence, impact, base and artifact-swap negatives, the
approval and current guards, and the deployed digest equal to the approved tested artifact
(OPS04 AC2, AC3; G4 /release_guard, G4-JOB-17/-19/-24)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.release import POSTDEPLOY, PREDEPLOY, check_release, decode_proposal
from engine.release.guard import DEPLOY, POLICY_APPROVAL
from tests.engine.release.support import (
    ARTIFACT,
    AUTHOR,
    BASE,
    OTHER,
    OWNER,
    REVIEWER,
    T0,
    ReleaseWorld,
    current,
    hexdigest,
    proposal_body,
    signer,
    wire_time,
)


@pytest.fixture
def world() -> ReleaseWorld:
    return ReleaseWorld()


def reasons(world, decision=None, phase=PREDEPLOY, now=T0, state=None):
    verdict = check_release(decision or world.decision(), phase, now, world, state or current())
    return verdict.reasons


def test_the_exact_approved_release_is_permitted_before_and_after_deploy(world):
    assert reasons(world) == ()
    deployed = world.deployed()
    world.put_proposal(decode_proposal(proposal_body(state="released")))
    assert (
        reasons(world, deployed, POSTDEPLOY, state=current(installed_artifact_digest=ARTIFACT))
        == ()
    )


# --- digest and binding ---------------------------------------------------------------------


def test_a_decision_naming_another_proposal_digest_is_denied(world):
    assert "proposal_digest_mismatch" in reasons(world, world.decision(proposal_digest=OTHER))


def test_a_proposal_changed_after_approval_invalidates_it(world):
    """G4-JOB-17: the registered proposal's artifact changed after the decision was made."""
    decision = world.decision()
    world.put_proposal(decode_proposal(proposal_body(artifact_digest=OTHER)))
    found = reasons(world, decision)
    assert {"proposal_digest_mismatch", "tested_artifact_mismatch"} <= set(found)


def test_an_unregistered_proposal_is_denied(world):
    assert "proposal_unknown" in reasons(world, world.decision(proposal_id="proposal-9"))


@pytest.mark.parametrize(
    ("field", "reason"),
    [
        ("tested_artifact_digest", "tested_artifact_mismatch"),
        ("approved_base_digest", "base_mismatch"),
        ("source_contract_digest", "source_contract_mismatch"),
        ("test_manifest_digest", "test_manifest_mismatch"),
        ("replay_manifest_digest", "replay_manifest_mismatch"),
        ("impact_manifest_digest", "impact_manifest_mismatch"),
    ],
)
def test_every_bound_digest_must_be_the_proposals(world, field, reason):
    assert reason in reasons(world, world.decision(**{field: hexdigest(field)}))


def test_an_artifact_swap_between_test_and_release_is_denied(world):
    assert "release_artifact_not_tested" in reasons(
        world, world.decision(release_artifact_digest=OTHER)
    )


def test_an_incomplete_impact_is_denied(world):
    world.put_proposal(decode_proposal(proposal_body(state="tested", impact_complete=False)))
    found = reasons(world, world.decision())
    assert "impact_incomplete" in found and "proposal_state" in found


# --- time -----------------------------------------------------------------------------------


def test_a_naive_now_is_refused():
    world = ReleaseWorld()
    assert reasons(world, now=datetime(2026, 12, 28, 12, 0)) == ("time_invalid",)


def test_an_expired_or_not_yet_valid_decision_is_denied(world):
    assert "decision_expired" in reasons(world, now=T0 + timedelta(hours=6))
    assert "decision_expired" in reasons(world, now=T0 - timedelta(hours=1))


def test_an_expired_approval_is_denied(world):
    world.put_approval("policy", expires_at=wire_time(T0))
    assert "policy_approval_expired" in reasons(world)


# --- approvals and independence -------------------------------------------------------------


@pytest.mark.parametrize("status", ["revoked", "rejected"])
def test_a_revoked_or_rejected_approval_is_denied(world, status):
    world.put_approval("semantic", status=status)
    assert f"semantic_approval_{status}" in reasons(world)


def test_an_unregistered_approval_reference_is_nothing(world):
    """A non-empty reference alone never constitutes approval."""
    assert "policy_approval_unknown" in reasons(world, world.decision(policy_approval_ref="yes"))


def test_an_approval_of_the_other_kind_is_unknown(world):
    world.approvals["policy-approval"] = world.approvals["semantic-approval"]
    assert "policy_approval_unknown" in reasons(world)


def test_an_approval_bound_to_another_proposal_or_manifest_is_denied(world):
    world.put_approval("semantic", proposal_digest=OTHER)
    world.put_approval("policy", replay_manifest_digest=OTHER)
    found = reasons(world)
    assert "semantic_approval_proposal_mismatch" in found
    assert "policy_approval_binding_mismatch" in found


def test_an_approval_under_an_older_control_epoch_is_denied(world):
    world.put_approval("semantic", policy_epoch=4)
    assert "semantic_approval_control_stale" in reasons(world)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"active": False}, "policy_signer_inactive"),
        ({"authenticated": False}, "policy_signer_inactive"),
        ({"generation": 4}, "policy_signer_generation_stale"),
        ({"permissions": frozenset({DEPLOY})}, "policy_signer_permission"),
    ],
)
def test_the_signer_is_active_authenticated_current_and_permitted(world, changes, reason):
    world.signers["policy-signer"] = signer("policy-signer", POLICY_APPROVAL, **changes)
    assert reason in reasons(world)


def test_an_unknown_signer_is_denied(world):
    del world.signers["policy-signer"]
    assert "policy_signer_unknown" in reasons(world)


def test_the_independent_reviewer_is_the_semantic_signer(world):
    assert "reviewer_not_semantic_signer" in reasons(
        world, world.decision(independent_reviewer_id="policy-signer")
    )


@pytest.mark.parametrize("who", ["semantic", "policy", "owner"])
def test_the_author_never_approves_or_releases_its_own_proposal(world, who):
    if who == "owner":
        decision = world.decision(release_owner_id=AUTHOR)
    else:
        world.put_approval(who, signer_id=AUTHOR)
        decision = world.decision(independent_reviewer_id=AUTHOR if who == "semantic" else REVIEWER)
    assert "self_admission" in reasons(world, decision)


def test_the_release_owner_holds_release_deploy(world):
    world.signers[OWNER] = signer(OWNER, POLICY_APPROVAL)
    assert "release_owner_permission" in reasons(world)


def test_an_unanswering_registry_denies(world):
    world.raising = True
    assert "registry_unknown" in reasons(world)


def test_a_registry_answer_out_of_shape_denies(world):
    decision = world.decision()
    world.proposals["proposal-1"] = proposal_body()
    assert "registry_unknown" in reasons(world, decision)


# --- current state --------------------------------------------------------------------------


def test_unavailable_current_control_denies(world):
    assert "control_unavailable" in reasons(world, state=current(control=CONTROL_UNAVAILABLE))


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"policy_allowed": False}, "policy_denied"),
        ({"retention_allowed": False}, "retention_denied"),
        ({"policy_epoch": 6}, "control_stale"),
        ({"control_ref": "control-8"}, "control_stale"),
        ({"source_contract_digest": OTHER}, "source_contract_changed"),
        ({"test_manifest_digest": OTHER}, "test_manifest_changed"),
        ({"replay_manifest_digest": OTHER}, "replay_manifest_changed"),
        ({"impact_manifest_digest": OTHER}, "impact_manifest_changed"),
        ({"installed_artifact_digest": OTHER}, "installed_base_changed"),
    ],
)
def test_the_current_state_must_still_be_the_decisions(world, changes, reason):
    """G4-JOB-19/-24: a changed epoch, contract, accepted version or installed base denies."""
    assert reason in reasons(world, state=current(**changes))


def test_a_policy_flag_that_is_merely_truthy_denies(world):
    assert "policy_denied" in reasons(world, state=current(policy_allowed=1))


# --- the deployed digest --------------------------------------------------------------------


def released(world):
    world.put_proposal(decode_proposal(proposal_body(state="released")))


def test_the_deployed_digest_must_be_the_approved_tested_artifact(world):
    released(world)
    found = reasons(world, world.deployed(OTHER), POSTDEPLOY,
                    state=current(installed_artifact_digest=OTHER))  # fmt: skip
    assert "deployed_artifact_mismatch" in found


def test_the_installed_artifact_must_be_the_deployed_one(world):
    released(world)
    found = reasons(world, world.deployed(), POSTDEPLOY,
                    state=current(installed_artifact_digest=BASE))  # fmt: skip
    assert found == ("installed_artifact_mismatch",)
    unknown = reasons(world, world.deployed(), POSTDEPLOY,
                      state=current(installed_artifact_digest=None))  # fmt: skip
    assert unknown == ("installed_artifact_mismatch",)


def test_an_approved_decision_cannot_pass_the_postdeploy_guard(world):
    released(world)
    found = reasons(world, world.decision(), POSTDEPLOY,
                    state=current(installed_artifact_digest=ARTIFACT))  # fmt: skip
    assert "decision_state" in found and "deployed_artifact_mismatch" in found


def test_a_deployed_decision_cannot_pass_the_predeploy_guard(world):
    found = reasons(world, world.deployed())
    assert "decision_state" in found and "deployed_digest_before_deploy" in found


def test_an_unknown_phase_is_denied(world):
    assert reasons(world, phase="deploy") == ("phase_unknown",)


def test_the_verdict_is_a_value(world):
    verdict = check_release(world.decision(), PREDEPLOY, T0, world, current())
    assert verdict.permitted and replace(verdict, reasons=("x",)).permitted is False
    assert OWNER and REVIEWER
