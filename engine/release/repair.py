"""The bounded G4 repair protocol: nine ordered steps, each by its appointed owner, ending only in
a guarded release or a recorded recovery (ADR-220 §5; OPS04 AC2).

``REPAIR_STEPS`` is G4 ``/repair_steps`` exactly. ``RepairLedger`` records one repair's steps,
append-only and in order:

* the next step is the first not yet passed; a failed step may be recorded again (a new attempt),
  every later one waits (``step_out_of_order``);
* the actor holds the step's owner role by the caller's ``Appointments`` (exactly ``True``; never
  inferred from a name, ``owner_not_appointed``);
* ``propose`` binds one ``RepairProposal`` by its G4 digest, authored by the actor, in state
  ``proposed``; a proposal already bound by this repair is refused (``proposal_reused``);
* ``regression`` records test results; every result recorded before stays recorded (a dropped
  failing result is ``failing_result_dropped``), and the step passes only when every result passes;
* ``release_authorization`` is never by the proposal's author or an agent (``self_admission``,
  ``agent_authority``) and needs ``check_release`` permitted before deploy for a decision of the
  bound proposal digest; ``deploy_observe`` needs it permitted after deploy for that decision;
* a deploy observation that the guard denies moves the repair to recovery: rolled back (the
  observed installed artifact is the decision's rollback artifact, which is the approved base) or
  forward repair required (the decision names a forward-repair plan); otherwise recovery is
  refused (``recovery_unplanned``). The decision is spent: a repair in recovery restarts at
  ``propose`` with a new proposal, and a spent decision never authorizes again
  (``decision_spent``).

In process, fixture layer: no step deploys, merges or admits anything, and an agent result is
never acceptance (``records.decode_agent_result``). Appointments of real owners and the staged
proposal-to-release rehearsal are gated legs (D-OPS04-3, D-OPS04-6).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final, Protocol

from .guard import POSTDEPLOY, PREDEPLOY, Current, Registries, check_release
from .records import AgentResult, AgentTask, ReleaseDecision, RepairProposal, proposal_digest


@dataclass(frozen=True, slots=True)
class RepairStep:
    order: int
    step: str
    owner: str


REPAIR_STEPS: Final = (
    RepairStep(1, "detect_contain", "G5 incident owner"),
    RepairStep(2, "scope_diagnosis", "H5 coordinator"),
    RepairStep(3, "propose", "G4 engineer"),
    RepairStep(4, "regression", "I2 test owner"),
    RepairStep(5, "sandbox_replay", "F2 replay owner"),
    RepairStep(6, "semantic_policy_impact", "F4 semantic owner"),
    RepairStep(7, "release_authorization", "G5 release owner"),
    RepairStep(8, "deploy_observe", "G5 deployer"),
    RepairStep(9, "reconcile_close", "H5 coordinator"),
)
_ORDER: Final = {s.step: s for s in REPAIR_STEPS}
AGENT_ROLE: Final = "agent"


class RepairRefused(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Appointments(Protocol):
    def holds(self, principal_id: str, role: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class RegressionResult:
    test_id: str
    passed: bool


@dataclass(frozen=True, slots=True)
class StepRecord:
    step: str
    actor_id: str
    at: datetime
    passed: bool
    evidence_ref: str
    reasons: tuple[str, ...] = ()


@dataclass
class _Repair:
    repair_id: str
    records: list[StepRecord] = field(default_factory=list)
    proposals: list[RepairProposal] = field(default_factory=list)
    tests: dict[str, bool] = field(default_factory=dict)
    decision: ReleaseDecision | None = None
    spent: set[str] = field(default_factory=set)
    state: str = "open"  # open | rolled_back | forward_repair_required | closed


@dataclass(frozen=True, slots=True)
class RepairView:
    repair_id: str
    state: str
    records: tuple[StepRecord, ...]
    proposal_digest: str | None
    tests: tuple[RegressionResult, ...]


def _holds(appointments: Appointments, actor: str, role: str) -> bool:
    try:
        return appointments.holds(actor, role) is True
    except Exception:
        return False


class RepairLedger:
    def __init__(self, appointments: Appointments, registries: Registries) -> None:
        self.appointments = appointments
        self.registries = registries
        self._lock = threading.Lock()
        self._repairs: dict[str, _Repair] = {}

    def open(self, repair_id: str) -> RepairView:
        with self._lock:
            if repair_id in self._repairs:
                raise RepairRefused("repair_exists")
            self._repairs[repair_id] = _Repair(repair_id)
            return self._view(self._repairs[repair_id])

    def view(self, repair_id: str) -> RepairView:
        with self._lock:
            return self._view(self._get(repair_id))

    def _get(self, repair_id: str) -> _Repair:
        repair = self._repairs.get(repair_id)
        if repair is None:
            raise RepairRefused("repair_unknown")
        return repair

    @staticmethod
    def _view(repair: _Repair) -> RepairView:
        bound = proposal_digest(repair.proposals[-1]) if repair.proposals else None
        tests = tuple(RegressionResult(t, p) for t, p in repair.tests.items())
        return RepairView(repair.repair_id, repair.state, tuple(repair.records), bound, tests)

    @staticmethod
    def _next(repair: _Repair) -> str:
        """The first step not yet passed since the last ``propose`` restart."""
        passed: set[str] = set()
        for record in repair.records:
            if record.step == "propose" and record.passed:
                passed = {s for s in passed if _ORDER[s].order < _ORDER["propose"].order}
            if record.passed:
                passed.add(record.step)
        if repair.state in ("rolled_back", "forward_repair_required"):
            return "propose"
        for step in REPAIR_STEPS:
            if step.step not in passed:
                return step.step
        return ""

    def record(
        self,
        repair_id: str,
        step: str,
        actor_id: str,
        evidence_ref: str,
        now: datetime,
        *,
        proposal: RepairProposal | None = None,
        tests: tuple[RegressionResult, ...] = (),
        decision: ReleaseDecision | None = None,
        current: Current | None = None,
    ) -> RepairView:
        with self._lock:
            repair = self._get(repair_id)
            if repair.state == "closed":
                raise RepairRefused("repair_closed")
            if step not in _ORDER or step != self._next(repair):
                raise RepairRefused("step_out_of_order")
            if not evidence_ref:
                raise RepairRefused("evidence_required")
            if not _holds(self.appointments, actor_id, _ORDER[step].owner):
                raise RepairRefused("owner_not_appointed")
            passed, reasons = self._step(repair, step, actor_id, proposal, tests, decision,
                                         current, now)  # fmt: skip
            repair.records.append(StepRecord(step, actor_id, now, passed, evidence_ref, reasons))
            if step == "reconcile_close" and passed:
                repair.state = "closed"
            return self._view(repair)

    def _step(
        self,
        repair: _Repair,
        step: str,
        actor_id: str,
        proposal: RepairProposal | None,
        tests: tuple[RegressionResult, ...],
        decision: ReleaseDecision | None,
        current: Current | None,
        now: datetime,
    ) -> tuple[bool, tuple[str, ...]]:
        if step == "propose":
            if proposal is None or proposal.state != "proposed":
                raise RepairRefused("proposal_required")
            if proposal.author_id != actor_id:
                raise RepairRefused("proposal_author_mismatch")
            digest = proposal_digest(proposal)
            if any(proposal_digest(p) == digest for p in repair.proposals):
                raise RepairRefused("proposal_reused")
            repair.proposals.append(proposal)
            repair.tests = {}
            repair.state = "open"
            return True, ()
        if not repair.proposals:
            return True, ()  # detect_contain and scope_diagnosis precede any proposal
        bound = repair.proposals[-1]
        if step == "regression":
            if not tests:
                raise RepairRefused("tests_required")
            given = {t.test_id: t.passed for t in tests}
            if len(given) != len(tests):
                raise RepairRefused("test_repeated")
            dropped = [t for t in repair.tests if t not in given]
            if dropped:
                failing_dropped = any(not repair.tests[t] for t in dropped)
                raise RepairRefused(
                    "failing_result_dropped" if failing_dropped else "result_dropped"
                )
            repair.tests = given
            failing = tuple(sorted(t for t, ok in given.items() if not ok))
            return not failing, tuple(f"failing:{t}" for t in failing)
        if step == "semantic_policy_impact" and not bound.impact_complete:
            return False, ("impact_incomplete",)
        if step in ("release_authorization", "deploy_observe"):
            if actor_id == bound.author_id:
                raise RepairRefused("self_admission")
            if _holds(self.appointments, actor_id, AGENT_ROLE):
                raise RepairRefused("agent_authority")
            if decision is None or current is None:
                raise RepairRefused("decision_required")
            if decision.decision_id in repair.spent:
                raise RepairRefused("decision_spent")
            if decision.proposal_digest != proposal_digest(bound):
                raise RepairRefused("decision_of_another_proposal")
            if step == "release_authorization":
                verdict = check_release(decision, PREDEPLOY, now, self.registries, current)
                if verdict.permitted:
                    repair.decision = decision
                return verdict.permitted, verdict.reasons
            authorized = repair.decision
            if authorized is None or authorized.decision_id != decision.decision_id:
                raise RepairRefused("decision_not_authorized")
            verdict = check_release(decision, POSTDEPLOY, now, self.registries, current)
            if not verdict.permitted:
                self._recover(repair, decision, current)
            return verdict.permitted, verdict.reasons
        return True, ()

    @staticmethod
    def _recover(repair: _Repair, decision: ReleaseDecision, current: Current) -> None:
        """A denied deploy observation: roll back to the approved base or require the declared
        forward repair; the decision is spent either way."""
        installed = current.installed_artifact_digest
        rollback = decision.rollback_artifact_digest
        if rollback is not None and rollback == decision.approved_base_digest == installed:
            repair.state = "rolled_back"
        elif decision.forward_repair_plan_ref is not None:
            repair.state = "forward_repair_required"
        else:
            raise RepairRefused("recovery_unplanned")
        repair.spent.add(decision.decision_id)
        repair.decision = None


def authorize_tool(task: AgentTask, tool: str) -> None:
    """Refuse an agent tool the task does not grant (G4-JOB-15); model text never widens it."""
    if task.dispatch_state != "running":
        raise RepairRefused("task_not_running")
    if tool not in task.allowed_tools:
        raise RepairRefused("tool_not_granted")


def check_agent_result(task: AgentTask, result: AgentResult) -> str:
    """The outcome an agent result may claim (G4-JOB-16): a proposal cites only supplied locators
    and has a patch and at least one support locator; otherwise it is refused or reported as
    ``insufficient_evidence``. Never acceptance."""
    if result.task_id != task.task_id:
        raise RepairRefused("result_of_another_task")
    cited = set(result.support_locators) | set(result.contrary_locators)
    if not cited <= set(task.allowed_locator_refs):
        raise RepairRefused("locator_not_supplied")
    if result.outcome == "proposed" and (
        result.patch_digest is None or not result.support_locators
    ):
        return "insufficient_evidence"
    return result.outcome


__all__ = [
    "AGENT_ROLE",
    "REPAIR_STEPS",
    "Appointments",
    "RegressionResult",
    "RepairLedger",
    "RepairRefused",
    "RepairStep",
    "RepairView",
    "StepRecord",
    "authorize_tool",
    "check_agent_result",
]
