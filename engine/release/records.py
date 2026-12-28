"""The closed G4 repair and release records and the G4 proposal digest (ADR-220 §3).

``decode_proposal``, ``decode_approval``, ``decode_decision``, ``decode_agent_task`` and
``decode_agent_result`` read the closed G4 ``RepairProposal``, ``ApprovalEvidence``,
``ReleaseDecision``, ``AgentTask`` and ``AgentResult`` shapes (G4 P01_contract
``/design_schema``; the G4 contract is not in the schema registry, so each decoder checks the
exact members, types, patterns, enums, constants and the state-dependent ``allOf`` rules
itself) and refuse anything else with ``RecordError``. Each record is an immutable value.

``proposal_digest`` is the G4 ``/release_guard`` serialization: SHA-256 of the UTF-8 JSON of
exactly the thirteen ``PROPOSAL_DIGEST_FIELDS`` (lifecycle ``state`` excluded), sorted keys,
compact separators, ``ensure_ascii=True``. It is G4's own contract preimage, not an engine
digest profile (the codec spells it differently; reviewed in the codec guard's allowlist).

``parse_instant`` is the G4 time guard: a timezone-aware ISO 8601/RFC 3339 instant; a naive,
date-only or malformed value is refused, and instants compare as instants, never as strings.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, fields
from datetime import UTC, datetime
from typing import Any, Final

PROPOSAL_DIGEST_FIELDS: Final = (
    "proposal_id", "author_id", "task_id", "base_release_digest", "artifact_digest",
    "source_contract_digest", "test_manifest_digest", "replay_manifest_digest",
    "impact_manifest_digest", "classification", "semantic_evidence_ref", "impact_complete",
    "failing_results_preserved",
)  # fmt: skip
PROPOSAL_STATES: Final = (
    "proposed", "tested", "replayed", "impact_reviewed", "rejected", "approved", "released",
    "rolled_back",
)  # fmt: skip
CLASSIFICATIONS: Final = ("representation_only", "semantic", "policy", "security", "runtime")
DECISION_STATES: Final = (
    "approved", "invalidated", "deployed", "rolled_back", "forward_repair_required",
)  # fmt: skip
APPROVAL_KINDS: Final = ("semantic", "policy")
APPROVAL_STATUSES: Final = ("approved", "revoked", "rejected")
AGENT_ROLES: Final = (
    "discovery", "adapter_engineer", "schema_analyst", "resolution_assistant",
    "quality_investigator", "maintenance", "documentation_support",
)  # fmt: skip
AGENT_TOOLS: Final = (
    "read_supplied", "write_sandbox_patch", "run_offline_tests", "read_admitted_document",
)  # fmt: skip
AGENT_OUTCOMES: Final = ("proposed", "insufficient_evidence", "blocked", "failed")
DISPATCH_STATES: Final = ("draft", "authorized", "running", "finished", "stopped")
_DIGEST: Final = re.compile(r"[a-f0-9]{64}")
_INSTANT: Final = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?"
    r"([Zz]|[+-][0-9]{2}:[0-9]{2})"
)
_REPLAYED_ON: Final = frozenset(
    {"replayed", "impact_reviewed", "approved", "released", "rolled_back"}
)
_IMPACT_ON: Final = frozenset({"impact_reviewed", "approved", "released", "rolled_back"})
_DEPLOYED_ON: Final = frozenset({"deployed", "rolled_back", "forward_repair_required"})


class RecordError(ValueError):
    """A record outside its closed G4 shape; ``pointer`` names the first departure."""

    def __init__(self, pointer: str, code: str) -> None:
        super().__init__(f"{pointer}: {code}")
        self.pointer, self.code = pointer, code


def parse_instant(value: object, pointer: str = "") -> datetime:
    """A timezone-aware instant from RFC 3339 text (module docstring)."""
    if type(value) is not str or not _INSTANT.fullmatch(value):
        raise RecordError(pointer, "instant")
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise RecordError(pointer, "instant") from None
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise RecordError(pointer, "instant")  # unreachable with the pattern; kept closed
    return moment


class _Fields:
    def __init__(self, value: object, members: tuple[str, ...], where: str) -> None:
        if type(value) is not dict:
            raise RecordError(where, "type")
        extra = sorted(set(value) - set(members))
        if extra:
            raise RecordError(f"{where}/{extra[0]}", "unexpected")
        missing = [m for m in members if m not in value]
        if missing:
            raise RecordError(f"{where}/{missing[0]}", "required")
        self.value: Mapping[str, Any] = value
        self.where = where

    def at(self, name: str) -> str:
        return f"{self.where}/{name}"

    def text(self, name: str, *, nullable: bool = False) -> Any:
        value = self.value[name]
        if value is None and nullable:
            return None
        if type(value) is not str or not 1 <= len(value) <= 256:
            raise RecordError(self.at(name), "text")
        return value

    def digest(self, name: str, *, nullable: bool = False) -> Any:
        value = self.value[name]
        if value is None and nullable:
            return None
        if type(value) is not str or not _DIGEST.fullmatch(value):
            raise RecordError(self.at(name), "digest")
        return value

    def enum(self, name: str, allowed: tuple[str, ...]) -> str:
        value = self.value[name]
        if type(value) is not str or value not in allowed:
            raise RecordError(self.at(name), "enum")
        return value

    def boolean(self, name: str) -> bool:
        value = self.value[name]
        if type(value) is not bool:
            raise RecordError(self.at(name), "boolean")
        return value

    def const(self, name: str, constant: object) -> None:
        value = self.value[name]
        if type(value) is not type(constant) or value != constant:
            raise RecordError(self.at(name), "const")

    def integer(self, name: str) -> int:
        value = self.value[name]
        if type(value) is not int or value < 0:
            raise RecordError(self.at(name), "integer")
        return value

    def texts(
        self, name: str, maximum: int, allowed: tuple[str, ...] | None = None
    ) -> tuple[str, ...]:
        value = self.value[name]
        if type(value) is not list or len(value) > maximum:
            raise RecordError(self.at(name), "array")
        for index, item in enumerate(value):
            if type(item) is not str or not 1 <= len(item) <= 256:
                raise RecordError(f"{self.at(name)}/{index}", "text")
            if allowed is not None and item not in allowed:
                raise RecordError(f"{self.at(name)}/{index}", "enum")
        if len(set(value)) != len(value):
            raise RecordError(self.at(name), "unique_items")
        return tuple(value)

    def instant(self, name: str) -> datetime:
        return parse_instant(self.value[name], self.at(name))


@dataclass(frozen=True, slots=True)
class RepairProposal:
    proposal_id: str
    task_id: str | None
    base_release_digest: str
    artifact_digest: str
    source_contract_digest: str
    test_manifest_digest: str
    replay_manifest_digest: str | None
    impact_manifest_digest: str | None
    classification: str
    semantic_evidence_ref: str | None
    impact_complete: bool
    failing_results_preserved: bool
    state: str
    author_id: str

    def digest_subject(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in PROPOSAL_DIGEST_FIELDS}


def decode_proposal(value: object, where: str = "") -> RepairProposal:
    f = _Fields(value, (*PROPOSAL_DIGEST_FIELDS, "state"), where)
    f.const("failing_results_preserved", True)
    proposal = RepairProposal(
        proposal_id=f.text("proposal_id"),
        task_id=f.text("task_id", nullable=True),
        base_release_digest=f.digest("base_release_digest"),
        artifact_digest=f.digest("artifact_digest"),
        source_contract_digest=f.digest("source_contract_digest"),
        test_manifest_digest=f.digest("test_manifest_digest"),
        replay_manifest_digest=f.digest("replay_manifest_digest", nullable=True),
        impact_manifest_digest=f.digest("impact_manifest_digest", nullable=True),
        classification=f.enum("classification", CLASSIFICATIONS),
        semantic_evidence_ref=f.text("semantic_evidence_ref", nullable=True),
        impact_complete=f.boolean("impact_complete"),
        failing_results_preserved=True,
        state=f.enum("state", PROPOSAL_STATES),
        author_id=f.text("author_id"),
    )
    if proposal.state in _REPLAYED_ON and proposal.replay_manifest_digest is None:
        raise RecordError(f.at("replay_manifest_digest"), "required_for_state")
    if proposal.state in _IMPACT_ON and (
        proposal.impact_manifest_digest is None or not proposal.impact_complete
    ):
        raise RecordError(f.at("impact_manifest_digest"), "required_for_state")
    return proposal


def proposal_digest(proposal: RepairProposal) -> str:
    """The G4 proposal digest (module docstring)."""
    return hashlib.sha256(_g4_canonical(proposal.digest_subject())).hexdigest()


DECISION_LIFECYCLE_FIELDS: Final = ("state", "actual_deployed_artifact_digest")


def decision_digest(decision: ReleaseDecision) -> str:
    """The binding digest of a release decision (ADR-222 §1): SHA-256 of the same G4
    serialization over every ``ReleaseDecision`` member except its lifecycle
    (``DECISION_LIFECYCLE_FIELDS``); instants as their UTC RFC 3339 text. Two decisions with one
    digest differ at most in state and deployed digest: a re-dated, re-planned or re-owned copy
    has another digest. The repair ledger's own binding, not a G4 contract preimage."""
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
    return hashlib.sha256(_g4_canonical(subject)).hexdigest()


def _g4_canonical(subject: Mapping[str, Any]) -> bytes:
    text = json.dumps(subject, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.encode("utf-8")


@dataclass(frozen=True, slots=True)
class ApprovalEvidence:
    approval_id: str
    kind: str
    proposal_id: str
    proposal_digest: str
    source_contract_digest: str
    test_manifest_digest: str
    replay_manifest_digest: str
    impact_manifest_digest: str
    current_control_ref: str
    policy_epoch: int
    signer_id: str
    signer_generation: int
    status: str
    approved_at: datetime
    expires_at: datetime
    evidence_ref: str


def decode_approval(value: object, where: str = "") -> ApprovalEvidence:
    names = (
        "approval_id", "kind", "proposal_id", "proposal_digest", "source_contract_digest",
        "test_manifest_digest", "replay_manifest_digest", "impact_manifest_digest",
        "current_control_ref", "policy_epoch", "signer_id", "signer_generation", "status",
        "approved_at", "expires_at", "evidence_ref",
    )  # fmt: skip
    f = _Fields(value, names, where)
    return ApprovalEvidence(
        approval_id=f.text("approval_id"),
        kind=f.enum("kind", APPROVAL_KINDS),
        proposal_id=f.text("proposal_id"),
        proposal_digest=f.digest("proposal_digest"),
        source_contract_digest=f.digest("source_contract_digest"),
        test_manifest_digest=f.digest("test_manifest_digest"),
        replay_manifest_digest=f.digest("replay_manifest_digest"),
        impact_manifest_digest=f.digest("impact_manifest_digest"),
        current_control_ref=f.text("current_control_ref"),
        policy_epoch=f.integer("policy_epoch"),
        signer_id=f.text("signer_id"),
        signer_generation=f.integer("signer_generation"),
        status=f.enum("status", APPROVAL_STATUSES),
        approved_at=f.instant("approved_at"),
        expires_at=f.instant("expires_at"),
        evidence_ref=f.text("evidence_ref"),
    )


@dataclass(frozen=True, slots=True)
class ReleaseDecision:
    decision_id: str
    proposal_id: str
    proposal_digest: str
    tested_artifact_digest: str
    release_artifact_digest: str
    approved_base_digest: str
    test_manifest_digest: str
    replay_manifest_digest: str
    impact_manifest_digest: str
    semantic_approval_ref: str
    policy_approval_ref: str
    independent_reviewer_id: str
    release_owner_id: str
    current_control_ref: str
    current_policy_epoch: int
    schema_compatibility_ref: str
    rollback_artifact_digest: str | None
    forward_repair_plan_ref: str | None
    approved_at: datetime
    expires_at: datetime
    state: str
    actual_deployed_artifact_digest: str | None
    source_contract_digest: str


def decode_decision(value: object, where: str = "") -> ReleaseDecision:
    names = (
        "decision_id", "proposal_id", "proposal_digest", "tested_artifact_digest",
        "release_artifact_digest", "approved_base_digest", "test_manifest_digest",
        "replay_manifest_digest", "impact_manifest_digest", "semantic_approval_ref",
        "policy_approval_ref", "independent_reviewer_id", "release_owner_id",
        "current_control_ref", "current_policy_epoch", "schema_compatibility_ref",
        "rollback_artifact_digest", "forward_repair_plan_ref", "approved_at", "expires_at",
        "state", "actual_deployed_artifact_digest", "source_contract_digest",
    )  # fmt: skip
    f = _Fields(value, names, where)
    decision = ReleaseDecision(
        decision_id=f.text("decision_id"),
        proposal_id=f.text("proposal_id"),
        proposal_digest=f.digest("proposal_digest"),
        tested_artifact_digest=f.digest("tested_artifact_digest"),
        release_artifact_digest=f.digest("release_artifact_digest"),
        approved_base_digest=f.digest("approved_base_digest"),
        test_manifest_digest=f.digest("test_manifest_digest"),
        replay_manifest_digest=f.digest("replay_manifest_digest"),
        impact_manifest_digest=f.digest("impact_manifest_digest"),
        semantic_approval_ref=f.text("semantic_approval_ref"),
        policy_approval_ref=f.text("policy_approval_ref"),
        independent_reviewer_id=f.text("independent_reviewer_id"),
        release_owner_id=f.text("release_owner_id"),
        current_control_ref=f.text("current_control_ref"),
        current_policy_epoch=f.integer("current_policy_epoch"),
        schema_compatibility_ref=f.text("schema_compatibility_ref"),
        rollback_artifact_digest=f.digest("rollback_artifact_digest", nullable=True),
        forward_repair_plan_ref=f.text("forward_repair_plan_ref", nullable=True),
        approved_at=f.instant("approved_at"),
        expires_at=f.instant("expires_at"),
        state=f.enum("state", DECISION_STATES),
        actual_deployed_artifact_digest=f.digest("actual_deployed_artifact_digest", nullable=True),
        source_contract_digest=f.digest("source_contract_digest"),
    )
    deployed = decision.actual_deployed_artifact_digest
    if decision.state == "approved" and deployed is not None:
        raise RecordError(f.at("actual_deployed_artifact_digest"), "const")
    if decision.state in _DEPLOYED_ON and deployed is None:
        raise RecordError(f.at("actual_deployed_artifact_digest"), "required_for_state")
    return decision


@dataclass(frozen=True, slots=True)
class AgentTask:
    task_id: str
    role: str
    owner_id: str
    allowed_locator_refs: tuple[str, ...]
    allowed_tools: tuple[str, ...]
    allowed_paths: tuple[str, ...]
    network_plan_ref: str | None
    budget_ledger_id: str
    dispatch_state: str
    body: Mapping[str, Any]


def decode_agent_task(value: object, where: str = "") -> AgentTask:
    names = (
        "task_id", "role", "owner_id", "instruction_ref", "instruction_digest",
        "input_manifest_ref", "input_manifest_digest", "allowed_locator_refs",
        "source_contract_refs", "output_schema_ref", "acceptance_manifest_ref",
        "holdout_manifest_ref", "allowed_tools", "allowed_paths", "network_plan_ref",
        "processor_use_ref", "credential_lease_ref", "budget_ledger_id", "limits",
        "production_authority", "dispatch_state",
    )  # fmt: skip
    f = _Fields(value, names, where)
    f.const("production_authority", False)
    for name in ("instruction_ref", "input_manifest_ref", "output_schema_ref",
                 "acceptance_manifest_ref", "holdout_manifest_ref"):  # fmt: skip
        f.text(name)
    for name in ("instruction_digest", "input_manifest_digest"):
        f.digest(name)
    for name in ("processor_use_ref", "credential_lease_ref"):
        f.text(name, nullable=True)
    f.texts("source_contract_refs", 16)
    if type(f.value["limits"]) is not dict:
        raise RecordError(f.at("limits"), "type")  # its closed body is the kernel's (G4 Limits)
    return AgentTask(
        task_id=f.text("task_id"),
        role=f.enum("role", AGENT_ROLES),
        owner_id=f.text("owner_id"),
        allowed_locator_refs=f.texts("allowed_locator_refs", 100),
        allowed_tools=f.texts("allowed_tools", 4, AGENT_TOOLS),
        allowed_paths=f.texts("allowed_paths", 100),
        network_plan_ref=f.text("network_plan_ref", nullable=True),
        budget_ledger_id=f.text("budget_ledger_id"),
        dispatch_state=f.enum("dispatch_state", DISPATCH_STATES),
        body=dict(f.value),
    )


@dataclass(frozen=True, slots=True)
class AgentResult:
    task_id: str
    outcome: str
    support_locators: tuple[str, ...]
    contrary_locators: tuple[str, ...]
    patch_digest: str | None
    tool_versions: tuple[str, ...]
    usage_ledger_id: str


def decode_agent_result(value: object, where: str = "") -> AgentResult:
    names = (
        "task_id", "outcome", "support_locators", "contrary_locators", "patch_digest",
        "fixture_manifest_digest", "unresolved", "actual_model_ref", "tool_versions",
        "usage_ledger_id", "accepted_by",
    )  # fmt: skip
    f = _Fields(value, names, where)
    if f.value["accepted_by"] is not None:
        raise RecordError(f.at("accepted_by"), "const")  # an agent result is never acceptance
    f.digest("fixture_manifest_digest", nullable=True)
    f.texts("unresolved", 100)
    f.text("actual_model_ref", nullable=True)
    return AgentResult(
        task_id=f.text("task_id"),
        outcome=f.enum("outcome", AGENT_OUTCOMES),
        support_locators=f.texts("support_locators", 100),
        contrary_locators=f.texts("contrary_locators", 100),
        patch_digest=f.digest("patch_digest", nullable=True),
        tool_versions=f.texts("tool_versions", 20),
        usage_ledger_id=f.text("usage_ledger_id"),
    )


__all__ = [
    "AGENT_TOOLS",
    "CLASSIFICATIONS",
    "DECISION_LIFECYCLE_FIELDS",
    "DECISION_STATES",
    "PROPOSAL_DIGEST_FIELDS",
    "PROPOSAL_STATES",
    "AgentResult",
    "AgentTask",
    "ApprovalEvidence",
    "RecordError",
    "ReleaseDecision",
    "RepairProposal",
    "decision_digest",
    "decode_agent_result",
    "decode_agent_task",
    "decode_approval",
    "decode_decision",
    "decode_proposal",
    "parse_instant",
    "proposal_digest",
]
