"""The bounded G4 repair protocol: nine ordered steps, each by its appointed owner, ending only in
a guarded release or a recorded recovery (ADR-220 §5; OPS04 AC2).

``REPAIR_STEPS`` is G4 ``/repair_steps`` exactly. ``RepairLedger`` records one repair's steps,
append-only and in order:

* the next step is the first not yet passed; a failed step may be recorded again (a new attempt),
  every later one waits (``step_out_of_order``); step times strictly increase
  (``step_time_not_after``; an instant that is not aware is ``time_invalid``);
* the actor holds the step's owner role by the caller's ``Appointments`` (exactly ``True``; never
  inferred from a name, ``owner_not_appointed``);
* ``propose`` binds one ``RepairProposal`` by its G4 digest, authored by the actor, in state
  ``proposed``; a proposal already bound by any repair of this ledger is refused
  (``proposal_reused``);
* the proposal's author never records ``regression``, ``sandbox_replay`` or
  ``semantic_policy_impact`` on its own proposal (G4 independence, ``self_review``);
* ``regression`` records test results against the bound proposal's test manifest: the caller
  gives the manifest's test IDs (``manifest``), whose ``regression_manifest_digest`` must be the
  proposal's ``test_manifest_digest`` (``test_manifest_required``, ``test_manifest_invalid``,
  ``test_manifest_mismatch``); every manifest test runs (``test_not_run``) and no result outside
  it counts (``test_outside_manifest``). Every result recorded before for the proposal stays
  recorded (a dropped failing result is ``failing_result_dropped``), and the step passes only
  when every result passes. A failing test binds by its test ID for good (ADR-224 §2): every
  later regression of the same proposal lineage, whatever its artifact, must have that ID in its
  manifest and run it (``failing_result_dropped``; a renamed or split test never satisfies it).
  The lineage of a proposal is its repair and every proposal of the ledger with the same
  ``base_release_digest``; the artifact the test failed against stays bound ledger-wide too.
  Against an artifact it failed on, the test may never pass (``failing_result_flipped``); it
  passes only by that same test ID run passing against another artifact digest, so after a
  failed regression the repair may restart at ``propose``;
* ``release_authorization`` is recorded by the decision's ``release_owner_id`` (``actor_not_release
  _owner``), never by the proposal's author or an agent (``self_admission``, ``agent_authority``),
  names the deployer (``deployer_id``: appointed G5 deployer, not the author, the release owner or
  an agent) and needs ``check_release`` permitted before deploy for a decision of the bound
  proposal digest; the authorized decision is bound by its ``decision_digest``. A decision ID is
  authorized at most once in the ledger (``decision_spent``);
* ``deploy_observe`` is recorded by the deployer the authorization named
  (``deployer_not_named``) and observes exactly the authorized decision: its ``decision_digest``
  equal (only state and deployed digest may differ, else ``decision_not_authorized``), so its
  expiry, plans, owner and compatibility reference are the authorized ones; it needs
  ``check_release`` permitted after deploy;
* a deploy observation that the guard denies moves the repair to recovery. Rolled back needs the
  observed installed artifact to be the decision's rollback artifact, which is the approved base,
  the current-control witness available now and the current schema-compatibility reference the
  decision's (G5 Rollback, G4-JOB-24; ``rollback_control_unavailable``,
  ``rollback_schema_incompatible``). Otherwise a declared forward-repair plan makes it forward
  repair required. With neither, the denied observation is recorded first, with
  ``recovery_unplanned`` among its reasons, the repair is ``recovery_blocked`` and the call raises
  ``recovery_unplanned``; a later pass never erases that record. The decision is spent in every
  case: a repair in recovery restarts at ``propose`` with a new proposal.

In process, fixture layer: no step deploys, merges or admits anything, and an agent result is
never acceptance (``records.decode_agent_result``). Appointments of real owners and the staged
proposal-to-release rehearsal are gated legs (D-OPS04-3, D-OPS04-6); the rollback's runtime
proof (the installed artifact and the schema test observed on a real deployment) is D-OPS04-10.
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from typing import Any, Final, Protocol

from engine.codec import encode
from engine.control import is_available

from .guard import POSTDEPLOY, PREDEPLOY, Current, Registries, check_release
from .records import (
    AgentResult,
    AgentTask,
    RecordError,
    ReleaseDecision,
    RepairProposal,
    proposal_digest,
)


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
DEPLOYER_ROLE: Final = "G5 deployer"
_INDEPENDENT_STEPS: Final = frozenset({"regression", "sandbox_replay", "semantic_policy_impact"})
_RECOVERY_STATES: Final = frozenset({"rolled_back", "forward_repair_required", "recovery_blocked"})


DECISION_LIFECYCLE_FIELDS: Final = ("state", "actual_deployed_artifact_digest")


def decision_digest(decision: ReleaseDecision) -> str:
    """The binding digest of a release decision (ADR-222 §1): SHA-256 of the codec bytes of
    every ``ReleaseDecision`` member except its lifecycle (``DECISION_LIFECYCLE_FIELDS``),
    instants as their UTC ISO text. Two decisions with one digest differ at most in state and
    deployed digest: a re-dated, re-planned or re-owned copy has another digest. The repair
    ledger's own binding, not a G4 contract preimage."""
    subject: dict[str, Any] = {}
    for member in fields(decision):
        name = member.name
        if name in DECISION_LIFECYCLE_FIELDS:
            continue
        value = getattr(decision, name)
        if type(value) is datetime:
            if value.tzinfo is None or value.utcoffset() is None:
                raise RecordError(f"/{name}", "instant")
            value = value.astimezone(UTC).isoformat()
        subject[name] = value
    return hashlib.sha256(encode(subject)).hexdigest()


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
    failed: set[str] = field(default_factory=set)  # every test ID that failed in this repair
    decision: ReleaseDecision | None = None
    deployer_id: str | None = None
    state: str = "open"  # open | rolled_back | forward_repair_required | recovery_blocked | closed


@dataclass(frozen=True, slots=True)
class RepairView:
    repair_id: str
    state: str
    records: tuple[StepRecord, ...]
    proposal_digest: str | None
    tests: tuple[RegressionResult, ...]
    deployer_id: str | None = None


def _holds(appointments: Appointments, actor: str, role: str) -> bool:
    try:
        return appointments.holds(actor, role) is True
    except Exception:
        return False


def regression_manifest_digest(test_ids: tuple[str, ...] | frozenset[str]) -> str:
    """The digest of a regression test manifest (ADR-224 §2): SHA-256 of the codec bytes of its
    test IDs, sorted. A proposal's ``test_manifest_digest`` names its manifest by this digest."""
    return hashlib.sha256(encode(sorted(test_ids))).hexdigest()


def _manifest_ids(manifest: tuple[str, ...] | None) -> frozenset[str]:
    if manifest is None or type(manifest) is not tuple or not manifest:
        raise RepairRefused("test_manifest_required")
    if any(type(t) is not str or not t for t in manifest) or len(set(manifest)) != len(manifest):
        raise RepairRefused("test_manifest_invalid")
    return frozenset(manifest)


class RepairLedger:
    def __init__(self, appointments: Appointments, registries: Registries) -> None:
        self.appointments = appointments
        self.registries = registries
        self._lock = threading.Lock()
        self._repairs: dict[str, _Repair] = {}
        # Ledger-wide (ADR-222 §1): proposal digests bound, decision IDs authorized or spent,
        # each artifact's failing test IDs and each base release's failing test IDs (the
        # lineage binding, ADR-224 §2).
        self._bound: set[str] = set()
        self._spent: set[str] = set()
        self._failing: dict[str, set[str]] = {}
        self._lineage: dict[str, set[str]] = {}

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
        return RepairView(
            repair.repair_id, repair.state, tuple(repair.records), bound, tests, repair.deployer_id
        )

    @staticmethod
    def _next(repair: _Repair) -> str:
        """The first step not yet passed since the last ``propose`` restart."""
        passed: set[str] = set()
        for record in repair.records:
            if record.step == "propose" and record.passed:
                passed = {s for s in passed if _ORDER[s].order < _ORDER["propose"].order}
            if record.passed:
                passed.add(record.step)
        if repair.state in _RECOVERY_STATES:
            return "propose"
        for step in REPAIR_STEPS:
            if step.step not in passed:
                return step.step
        return ""

    def _allowed(self, repair: _Repair) -> frozenset[str]:
        """The steps that may be recorded now: the next one, and ``propose`` again while the
        bound artifact has a failing result (a pass needs a new artifact version)."""
        following = self._next(repair)
        if (
            following == "regression"
            and repair.proposals
            and self._failing.get(repair.proposals[-1].artifact_digest)
        ):
            return frozenset({following, "propose"})
        return frozenset({following})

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
        manifest: tuple[str, ...] | None = None,
        decision: ReleaseDecision | None = None,
        current: Current | None = None,
        deployer_id: str | None = None,
    ) -> RepairView:
        with self._lock:
            repair = self._get(repair_id)
            if repair.state == "closed":
                raise RepairRefused("repair_closed")
            if step not in _ORDER or step not in self._allowed(repair):
                raise RepairRefused("step_out_of_order")
            if type(now) is not datetime or now.tzinfo is None or now.utcoffset() is None:
                raise RepairRefused("time_invalid")
            if repair.records and not now > repair.records[-1].at:
                raise RepairRefused("step_time_not_after")
            if not evidence_ref:
                raise RepairRefused("evidence_required")
            if not _holds(self.appointments, actor_id, _ORDER[step].owner):
                raise RepairRefused("owner_not_appointed")
            passed, reasons, blocked = self._step(
                repair, step, actor_id, proposal, tests, manifest, decision, current, now,
                deployer_id,
            )  # fmt: skip
            repair.records.append(StepRecord(step, actor_id, now, passed, evidence_ref, reasons))
            if step == "reconcile_close" and passed:
                repair.state = "closed"
            if blocked:
                raise RepairRefused("recovery_unplanned")
            return self._view(repair)

    def _step(
        self,
        repair: _Repair,
        step: str,
        actor_id: str,
        proposal: RepairProposal | None,
        tests: tuple[RegressionResult, ...],
        manifest: tuple[str, ...] | None,
        decision: ReleaseDecision | None,
        current: Current | None,
        now: datetime,
        deployer_id: str | None,
    ) -> tuple[bool, tuple[str, ...], bool]:
        """(passed, reasons, recovery blocked) of one step; refusals raise before any change."""
        if step == "propose":
            if proposal is None or proposal.state != "proposed":
                raise RepairRefused("proposal_required")
            if proposal.author_id != actor_id:
                raise RepairRefused("proposal_author_mismatch")
            digest = proposal_digest(proposal)
            if digest in self._bound:
                raise RepairRefused("proposal_reused")
            self._bound.add(digest)
            repair.proposals.append(proposal)
            repair.tests = {}
            repair.state = "open"
            return True, (), False
        if not repair.proposals:
            return True, (), False  # detect_contain and scope_diagnosis precede any proposal
        bound = repair.proposals[-1]
        if step in _INDEPENDENT_STEPS and actor_id == bound.author_id:
            raise RepairRefused("self_review")
        if step == "regression":
            return (*self._regression(repair, bound, tests, manifest), False)
        if step == "semantic_policy_impact" and not bound.impact_complete:
            return False, ("impact_incomplete",), False
        if step in ("release_authorization", "deploy_observe"):
            return self._release(repair, bound, step, actor_id, decision, current, now, deployer_id)
        return True, (), False

    def _regression(
        self,
        repair: _Repair,
        bound: RepairProposal,
        tests: tuple[RegressionResult, ...],
        manifest: tuple[str, ...] | None,
    ) -> tuple[bool, tuple[str, ...]]:
        if not tests:
            raise RepairRefused("tests_required")
        given = {t.test_id: t.passed for t in tests}
        if len(given) != len(tests):
            raise RepairRefused("test_repeated")
        listed = _manifest_ids(manifest)
        if regression_manifest_digest(listed) != bound.test_manifest_digest:
            raise RepairRefused("test_manifest_mismatch")
        dropped = [t for t in repair.tests if t not in given]
        if dropped:
            failing_dropped = any(not repair.tests[t] for t in dropped)
            raise RepairRefused("failing_result_dropped" if failing_dropped else "result_dropped")
        # A failing test binds by its ID (ADR-224 §2): every later regression of its lineage (the
        # repair, the base release) and of its artifact lists it in the manifest and runs it.
        binding = (
            repair.failed
            | self._lineage.get(bound.base_release_digest, set())
            | self._failing.get(bound.artifact_digest, set())
        )
        if binding - listed or binding - given.keys():
            raise RepairRefused("failing_result_dropped")
        # Against an artifact it failed on, a test never passes (ADR-223 §3).
        if any(given[t] for t in self._failing.get(bound.artifact_digest, set())):
            raise RepairRefused("failing_result_flipped")
        if given.keys() - listed:
            raise RepairRefused("test_outside_manifest")
        if listed - given.keys():
            raise RepairRefused("test_not_run")
        repair.tests = given
        failing = tuple(sorted(t for t, ok in given.items() if not ok))
        if failing:
            self._failing.setdefault(bound.artifact_digest, set()).update(failing)
            self._lineage.setdefault(bound.base_release_digest, set()).update(failing)
            repair.failed.update(failing)
        return not failing, tuple(f"failing:{t}" for t in failing)

    def _release(
        self,
        repair: _Repair,
        bound: RepairProposal,
        step: str,
        actor_id: str,
        decision: ReleaseDecision | None,
        current: Current | None,
        now: datetime,
        deployer_id: str | None,
    ) -> tuple[bool, tuple[str, ...], bool]:
        if actor_id == bound.author_id:
            raise RepairRefused("self_admission")
        if _holds(self.appointments, actor_id, AGENT_ROLE):
            raise RepairRefused("agent_authority")
        if decision is None or current is None:
            raise RepairRefused("decision_required")
        if step == "release_authorization" and decision.decision_id in self._spent:
            raise RepairRefused("decision_spent")
        if decision.proposal_digest != proposal_digest(bound):
            raise RepairRefused("decision_of_another_proposal")
        if step == "release_authorization":
            if actor_id != decision.release_owner_id:
                raise RepairRefused("actor_not_release_owner")
            if (
                deployer_id is None
                or deployer_id in (bound.author_id, decision.release_owner_id)
                or not _holds(self.appointments, deployer_id, DEPLOYER_ROLE)
                or _holds(self.appointments, deployer_id, AGENT_ROLE)
            ):
                raise RepairRefused("deployer_required")
            verdict = check_release(decision, PREDEPLOY, now, self.registries, current)
            if verdict.permitted:
                self._spent.add(decision.decision_id)
                repair.decision = decision
                repair.deployer_id = deployer_id
            return verdict.permitted, verdict.reasons, False
        authorized = repair.decision
        if authorized is None or decision_digest(authorized) != decision_digest(decision):
            raise RepairRefused("decision_not_authorized")
        if actor_id != repair.deployer_id:
            raise RepairRefused("deployer_not_named")
        verdict = check_release(decision, POSTDEPLOY, now, self.registries, current)
        if verdict.permitted:
            return True, (), False
        extra = self._recover(repair, decision, current, now)
        return False, (*verdict.reasons, *extra), repair.state == "recovery_blocked"

    @staticmethod
    def _recover(
        repair: _Repair, decision: ReleaseDecision, current: Current, now: datetime
    ) -> tuple[str, ...]:
        """A denied deploy observation: roll back to the approved base (with current control and
        the decision's schema compatibility) or require the declared forward repair, else block;
        the decision is spent either way. Returns the recovery's own reasons."""
        installed = current.installed_artifact_digest
        rollback = decision.rollback_artifact_digest
        reasons: list[str] = []
        if rollback is not None and rollback == decision.approved_base_digest == installed:
            if not is_available(current.control, current.control_scope, now):
                reasons.append("rollback_control_unavailable")
            if current.schema_compatibility_ref != decision.schema_compatibility_ref:
                reasons.append("rollback_schema_incompatible")
            if not reasons:
                repair.state = "rolled_back"
        if repair.state != "rolled_back":
            if decision.forward_repair_plan_ref is not None:
                repair.state = "forward_repair_required"
            else:
                repair.state = "recovery_blocked"
                reasons.append("recovery_unplanned")
        repair.decision = None
        repair.deployer_id = None
        return tuple(reasons)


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
    "DECISION_LIFECYCLE_FIELDS",
    "DEPLOYER_ROLE",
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
    "decision_digest",
    "regression_manifest_digest",
]
