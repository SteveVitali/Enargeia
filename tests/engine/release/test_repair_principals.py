"""The repair's principals and the authorized decision's bound members (ADR-222 §1, ADR-223 §11):
the semantic signer, the policy signer and the release owner are pairwise distinct; an agent is
never the named deployer; a forward-repair plan alone changes the decision's digest."""

from __future__ import annotations

import pytest

from engine.release import RepairLedger, RepairRefused, check_release, decision_digest
from engine.release.guard import DEPLOY, POLICY_APPROVAL, PREDEPLOY, SEMANTIC_APPROVAL
from tests.engine.release.support import (
    ARTIFACT,
    OWNER,
    T0,
    Appointed,
    ReleaseWorld,
    authorized,
    current,
    signer,
    step,
    through_impact,
)


@pytest.mark.parametrize("pair", ["semantic=policy", "semantic=owner", "policy=owner"])
def test_any_two_of_the_three_principals_coinciding_is_refused(pair):
    """Re-review RR10: exactly two of the three are one principal, for each pair."""
    world = ReleaseWorld()
    if pair == "semantic=policy":
        world.signers["solo"] = signer("solo", SEMANTIC_APPROVAL, POLICY_APPROVAL)
        world.put_approval("semantic", signer_id="solo")
        world.put_approval("policy", signer_id="solo")
        decision = world.decision(independent_reviewer_id="solo")
    elif pair == "semantic=owner":
        world.signers["solo"] = signer("solo", SEMANTIC_APPROVAL, DEPLOY)
        world.put_approval("semantic", signer_id="solo")
        decision = world.decision(independent_reviewer_id="solo", release_owner_id="solo")
    else:
        world.signers["solo"] = signer("solo", POLICY_APPROVAL, DEPLOY)
        world.put_approval("policy", signer_id="solo")
        decision = world.decision(release_owner_id="solo")
    verdict = check_release(decision, PREDEPLOY, T0, world, current())
    assert verdict.reasons == ("approvals_not_independent",)


def test_three_distinct_principals_are_permitted():
    world = ReleaseWorld()
    assert check_release(world.decision(), PREDEPLOY, T0, world, current()).permitted


def test_an_agent_is_never_the_named_deployer():
    """Re-review RR6."""
    world = ReleaseWorld()
    book = RepairLedger(Appointed({"robot": {"G5 deployer", "agent"}}), world)
    book.open("repair-1")
    through_impact(book)
    with pytest.raises(RepairRefused, match="deployer_required"):
        step(book, "release_authorization", OWNER, decision=world.decision(), current=current(),
             deployer_id="robot")  # fmt: skip


def test_a_swapped_forward_repair_plan_alone_is_another_decision():
    """Re-review RR1: the rollback is kept, only the plan differs."""
    world = ReleaseWorld()
    ledger = RepairLedger(Appointed(), world)
    ledger.open("repair-1")
    authorized(world, ledger)
    forged = world.deployed(forward_repair_plan_ref="plan-x")
    assert forged.rollback_artifact_digest == world.decision().rollback_artifact_digest
    assert decision_digest(forged) != decision_digest(world.deployed())
    with pytest.raises(RepairRefused, match="decision_not_authorized"):
        step(ledger, "deploy_observe", "deployer", decision=forged,
             current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip
