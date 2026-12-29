"""Builders of the release-guard and repair-protocol tests: one consistent world (a proposal, its
two independent approvals, a release decision and the current state), every piece replaceable.

``ReleaseWorld`` is a set of trusted fixture registries (``Registries``): proposals by ID,
approvals by reference, signers by ID. ``World.decision(...)``/``.current(...)`` build the
approved predeploy decision and its matching current state; ``deployed(...)`` the postdeploy
pair. Digests are fixed hex strings named by what they stand for.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.release import (
    Current,
    ReleaseDecision,
    RepairProposal,
    Signer,
    decode_approval,
    decode_decision,
    decode_proposal,
    proposal_digest,
)
from engine.release.guard import DEPLOY, POLICY_APPROVAL, SEMANTIC_APPROVAL
from engine.release.records import ApprovalEvidence
from engine.release.repair import RegressionResult, regression_manifest_digest

T0 = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def hexdigest(name: str) -> str:
    return (name.encode().hex() * 64)[:64]


BASE = hexdigest("base")
ARTIFACT = hexdigest("artifact")
OTHER = hexdigest("other-artifact")
SOURCE = hexdigest("source")
# The regression test manifests (ADR-224 §2): a proposal names its manifest by digest.
MANIFEST = ("t1",)
MANIFEST2 = ("t1", "t2")
TESTS = regression_manifest_digest(MANIFEST)
TESTS2 = regression_manifest_digest(MANIFEST2)
REPLAY = hexdigest("replay")
IMPACT = hexdigest("impact")
AUTHOR, REVIEWER, POLICY, OWNER = "author", "reviewer", "policy-signer", "release-owner"


class AlwaysAvailable:
    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


def proposal_body(**changes: Any) -> dict[str, Any]:
    body = {
        "proposal_id": "proposal-1",
        "task_id": None,
        "base_release_digest": BASE,
        "artifact_digest": ARTIFACT,
        "source_contract_digest": SOURCE,
        "test_manifest_digest": TESTS,
        "replay_manifest_digest": REPLAY,
        "impact_manifest_digest": IMPACT,
        "classification": "semantic",
        "semantic_evidence_ref": "evidence-1",
        "impact_complete": True,
        "failing_results_preserved": True,
        "state": "approved",
        "author_id": AUTHOR,
    }
    return body | changes


def wire_time(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def approval_body(kind: str, proposal: RepairProposal, **changes: Any) -> dict[str, Any]:
    body = {
        "approval_id": f"{kind}-approval",
        "kind": kind,
        "proposal_id": proposal.proposal_id,
        "proposal_digest": proposal_digest(proposal),
        "source_contract_digest": SOURCE,
        "test_manifest_digest": TESTS,
        "replay_manifest_digest": REPLAY,
        "impact_manifest_digest": IMPACT,
        "current_control_ref": "control-7",
        "policy_epoch": 5,
        "signer_id": REVIEWER if kind == "semantic" else POLICY,
        "signer_generation": 3,
        "status": "approved",
        "approved_at": wire_time(T0 - timedelta(hours=1)),
        "expires_at": wire_time(T0 + timedelta(days=1)),
        "evidence_ref": f"{kind}-evidence",
    }
    return body | changes


def decision_body(proposal: RepairProposal, **changes: Any) -> dict[str, Any]:
    body = {
        "decision_id": "decision-1",
        "proposal_id": proposal.proposal_id,
        "proposal_digest": proposal_digest(proposal),
        "tested_artifact_digest": ARTIFACT,
        "release_artifact_digest": ARTIFACT,
        "approved_base_digest": BASE,
        "test_manifest_digest": TESTS,
        "replay_manifest_digest": REPLAY,
        "impact_manifest_digest": IMPACT,
        "semantic_approval_ref": "semantic-approval",
        "policy_approval_ref": "policy-approval",
        "independent_reviewer_id": REVIEWER,
        "release_owner_id": OWNER,
        "current_control_ref": "control-7",
        "current_policy_epoch": 5,
        "schema_compatibility_ref": "compatibility-1",
        "rollback_artifact_digest": BASE,
        "forward_repair_plan_ref": None,
        "approved_at": wire_time(T0 - timedelta(minutes=30)),
        "expires_at": wire_time(T0 + timedelta(hours=6)),
        "state": "approved",
        "actual_deployed_artifact_digest": None,
        "source_contract_digest": SOURCE,
    }
    return body | changes


def signer(signer_id: str, *permissions: str, **changes: Any) -> Signer:
    return replace(Signer(signer_id, True, True, 3, frozenset(permissions)), **changes)


@dataclass
class ReleaseWorld:
    proposals: dict[str, Any] = field(default_factory=dict)
    approvals: dict[str, Any] = field(default_factory=dict)
    signers: dict[str, Any] = field(default_factory=dict)
    raising: bool = False

    def __post_init__(self) -> None:
        self.put_proposal(decode_proposal(proposal_body()))
        for who, permission in (
            (REVIEWER, SEMANTIC_APPROVAL),
            (POLICY, POLICY_APPROVAL),
            (OWNER, DEPLOY),
        ):
            self.signers[who] = signer(who, permission)
        # The author holds every permission, so only independence can refuse a self-approval.
        self.signers[AUTHOR] = signer(AUTHOR, SEMANTIC_APPROVAL, POLICY_APPROVAL, DEPLOY)

    @property
    def proposal_record(self) -> RepairProposal:
        found: RepairProposal = self.proposals["proposal-1"]
        return found

    def put_proposal(self, proposal: RepairProposal) -> None:
        self.proposals[proposal.proposal_id] = proposal
        for kind in ("semantic", "policy"):
            approval = decode_approval(approval_body(kind, proposal))
            self.approvals[approval.approval_id] = approval

    def put_approval(self, kind: str, **changes: Any) -> ApprovalEvidence:
        approval = decode_approval(approval_body(kind, self.proposal_record, **changes))
        self.approvals[f"{kind}-approval"] = approval
        return approval

    # --- the Registries protocol --------------------------------------------------------------

    def proposal(self, proposal_id: str) -> Any:
        if self.raising:
            raise TimeoutError
        return self.proposals.get(proposal_id)

    def approval(self, approval_ref: str) -> Any:
        return self.approvals.get(approval_ref)

    def signer(self, signer_id: str) -> Any:
        return self.signers.get(signer_id)

    # --- decisions ------------------------------------------------------------------------------

    def decision(self, **changes: Any) -> ReleaseDecision:
        return decode_decision(decision_body(self.proposal_record, **changes))

    def deployed(self, digest: str = ARTIFACT, **changes: Any) -> ReleaseDecision:
        return self.decision(state="deployed", actual_deployed_artifact_digest=digest, **changes)


def current(**changes: Any) -> Current:
    base = Current(
        control=AlwaysAvailable(),
        control_scope="scope-1",
        control_ref="control-7",
        policy_epoch=5,
        policy_allowed=True,
        retention_allowed=True,
        source_contract_digest=SOURCE,
        test_manifest_digest=TESTS,
        replay_manifest_digest=REPLAY,
        impact_manifest_digest=IMPACT,
        installed_artifact_digest=BASE,
        schema_compatibility_ref="compatibility-1",
    )
    return replace(base, **changes)


def task_body(**changes):
    body = {
        "task_id": "task-1", "role": "adapter_engineer", "owner_id": "engineer",
        "instruction_ref": "instruction-1", "instruction_digest": hexdigest("instruction"),
        "input_manifest_ref": "inputs-1", "input_manifest_digest": hexdigest("inputs"),
        "allowed_locator_refs": ["locator-1", "locator-2"], "source_contract_refs": [],
        "output_schema_ref": "schema-1", "acceptance_manifest_ref": "acceptance-1",
        "holdout_manifest_ref": "holdout-1", "allowed_tools": ["read_supplied"],
        "allowed_paths": [], "network_plan_ref": None, "processor_use_ref": None,
        "credential_lease_ref": None, "budget_ledger_id": "ledger-1", "limits": {},
        "production_authority": False, "dispatch_state": "running",
    }  # fmt: skip
    return body | changes


def result_body(**changes):
    body = {
        "task_id": "task-1", "outcome": "proposed", "support_locators": ["locator-1"],
        "contrary_locators": [], "patch_digest": hexdigest("patch"),
        "fixture_manifest_digest": None, "unresolved": [], "actual_model_ref": None,
        "tool_versions": [], "usage_ledger_id": "ledger-1", "accepted_by": None,
    }  # fmt: skip
    return body | changes


# --- the repair protocol ----------------------------------------------------------------------

ROLES = {
    "incident": "G5 incident owner",
    "coordinator": "H5 coordinator",
    AUTHOR: "G4 engineer",
    "tester": "I2 test owner",
    "replayer": "F2 replay owner",
    "semantic": "F4 semantic owner",
    OWNER: "G5 release owner",
    "deployer": "G5 deployer",
}


class Appointed:
    def __init__(self, extra: dict[str, set[str]] | None = None) -> None:
        self.roles = {who: {role} for who, role in ROLES.items()}
        for who, roles in (extra or {}).items():
            self.roles.setdefault(who, set()).update(roles)

    def holds(self, principal_id: str, role: str) -> bool:
        return role in self.roles.get(principal_id, set())


class BookClock:
    """The operational book's injected clock (ADR-223 §7): it starts a day after ``T0`` and moves
    on ``step`` at every reading (``step`` zero: a clock that stands still); ``set`` moves it."""

    def __init__(self, start: datetime | None = None, step: timedelta = timedelta(seconds=1)):
        self.now = start or T0 + timedelta(days=1)
        self.step = step

    def __call__(self) -> datetime:
        self.now += self.step
        return self.now

    def set(self, moment: datetime) -> None:
        self.now = moment


def proposed(**changes):
    return decode_proposal(proposal_body(state="proposed", **changes))


def at(ledger, repair_id="repair-1"):
    """The next step time: one second after the repair's last record (step times strictly
    increase, ADR-222 §1)."""
    return T0 + timedelta(seconds=len(ledger.view(repair_id).records) + 1)


def step(ledger, name, actor, *, repair_id="repair-1", **kw):
    """Record one step at the next time; a regression runs ``MANIFEST`` unless it names its
    own ``manifest``."""
    if name == "release_authorization":
        kw.setdefault("deployer_id", "deployer")
    if name == "regression":
        kw.setdefault("manifest", MANIFEST)
    return ledger.record(repair_id, name, actor, f"evidence:{name}", at(ledger, repair_id), **kw)


def through_impact(ledger, proposal=None):
    step(ledger, "detect_contain", "incident")
    step(ledger, "scope_diagnosis", "coordinator")
    step(ledger, "propose", AUTHOR, proposal=proposal or proposed())
    step(ledger, "regression", "tester", tests=(RegressionResult("t1", True),))
    step(ledger, "sandbox_replay", "replayer")
    step(ledger, "semantic_policy_impact", "semantic")


def released(world):
    world.put_proposal(decode_proposal(proposal_body(state="released")))


def authorized(world, ledger):
    through_impact(ledger)
    step(ledger, "release_authorization", OWNER, decision=world.decision(), current=current())
    released(world)


__all__ = [
    "ARTIFACT",
    "AUTHOR",
    "BASE",
    "IMPACT",
    "MANIFEST",
    "MANIFEST2",
    "OTHER",
    "OWNER",
    "POLICY",
    "REPLAY",
    "REVIEWER",
    "ROLES",
    "SOURCE",
    "T0",
    "TESTS",
    "TESTS2",
    "AlwaysAvailable",
    "Appointed",
    "BookClock",
    "ReleaseWorld",
    "approval_body",
    "at",
    "authorized",
    "current",
    "decision_body",
    "hexdigest",
    "proposal_body",
    "proposed",
    "released",
    "result_body",
    "signer",
    "step",
    "task_body",
    "through_impact",
    "wire_time",
]
