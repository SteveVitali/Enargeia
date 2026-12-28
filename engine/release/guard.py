"""The G4 release guard: an exact, tested, independently approved artifact or nothing (ADR-220 §4;
OPS04 AC2, AC3).

``check_release(decision, phase, now, registries, current)`` answers a ``Verdict``: permitted
only when every G4 ``/release_guard`` clause holds, else denied with every reason found. Unknown
denies: a registry that has no answer, raises or answers out of shape, an unparsed time, an
unavailable current-control witness.

* **Binding.** The proposal is resolved by its exact ID from the registered proposals and its
  digest recomputed (``records.proposal_digest``); the decision must name that digest and the
  proposal's own source contract, test, replay, impact, base and artifact digests, with the
  impact complete. The release artifact is the tested one.
* **Approvals.** The semantic and policy approvals are resolved from the registered approvals by
  the decision's references (a non-empty reference alone is nothing): each of its own kind,
  ``approved`` (a revoked or rejected one denies), valid at ``now``, bound to the exact proposal
  digest, source contract, test, replay and impact manifests and the current control reference
  and epoch, and signed by an active, authenticated signer at its current generation holding the
  approval's permission. The semantic signer is the decision's independent reviewer; neither
  signer, nor the release owner, is the proposal's author (no self-admission). The semantic
  signer, the policy signer and the release owner are three distinct principals
  (``approvals_not_independent``, ADR-222 §1). The release owner is active, authenticated and
  holds ``release.deploy``.
* **Current.** The witness answers exactly ``True`` for the control scope now; policy and
  retention allow the release; the decision's control reference and epoch, the current source
  contract and the accepted test, replay and impact versions are the decision's. Before deploy
  (``PREDEPLOY``) the decision is ``approved`` with no deployed digest and the installed artifact
  is the approved base; after deploy (``POSTDEPLOY``) it is ``deployed``, its actual deployed
  digest is the tested release artifact and the installed artifact is that digest.
* **Time.** ``now`` is an aware instant; the decision and both approvals are valid at it
  (``approved_at <= now < expires_at``); a decision or approval time that is not an aware
  instant denies (``time_invalid``), never raises.

This is the finite design guard over trusted registries the G4 contract names, run at the
fixture layer: it is not deployed-identity verification or signed-evidence proof (G3/G5/I4,
D-OPS04-3). Nothing here deploys.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Protocol

from engine.control import CurrentControl, is_available

from .records import ApprovalEvidence, ReleaseDecision, RepairProposal, proposal_digest

PREDEPLOY: Final = "predeploy"
POSTDEPLOY: Final = "postdeploy"
PHASES: Final = (PREDEPLOY, POSTDEPLOY)
SEMANTIC_APPROVAL: Final = "release.review.semantic"
POLICY_APPROVAL: Final = "release.review.policy"
DEPLOY: Final = "release.deploy"
APPROVAL_PERMISSION: Final = {"semantic": SEMANTIC_APPROVAL, "policy": POLICY_APPROVAL}
_PROPOSAL_STATE: Final = {PREDEPLOY: "approved", POSTDEPLOY: "released"}
_DECISION_STATE: Final = {PREDEPLOY: "approved", POSTDEPLOY: "deployed"}


@dataclass(frozen=True, slots=True)
class Signer:
    """A signer as the identity owner reports it now."""

    signer_id: str
    active: bool
    authenticated: bool
    generation: int
    permissions: frozenset[str]


class Registries(Protocol):
    """The trusted registries the guard resolves from (``None``: no such record)."""

    def proposal(self, proposal_id: str) -> RepairProposal | None: ...

    def approval(self, approval_ref: str) -> ApprovalEvidence | None: ...

    def signer(self, signer_id: str) -> Signer | None: ...


@dataclass(frozen=True, slots=True)
class Current:
    """The current state the release is judged against."""

    control: CurrentControl
    control_scope: str
    control_ref: str
    policy_epoch: int
    policy_allowed: bool
    retention_allowed: bool
    source_contract_digest: str
    test_manifest_digest: str
    replay_manifest_digest: str
    impact_manifest_digest: str
    installed_artifact_digest: str | None
    # The schema-compatibility test reference current for the installed base (G5 Rollback); the
    # repair ledger's rollback needs it to be the decision's (ADR-222 §1). ``None``: unknown.
    schema_compatibility_ref: str | None = None


@dataclass(frozen=True, slots=True)
class Verdict:
    reasons: tuple[str, ...]

    @property
    def permitted(self) -> bool:
        return not self.reasons


class _Unknown(Exception):
    pass


class _Invalid(Exception):
    """A record time that is not an aware instant."""


def _ask[T](lookup: Callable[[str], T | None], key: str, kind: type) -> T | None:
    try:
        answer = lookup(key)
    except Exception:
        raise _Unknown from None
    if answer is not None and type(answer) is not kind:
        raise _Unknown
    return answer


def _aware(moment: object) -> bool:
    return (
        type(moment) is datetime and moment.tzinfo is not None and (moment.utcoffset() is not None)
    )


def _valid_at(start: datetime, end: datetime, now: datetime) -> bool:
    if not (_aware(start) and _aware(end)):
        raise _Invalid
    return start <= now < end


def _signer_reasons(
    registries: Registries, signer_id: str, permission: str, generation: int | None, label: str
) -> list[str]:
    signer = _ask(registries.signer, signer_id, Signer)
    if signer is None:
        return [f"{label}_unknown"]
    if signer.signer_id != signer_id:
        return [f"{label}_unknown"]
    reasons = []
    if signer.active is not True or signer.authenticated is not True:
        reasons.append(f"{label}_inactive")
    if generation is not None and signer.generation != generation:
        reasons.append(f"{label}_generation_stale")
    if permission not in signer.permissions:
        reasons.append(f"{label}_permission")
    return reasons


def _approval_reasons(
    registries: Registries,
    ref: str,
    kind: str,
    decision: ReleaseDecision,
    current: Current,
    now: datetime,
) -> tuple[list[str], ApprovalEvidence | None]:
    approval = _ask(registries.approval, ref, ApprovalEvidence)
    if approval is None:
        return [f"{kind}_approval_unknown"], None
    reasons = []
    if approval.approval_id != ref or approval.kind != kind:
        reasons.append(f"{kind}_approval_unknown")
    if approval.status != "approved":
        reasons.append(f"{kind}_approval_{approval.status}")
    if not _valid_at(approval.approved_at, approval.expires_at, now):
        reasons.append(f"{kind}_approval_expired")
    if (approval.proposal_id, approval.proposal_digest) != (
        decision.proposal_id,
        decision.proposal_digest,
    ):
        reasons.append(f"{kind}_approval_proposal_mismatch")
    if (
        approval.source_contract_digest,
        approval.test_manifest_digest,
        approval.replay_manifest_digest,
        approval.impact_manifest_digest,
    ) != (
        decision.source_contract_digest,
        decision.test_manifest_digest,
        decision.replay_manifest_digest,
        decision.impact_manifest_digest,
    ):
        reasons.append(f"{kind}_approval_binding_mismatch")
    if (approval.current_control_ref, approval.policy_epoch) != (
        current.control_ref,
        current.policy_epoch,
    ):
        reasons.append(f"{kind}_approval_control_stale")
    reasons += _signer_reasons(
        registries, approval.signer_id, APPROVAL_PERMISSION[kind], approval.signer_generation,
        f"{kind}_signer",
    )  # fmt: skip
    return reasons, approval


def _binding_reasons(decision: ReleaseDecision, proposal: RepairProposal, phase: str) -> list[str]:
    reasons = []
    if proposal.proposal_id != decision.proposal_id:
        reasons.append("proposal_unknown")
    if proposal_digest(proposal) != decision.proposal_digest:
        reasons.append("proposal_digest_mismatch")
    if proposal.state != _PROPOSAL_STATE[phase]:
        reasons.append("proposal_state")
    if not proposal.impact_complete or proposal.impact_manifest_digest is None:
        reasons.append("impact_incomplete")
    if proposal.artifact_digest != decision.tested_artifact_digest:
        reasons.append("tested_artifact_mismatch")
    if decision.release_artifact_digest != decision.tested_artifact_digest:
        reasons.append("release_artifact_not_tested")
    if proposal.base_release_digest != decision.approved_base_digest:
        reasons.append("base_mismatch")
    if proposal.source_contract_digest != decision.source_contract_digest:
        reasons.append("source_contract_mismatch")
    if proposal.test_manifest_digest != decision.test_manifest_digest:
        reasons.append("test_manifest_mismatch")
    if proposal.replay_manifest_digest != decision.replay_manifest_digest:
        reasons.append("replay_manifest_mismatch")
    if proposal.impact_manifest_digest != decision.impact_manifest_digest:
        reasons.append("impact_manifest_mismatch")
    return reasons


def _current_reasons(
    decision: ReleaseDecision, current: Current, phase: str, now: datetime
) -> list[str]:
    reasons = []
    if not is_available(current.control, current.control_scope, now):
        reasons.append("control_unavailable")
    if current.policy_allowed is not True:
        reasons.append("policy_denied")
    if current.retention_allowed is not True:
        reasons.append("retention_denied")
    if (decision.current_control_ref, decision.current_policy_epoch) != (
        current.control_ref,
        current.policy_epoch,
    ):
        reasons.append("control_stale")
    if current.source_contract_digest != decision.source_contract_digest:
        reasons.append("source_contract_changed")
    if current.test_manifest_digest != decision.test_manifest_digest:
        reasons.append("test_manifest_changed")
    if current.replay_manifest_digest != decision.replay_manifest_digest:
        reasons.append("replay_manifest_changed")
    if current.impact_manifest_digest != decision.impact_manifest_digest:
        reasons.append("impact_manifest_changed")
    if decision.state != _DECISION_STATE[phase]:
        reasons.append("decision_state")
    deployed = decision.actual_deployed_artifact_digest
    if phase == PREDEPLOY:
        if deployed is not None:
            reasons.append("deployed_digest_before_deploy")
        if current.installed_artifact_digest != decision.approved_base_digest:
            reasons.append("installed_base_changed")
    else:
        if deployed != decision.release_artifact_digest or deployed != (
            decision.tested_artifact_digest
        ):
            reasons.append("deployed_artifact_mismatch")
        if current.installed_artifact_digest is None or (
            current.installed_artifact_digest != deployed
        ):
            reasons.append("installed_artifact_mismatch")
    return reasons


def check_release(
    decision: ReleaseDecision,
    phase: str,
    now: datetime,
    registries: Registries,
    current: Current,
) -> Verdict:
    """The verdict of the G4 release guard (module docstring)."""
    if phase not in PHASES:
        return Verdict(("phase_unknown",))
    if not _aware(now):
        return Verdict(("time_invalid",))
    reasons: list[str] = []
    try:
        proposal = _ask(registries.proposal, decision.proposal_id, RepairProposal)
        if proposal is None:
            reasons.append("proposal_unknown")
        else:
            reasons += _binding_reasons(decision, proposal, phase)
        if not _valid_at(decision.approved_at, decision.expires_at, now):
            reasons.append("decision_expired")
        semantic_reasons, semantic = _approval_reasons(
            registries, decision.semantic_approval_ref, "semantic", decision, current, now
        )
        policy_reasons, policy = _approval_reasons(
            registries, decision.policy_approval_ref, "policy", decision, current, now
        )
        reasons += semantic_reasons + policy_reasons
        author = None if proposal is None else proposal.author_id
        if semantic is not None and semantic.signer_id != decision.independent_reviewer_id:
            reasons.append("reviewer_not_semantic_signer")
        signers = {decision.independent_reviewer_id, decision.release_owner_id}
        signers |= {a.signer_id for a in (semantic, policy) if a is not None}
        if author is None or author in signers:
            reasons.append("self_admission")
        if (
            semantic is not None
            and policy is not None
            and len({semantic.signer_id, policy.signer_id, decision.release_owner_id}) != 3
        ):
            reasons.append("approvals_not_independent")
        reasons += _signer_reasons(
            registries, decision.release_owner_id, DEPLOY, None, "release_owner"
        )
    except _Unknown:
        reasons.append("registry_unknown")
    except _Invalid:
        return Verdict(("time_invalid",))
    reasons += _current_reasons(decision, current, phase, now)
    return Verdict(tuple(dict.fromkeys(reasons)))


__all__ = [
    "APPROVAL_PERMISSION",
    "DEPLOY",
    "PHASES",
    "POLICY_APPROVAL",
    "POSTDEPLOY",
    "PREDEPLOY",
    "SEMANTIC_APPROVAL",
    "Current",
    "Registries",
    "Signer",
    "Verdict",
    "check_release",
]
