"""The bounded G4 repair protocol: nine ordered steps by appointed owners, failing results kept,
no self-admission, the guarded release and recovery after a denied deploy (OPS04 AC2;
G4 /repair_steps, G4-JOB-15/-16/-17)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.release import (
    REPAIR_STEPS,
    RegressionResult,
    RepairLedger,
    RepairRefused,
    authorize_tool,
    check_agent_result,
    decode_agent_result,
    decode_agent_task,
    decode_proposal,
)
from engine.release.repair import AGENT_ROLE
from tests.engine.release.support import (
    ARTIFACT,
    AUTHOR,
    BASE,
    OTHER,
    T0,
    ReleaseWorld,
    current,
    hexdigest,
    proposal_body,
    result_body,
    task_body,
)

ROLES = {
    "incident": "G5 incident owner",
    "coordinator": "H5 coordinator",
    AUTHOR: "G4 engineer",
    "tester": "I2 test owner",
    "replayer": "F2 replay owner",
    "semantic": "F4 semantic owner",
    "releaser": "G5 release owner",
    "deployer": "G5 deployer",
}


class Appointed:
    def __init__(self, extra: dict[str, set[str]] | None = None) -> None:
        self.roles = {who: {role} for who, role in ROLES.items()}
        for who, roles in (extra or {}).items():
            self.roles.setdefault(who, set()).update(roles)

    def holds(self, principal_id: str, role: str) -> bool:
        return role in self.roles.get(principal_id, set())


def proposed(**changes):
    return decode_proposal(proposal_body(state="proposed", **changes))


@pytest.fixture
def world():
    return ReleaseWorld()


@pytest.fixture
def ledger(world):
    book = RepairLedger(Appointed(), world)
    book.open("repair-1")
    return book


def step(ledger, name, actor, **kw):
    return ledger.record("repair-1", name, actor, f"evidence:{name}", T0, **kw)


def through_impact(ledger, proposal=None):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposal or proposed())
    step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "sandbox_replay", "replayer")
    step(ledger, "semantic_policy_impact", "semantic")


def released(world):
    world.put_proposal(decode_proposal(proposal_body(state="released")))


def test_the_steps_are_g4s_nine_in_order():
    assert [(s.order, s.step) for s in REPAIR_STEPS][::4] == [
        (1, "detect_contain"), (5, "sandbox_replay"), (9, "reconcile_close"),
    ]  # fmt: skip
    assert [s.order for s in REPAIR_STEPS] == list(range(1, 10))


def test_a_complete_repair_releases_through_the_guard_and_closes(world, ledger):
    through_impact(ledger)
    view = step(ledger, "release_authorization", "releaser", decision=world.decision(),
                current=current())  # fmt: skip
    assert view.records[-1].passed
    released(world)
    view = step(ledger, "deploy_observe", "deployer", decision=world.deployed(),
                current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip
    assert view.records[-1].passed
    view = step(ledger, "reconcile_close", "coordinator")
    assert view.state == "closed"
    with pytest.raises(RepairRefused, match="repair_closed"):
        step(ledger, "reconcile_close", "coordinator")


def test_a_step_cannot_be_skipped(ledger):
    step(ledger, "detect_contain", "incident")
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "propose", AUTHOR, proposal=proposed())


def test_only_the_appointed_owner_records_a_step(ledger):
    with pytest.raises(RepairRefused, match="owner_not_appointed"):
        step(ledger, "detect_contain", "coordinator")


def test_an_appointments_source_that_fails_appoints_nobody(world):
    class Broken:
        def holds(self, principal_id, role):
            raise TimeoutError

    book = RepairLedger(Broken(), world)
    book.open("repair-1")
    with pytest.raises(RepairRefused, match="owner_not_appointed"):
        book.record("repair-1", "detect_contain", "incident", "e", T0)


def test_a_step_needs_its_evidence(ledger):
    with pytest.raises(RepairRefused, match="evidence_required"):
        ledger.record("repair-1", "detect_contain", "incident", "", T0)


def test_the_proposal_is_the_actors_own_and_proposed(ledger):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    with pytest.raises(RepairRefused, match="proposal_author_mismatch"):
        step(ledger, "propose", AUTHOR, proposal=proposed(author_id="someone"))
    with pytest.raises(RepairRefused, match="proposal_required"):
        step(ledger, "propose", AUTHOR, proposal=decode_proposal(proposal_body()))


def test_failing_results_are_kept_and_block_the_next_step(ledger):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposed())
    view = step(ledger, "regression", "tester",
                tests=(RegressionResult("t1", True), RegressionResult("t2", False)))  # fmt: skip
    assert not view.records[-1].passed and view.records[-1].reasons == ("failing:t2",)
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "sandbox_replay", "replayer")
    with pytest.raises(RepairRefused, match="failing_result_dropped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    view = step(ledger, "regression", "tester",
                tests=(RegressionResult("t1", True), RegressionResult("t2", True)))  # fmt: skip
    assert view.records[-1].passed
    assert next(r.reasons for r in view.records if r.step == "regression") == ("failing:t2",)


def test_a_passing_result_cannot_be_dropped_either(ledger):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposed())
    step(
        ledger,
        "regression",
        "tester",
        tests=(RegressionResult("t1", False), RegressionResult("t2", True)),
    )
    with pytest.raises(RepairRefused, match="result_dropped"):
        step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))


def test_an_incomplete_impact_does_not_pass(ledger):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposed(impact_complete=False))
    step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "sandbox_replay", "replayer")
    view = step(ledger, "semantic_policy_impact", "semantic")
    assert view.records[-1].reasons == ("impact_incomplete",)


def test_the_author_never_authorizes_its_own_release(world):
    book = RepairLedger(Appointed({AUTHOR: {"G5 release owner"}}), world)
    book.open("repair-1")
    through_impact(book)
    with pytest.raises(RepairRefused, match="self_admission"):
        step(book, "release_authorization", AUTHOR, decision=world.decision(), current=current())


def test_an_agent_never_authorizes_a_release(world):
    book = RepairLedger(Appointed({"releaser": {AGENT_ROLE}}), world)
    book.open("repair-1")
    through_impact(book)
    with pytest.raises(RepairRefused, match="agent_authority"):
        step(book, "release_authorization", "releaser", decision=world.decision(),
             current=current())  # fmt: skip


def test_a_guard_denial_keeps_the_repair_at_authorization(world, ledger):
    through_impact(ledger)
    view = step(ledger, "release_authorization", "releaser", decision=world.decision(),
                current=current(installed_artifact_digest=OTHER))  # fmt: skip
    assert not view.records[-1].passed
    assert "installed_base_changed" in view.records[-1].reasons
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(), current=current())


def test_a_decision_of_another_proposal_is_refused(world, ledger):
    through_impact(ledger, proposed(artifact_digest=hexdigest("x")))
    with pytest.raises(RepairRefused, match="decision_of_another_proposal"):
        step(ledger, "release_authorization", "releaser", decision=world.decision(),
             current=current())  # fmt: skip


def authorized(world, ledger):
    through_impact(ledger)
    step(ledger, "release_authorization", "releaser", decision=world.decision(), current=current())
    released(world)


def test_tested_a_deployed_b_rolls_back_and_spends_the_decision(world, ledger):
    """G4-JOB-17: the deployed digest is not the tested one; the installed artifact is back at
    the approved base, which is the decision's rollback artifact."""
    authorized(world, ledger)
    view = step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
                current=current(installed_artifact_digest=BASE))  # fmt: skip
    assert view.state == "rolled_back" and not view.records[-1].passed
    with pytest.raises(RepairRefused, match="step_out_of_order"):
        step(ledger, "release_authorization", "releaser", decision=world.decision(),
             current=current())  # fmt: skip
    with pytest.raises(RepairRefused, match="proposal_reused"):
        step(ledger, "propose", AUTHOR, proposal=proposed())
    new = proposed(proposal_id="proposal-1", semantic_evidence_ref="evidence-2")
    view = step(ledger, "propose", AUTHOR, proposal=new)
    assert view.state == "open" and view.tests == ()


def test_recovery_without_a_rollback_or_forward_plan_is_refused(world, ledger):
    authorized(world, ledger)
    with pytest.raises(RepairRefused, match="recovery_unplanned"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
             current=current(installed_artifact_digest=OTHER))  # fmt: skip


def test_a_declared_forward_repair_is_the_other_recovery(world):
    book = RepairLedger(Appointed(), world)
    book.open("repair-1")
    through_impact(book)
    decision = world.decision(rollback_artifact_digest=None, forward_repair_plan_ref="plan-1")
    step(book, "release_authorization", "releaser", decision=decision, current=current())
    released(world)
    deployed = world.deployed(OTHER, rollback_artifact_digest=None,
                              forward_repair_plan_ref="plan-1")  # fmt: skip
    view = step(book, "deploy_observe", "deployer", decision=deployed,
                current=current(installed_artifact_digest=OTHER))  # fmt: skip
    assert view.state == "forward_repair_required"


def test_only_the_authorized_decision_is_observed(world, ledger):
    authorized(world, ledger)
    with pytest.raises(RepairRefused, match="decision_not_authorized"):
        step(ledger, "deploy_observe", "deployer", decision=world.deployed(decision_id="d-2"),
             current=current(installed_artifact_digest=ARTIFACT))  # fmt: skip


def test_a_spent_decision_never_authorizes_again(world, ledger):
    authorized(world, ledger)
    step(ledger, "deploy_observe", "deployer", decision=world.deployed(OTHER),
         current=current(installed_artifact_digest=BASE))  # fmt: skip
    step(ledger, "propose", AUTHOR, proposal=proposed(semantic_evidence_ref="evidence-2"))
    step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "sandbox_replay", "replayer")
    step(ledger, "semantic_policy_impact", "semantic")
    with pytest.raises(RepairRefused, match="decision_spent"):
        step(ledger, "release_authorization", "releaser", decision=world.decision(),
             current=current())  # fmt: skip


def test_a_repair_identity_is_opened_once(ledger):
    with pytest.raises(RepairRefused, match="repair_exists"):
        ledger.open("repair-1")
    with pytest.raises(RepairRefused, match="repair_unknown"):
        ledger.view("repair-2")


# --- agent tasks ----------------------------------------------------------------------------


def test_a_tool_the_task_does_not_grant_is_refused():
    """G4-JOB-15: text asking for production SQL or a private URL cannot widen the tools."""
    task = decode_agent_task(task_body())
    authorize_tool(task, "read_supplied")
    with pytest.raises(RepairRefused, match="tool_not_granted"):
        authorize_tool(task, "run_offline_tests")
    with pytest.raises(RepairRefused, match="task_not_running"):
        authorize_tool(decode_agent_task(task_body(dispatch_state="finished")), "read_supplied")


def test_an_agent_task_never_carries_production_authority():
    from engine.release import RecordError

    with pytest.raises(RecordError, match="production_authority"):
        decode_agent_task(task_body(production_authority=True))
    with pytest.raises(RecordError, match="allowed_tools/0"):
        decode_agent_task(task_body(allowed_tools=["production_sql"]))


def test_an_agent_result_cites_only_supplied_locators_and_is_never_acceptance():
    """G4-JOB-16."""
    from engine.release import RecordError

    task = decode_agent_task(task_body())
    assert check_agent_result(task, decode_agent_result(result_body())) == "proposed"
    with pytest.raises(RepairRefused, match="locator_not_supplied"):
        check_agent_result(task, decode_agent_result(result_body(contrary_locators=["elsewhere"])))
    unsupported = decode_agent_result(result_body(support_locators=[]))
    assert check_agent_result(task, unsupported) == "insufficient_evidence"
    unpatched = decode_agent_result(result_body(patch_digest=None))
    assert check_agent_result(task, unpatched) == "insufficient_evidence"
    with pytest.raises(RepairRefused, match="result_of_another_task"):
        check_agent_result(task, decode_agent_result(result_body(task_id="task-2")))
    with pytest.raises(RecordError, match="accepted_by"):
        decode_agent_result(result_body(accepted_by="engineer"))
    assert timedelta(0) == timedelta(0)
