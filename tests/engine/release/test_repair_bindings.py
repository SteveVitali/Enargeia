"""Repair round 1 (ADR-222 §1): the repair ledger binds the whole authorized decision, spends
decisions and proposals ledger-wide, keeps failing results per artifact, keeps step times
ordered, ties its actors to the decision, checks rollback and records an unplanned recovery
before refusing it. Regressions of the OPS04 review (MINOR-3/-4/-5) and audit (H2, M1, L4, L5)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from engine.release import (
    RegressionResult,
    RepairLedger,
    RepairRefused,
    check_release,
    decision_digest,
    decode_decision,
    decode_proposal,
)
from engine.release.guard import DEPLOY, POLICY_APPROVAL, PREDEPLOY, SEMANTIC_APPROVAL
from tests.engine.release.support import (
    ARTIFACT,
    AUTHOR,
    BASE,
    OTHER,
    OWNER,
    T0,
    Appointed,
    ReleaseWorld,
    authorized,
    current,
    decision_body,
    hexdigest,
    proposal_body,
    proposed,
    released,
    signer,
    step,
    through_impact,
)


class Unavailable:
    def available(self, tenant_id: str, now: datetime) -> bool:
        return False


@pytest.fixture
def world():
    return ReleaseWorld()


@pytest.fixture
def ledger(world):
    book = RepairLedger(Appointed(), world)
    book.open("repair-1")
    return book


# --- the whole authorized decision ----------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"expires_at": "2027-02-01T00:00:00Z"},
        {"rollback_artifact_digest": None, "forward_repair_plan_ref": "plan-x"},
        {"schema_compatibility_ref": "another-compat"},
        {"release_owner_id": "someone-else"},
        {"approved_at": "2026-12-28T11:31:00Z"},
    ],
    ids=["redated", "plan-swapped", "compat-swapped", "owner-swapped", "approval-moved"],
)
def test_deploy_observe_refuses_a_copy_of_the_authorized_decision(world, ledger, changes):
    """Audit H2: only state and the deployed digest may differ from the authorized decision."""
    authorized(world, ledger)
    forged = world.deployed(**changes)
    assert forged.decision_id == world.decision().decision_id
    with pytest.raises(RepairRefused, match="decision_not_authorized"):
        step(ledger, "deploy_observe", "deployer", decision=forged,
             current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip


def test_the_decision_digest_ignores_only_the_lifecycle(world):
    assert decision_digest(world.decision()) == decision_digest(world.deployed())
    assert decision_digest(world.decision()) != decision_digest(
        world.decision(expires_at="2027-02-01T00:00:00Z")
    )


def test_an_authorized_decision_observed_after_it_expired_is_denied(world, ledger):
    authorized(world, ledger)
    later = T0 + timedelta(hours=7)
    with pytest.raises(RepairRefused, match="recovery_unplanned"):
        ledger.record("repair-1", "deploy_observe", "deployer", "e", later,
                      decision=world.deployed(),
                      current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip
    last = ledger.view("repair-1").records[-1]
    assert not last.passed and "decision_expired" in last.reasons


# --- spent once across the ledger -----------------------------------------------------------


def test_a_spent_proposal_never_binds_a_second_repair(world, ledger):
    """Audit M1: after a rollback the same proposal cannot be bound again in a new repair."""
    authorized(world, ledger)
    step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
         current=current(installed_artifact_digest=BASE))  # fmt: skip
    world.put_proposal(decode_proposal(proposal_body(state="approved")))
    ledger.open("repair-2")
    step(ledger, "detect_contain", "incident", repair_id="repair-2")
    step(ledger, "scope_diagnosis", "coordinator", repair_id="repair-2")
    with pytest.raises(RepairRefused, match="proposal_reused"):
        step(ledger, "propose", AUTHOR, proposal=proposed(), repair_id="repair-2")


def test_a_spent_decision_id_never_authorizes_in_a_second_repair(world, ledger):
    """Audit M1: a decision ID authorized in one repair is spent for the whole ledger, even when
    another repair presents it for a new proposal."""
    authorized(world, ledger)
    step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
         current=current(installed_artifact_digest=BASE))  # fmt: skip
    fresh = proposed(proposal_id="proposal-2", semantic_evidence_ref="evidence-2")
    world.put_proposal(decode_proposal(proposal_body(proposal_id="proposal-2",
                                                     semantic_evidence_ref="evidence-2")))  # fmt: skip
    ledger.open("repair-2")
    for name, actor, extra in (
        ("detect_contain", "incident", {}),
        ("scope_diagnosis", "coordinator", {}),
        ("propose", AUTHOR, {"proposal": fresh}),
        ("regression", "tester", {"tests": (RegressionResult("t1", True),)}),
        ("sandbox_replay", "replayer", {}),
        ("semantic_policy_impact", "semantic", {}),
    ):
        step(ledger, name, actor, repair_id="repair-2", **extra)
    reused = decode_decision(decision_body(world.proposals["proposal-2"]))
    assert check_release(reused, PREDEPLOY, T0, world, current()).permitted
    with pytest.raises(RepairRefused, match="decision_spent"):
        step(ledger, "release_authorization", OWNER, decision=reused, current=current(),
             repair_id="repair-2")  # fmt: skip


# --- independence ---------------------------------------------------------------------------


def test_the_two_approvals_and_the_release_owner_are_three_principals(world):
    """Audit L4."""
    world.signers["solo"] = signer("solo", SEMANTIC_APPROVAL, POLICY_APPROVAL, DEPLOY)
    world.put_approval("semantic", signer_id="solo")
    world.put_approval("policy", signer_id="solo")
    decision = world.decision(independent_reviewer_id="solo", release_owner_id="solo")
    verdict = check_release(decision, PREDEPLOY, T0, world, current())
    assert "approvals_not_independent" in verdict.reasons
    world.put_approval("policy")
    decision = world.decision(independent_reviewer_id="solo")
    assert check_release(decision, PREDEPLOY, T0, world, current()).permitted


@pytest.mark.parametrize("name", ["regression", "sandbox_replay", "semantic_policy_impact"])
def test_the_author_never_reviews_its_own_proposal(world, name):
    """Audit L5: G4 independence for the regression, replay and impact steps."""
    roles = {AUTHOR: {"I2 test owner", "F2 replay owner", "F4 semantic owner"}}
    book = RepairLedger(Appointed(roles), world)
    book.open("repair-1")
    step(book, "detect_contain", "incident")
    step(book, "scope_diagnosis", "coordinator")
    step(book, "propose", AUTHOR, proposal=proposed())
    order = ("regression", "sandbox_replay", "semantic_policy_impact")
    others = {"regression": "tester", "sandbox_replay": "replayer"}
    for earlier in order[: order.index(name)]:
        extra = {"tests": (RegressionResult("t1", True),)} if earlier == "regression" else {}
        step(book, earlier, others[earlier], **extra)
    extra = {"tests": (RegressionResult("t1", True),)} if name == "regression" else {}
    with pytest.raises(RepairRefused, match="self_review"):
        step(book, name, AUTHOR, **extra)


# --- failing results and time order ---------------------------------------------------------


def test_a_failing_result_never_flips_for_its_artifact(ledger):
    """Audit L5: a pass needs a new artifact version, even in a new proposal of the same one."""
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposed())
    view = step(ledger, "regression", "tester", tests=(RegressionResult("t1", False),))
    assert not view.records[-1].passed
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "propose", AUTHOR, proposal=proposed(semantic_evidence_ref="evidence-2"))
    with pytest.raises(RepairRefused, match="failing_result_flipped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "propose", AUTHOR, proposal=proposed(artifact_digest=hexdigest("fixed")))
    view = step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    assert view.records[-1].passed
    assert [r.passed for r in view.records if r.step == "regression"] == [False, True]


def test_step_times_strictly_increase(ledger):
    """Audit L5."""
    ledger.record("repair-1", "detect_contain", "incident", "e", T0)
    with pytest.raises(RepairRefused, match="step_time_not_after"):
        ledger.record("repair-1", "scope_diagnosis", "coordinator", "e", T0 - timedelta(days=365))
    with pytest.raises(RepairRefused, match="step_time_not_after"):
        ledger.record("repair-1", "scope_diagnosis", "coordinator", "e", T0)
    with pytest.raises(RepairRefused, match="time_invalid"):
        ledger.record("repair-1", "scope_diagnosis", "coordinator", "e", datetime(2027, 1, 1))


def test_a_naive_decision_time_denies_and_never_raises(world):
    """Audit L5."""
    decision = replace(world.decision(), approved_at=datetime(2026, 12, 28, 11, 0))
    assert check_release(decision, PREDEPLOY, T0, world, current()).reasons == ("time_invalid",)


# --- actors tied to the decision ------------------------------------------------------------


def test_only_the_decisions_release_owner_records_the_authorization(world):
    """Review MINOR-3: another appointed release owner cannot authorize this decision."""
    book = RepairLedger(Appointed({"releaser": {"G5 release owner"}}), world)
    book.open("repair-1")
    through_impact(book)
    with pytest.raises(RepairRefused, match="actor_not_release_owner"):
        step(book, "release_authorization", "releaser", decision=world.decision(),
             current=current())  # fmt: skip


@pytest.mark.parametrize("deployer", [None, "nobody", AUTHOR, OWNER])
def test_the_authorization_names_an_appointed_independent_deployer(world, deployer):
    roles = {AUTHOR: {"G5 deployer"}, OWNER: {"G5 deployer"}}
    book = RepairLedger(Appointed(roles), world)
    book.open("repair-1")
    through_impact(book)
    with pytest.raises(RepairRefused, match="deployer_required"):
        step(book, "release_authorization", OWNER, decision=world.decision(), current=current(),
             deployer_id=deployer)  # fmt: skip


def test_only_the_named_deployer_observes_the_deploy(world):
    book = RepairLedger(Appointed({"deployer-2": {"G5 deployer"}}), world)
    book.open("repair-1")
    through_impact(book)
    view = step(book, "release_authorization", OWNER, decision=world.decision(),
                current=current(), deployer_id="deployer")  # fmt: skip
    assert view.deployer_id == "deployer"
    released(world)
    with pytest.raises(RepairRefused, match="deployer_not_named"):
        step(book, "deploy_observe", "deployer-2", decision=world.deployed(),
             current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip


# --- rollback and unplanned recovery --------------------------------------------------------


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"control": Unavailable()}, "rollback_control_unavailable"),
        ({"schema_compatibility_ref": "compatibility-2"}, "rollback_schema_incompatible"),
        ({"schema_compatibility_ref": None}, "rollback_schema_incompatible"),
    ],
)
def test_a_rollback_needs_current_control_and_the_compatible_schema(world, ledger, changes, reason):
    """Review MINOR-4: G5 Rollback, G4-JOB-24. Without a forward plan the recovery is blocked,
    recorded, then refused."""
    authorized(world, ledger)
    with pytest.raises(RepairRefused, match="recovery_unplanned"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
             current=current(installed_artifact_digest=BASE, **changes))  # fmt: skip
    view = ledger.view("repair-1")
    assert view.state == "recovery_blocked"
    assert reason in view.records[-1].reasons and not view.records[-1].passed


def test_an_unverified_rollback_with_a_forward_plan_requires_forward_repair(world):
    book = RepairLedger(Appointed(), world)
    book.open("repair-1")
    through_impact(book)
    plans = {"forward_repair_plan_ref": "plan-1"}
    step(book, "release_authorization", OWNER, decision=world.decision(**plans), current=current())
    released(world)
    view = step(book, "deploy_observe", "deployer", decision=world.deployed(OTHER, **plans),
                current=current(installed_artifact_digest=BASE, control=Unavailable()))  # fmt: skip
    assert view.state == "forward_repair_required"
    assert "rollback_control_unavailable" in view.records[-1].reasons


def test_a_wrong_deploy_without_a_plan_is_recorded_before_the_refusal(world, ledger):
    """Review MINOR-5: the denied observation stays, the decision is spent, a later pass is
    never possible for it."""
    authorized(world, ledger)
    with pytest.raises(RepairRefused, match="recovery_unplanned"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
             current=current(installed_artifact_digest=OTHER))  # fmt: skip
    view = ledger.view("repair-1")
    last = view.records[-1]
    assert (last.step, last.passed) == ("deploy_observe", False)
    assert "deployed_artifact_mismatch" in last.reasons and "recovery_unplanned" in last.reasons
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(),
             current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip
    assert ledger.view("repair-1").records[-1] == last
