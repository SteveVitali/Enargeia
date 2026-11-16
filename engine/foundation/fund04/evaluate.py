"""The sole F1 UseEvaluation evaluator, F6 all-input composition and the F2/F3 gate seam.

``evaluate_use`` answers one exact requested act and projection (F1 section 3 order, F6
section 2 steps 1-5):

1. the OPS01 current-control witness and a readable current policy epoch, else the exact F3
   ``PolicyGateFailure`` (no evaluation, binding, payload, count or snapshot is fabricated);
2. request shape, material unknowns, delegation, tenant scope;
3. every *actual* contributing input (value, selection, join, membership, inference, feature,
   label, model, contrary evidence, control) is evaluated: its lifecycle, active holds, field
   policies (an unlisted field is withheld), exact-tuple admission decisions, mandatory
   dimensions, unresolved U-uses, prohibited uses, expiry/review and open exceptions; inputs
   that are not in the lineage are not consulted, so an unrelated restriction never
   contaminates an independent route;
4. pre-sharing classification/minimization of the value fields, and the customer entitlement
   (necessary for customer channels, never sufficient);
5. composition: any deny denies; otherwise any conflict, open exception or incomplete lineage
   needs review; only then permit, with the earliest validity boundary of every contributor.

``gate`` is the F6 step 5-6 recheck at intake/commit/publication/serve/replay: only a sealed
evaluation at the *current* epoch, for the same act, unexpired, can bind; anything else is the
exact F3 failure. ``release_policy`` maps a gate result onto FUND03's ReleaseRequest.
"""

from __future__ import annotations

import secrets
import weakref
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.foundation.fund02 import cjson
from engine.foundation.fund02.refs import NativeRef
from engine.foundation.fund03.authorization import CurrentControl

from .catalog import BLOCKING_STATES as _BLOCKING
from .catalog import (
    CUSTOMER_ACTS,
    CUSTOMER_CHANNELS,
    DEPENDENCY_ROLES,
    INTERNAL_CHANNELS,
    PURPOSE_CLASSES,
    REASONS,
    lifecycle_admits,
)
from .records import (
    USE_EVALUATION,
    AdmissionDecision,
    FieldPolicy,
    UseScope,
    VersionRef,
    aware,
    format_time,
    freeze,
    thaw,
)
from .registry import DecisionEntry, PolicySnapshot
from .rules import (
    decision_problems,
    mandatory_dimensions,
    scope_covers,
    sharing,
)
from .schemas import F2_URI, F3_URI, F6_URI, definition_uri, validate

POLICY_BINDING: Final = definition_uri(F2_URI, "PolicyBinding")
POLICY_GATE_FAILURE: Final = definition_uri(F3_URI, "PolicyGateFailure")
ARTIFACT_REF: Final = definition_uri(F6_URI, "ArtifactRef")
F1_SCHEMA_CONTRACT_VERSION: Final = "1.0.0"
STAGES: Final = ("intake", "commit", "publication", "serve", "replay")
NEEDS_REVIEW_REASONS: Final = frozenset(
    {"conflicting_decisions", "open_exception", "lineage_incomplete"}
)
_PUBLIC_CHANNELS: Final = frozenset({"public_release", "docs_preview"})
_NOTICE_ACTS: Final = frozenset({"notify_service", "notify_correction"})


class PolicySource(Protocol):
    """The current policy authority. ``None`` means it cannot be read now (fail closed)."""

    def snapshot(self) -> PolicySnapshot | None: ...


@dataclass(frozen=True, slots=True)
class _Unavailable:
    def snapshot(self) -> PolicySnapshot | None:
        return None


UNAVAILABLE_POLICY: Final[PolicySource] = _Unavailable()


@dataclass(frozen=True, slots=True)
class ContributingInput:
    """One actual input of the computation (F6 LineageInput semantics).

    ``fields`` are the native fields actually used; ``roles`` the F6 dependency roles. A
    value-only input's optional fields may be omitted; any other role is an influence that
    cannot be removed by omitting a field.
    """

    lineage_ref: VersionRef
    resource: VersionRef
    fields: frozenset[str]
    roles: frozenset[str]
    required_fields: frozenset[str] = frozenset()
    tenant_id: str | None = None

    @property
    def value_only(self) -> bool:
        return self.roles == {"value"}


@dataclass(frozen=True, slots=True)
class UseRequest:
    """Server-classified facts for one exact requested act (never client JSON)."""

    scope: UseScope
    purpose_class: str
    inputs: tuple[ContributingInput, ...]
    lineage_complete: bool
    tenant_id: str | None = None
    delegation: VersionRef | None = None
    entitlement: VersionRef | None = None


@dataclass(frozen=True, slots=True)
class Projection:
    """The permitted field-level projection and what was omitted (never sent as reasons)."""

    ref: str
    included: tuple[tuple[VersionRef, str, VersionRef], ...]
    omitted: tuple[tuple[VersionRef, str], ...]


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class Evaluation:
    """A real F1 UseEvaluation produced by ``evaluate_use``.

    ``record`` is deeply read-only. ``sealed`` is true only for the exact object the evaluator
    produced, while its record still has the canonical bytes it was sealed with and the typed
    fields still agree with it: a copy, a forged instance or a rewritten field is unsealed.
    """

    record: Mapping[str, Any]
    result: str
    act: str
    epoch: int
    valid_until: datetime
    projection: Projection | None
    tenant_id: str | None
    authority_id: str

    @property
    def id(self) -> str:
        return str(self.record["id"])

    def to_json(self) -> dict[str, Any]:
        """A plain mutable copy of the record (mutating it changes nothing sealed)."""
        return dict(thaw(self.record))

    @property
    def sealed(self) -> bool:
        r = self.record
        return (
            _SEALED.get(self) == (_canonical(r), self.tenant_id, self.projection, self.authority_id)
            and self.result == r["result"]
            and self.act == r["request_scope"]["act"]
            and self.epoch == r["policy_epoch"]
            and format_time(self.valid_until) == r["valid_until"]
            and (None if self.projection is None else self.projection.ref)
            == r["allowed_projection_ref"]
        )


@dataclass(frozen=True, slots=True)
class GateFailure:
    """The exact F3 ``PolicyGateFailure``: nothing executes, nothing is fabricated."""

    record: Mapping[str, Any]

    @property
    def reason_code(self) -> str:
        return str(self.record["reason_code"])

    def to_json(self) -> dict[str, Any]:
        return dict(thaw(self.record))


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class Binding:
    """The exact F2 ``PolicyBinding`` embedding a real evaluation, and whether it may execute."""

    record: Mapping[str, Any]
    executable: bool

    def to_json(self) -> dict[str, Any]:
        return dict(thaw(self.record))

    @property
    def sealed(self) -> bool:
        return _SEALED.get(self) == (_canonical(self.record), self.executable)


# Sealed objects -> the exact content they were produced with (record bytes plus every typed
# field the record does not carry). A copy or any rewritten field no longer matches.
_SEALED: Final[weakref.WeakKeyDictionary[object, tuple[object, ...]]] = weakref.WeakKeyDictionary()


def _canonical(record: Mapping[str, Any]) -> bytes:
    return cjson.encode(record)


def _seal[T: (Evaluation, Binding)](value: T) -> T:
    if isinstance(value, Binding):
        _SEALED[value] = (_canonical(value.record), value.executable)
    else:
        _SEALED[value] = (
            _canonical(value.record), value.tenant_id, value.projection, value.authority_id
        )  # fmt: skip
    return value


def gate_failure(reason_code: str, stage: str, *, evaluated: bool = False) -> GateFailure:
    record = {
        "kind": "PolicyGateFailure",
        "correlation_id": f"pgf-{secrets.token_hex(16)}",
        "status": "unavailable",
        "gate_state": "unavailable" if evaluated else "not_evaluated",
        "reason_code": reason_code,
        "stage": stage,
        "current_policy_binding": None,
        "payload": None,
        "uncertainty_counts": None,
        "snapshot_commit": None,
        "execution_eligible": False,
    }
    validate(POLICY_GATE_FAILURE, record)
    return GateFailure(record)


# ----------------------------------------------------------------------------------------
# Evaluation


@dataclass
class _Work:
    reasons: set[str] = field(default_factory=set)
    governing: dict[VersionRef, AdmissionDecision] = field(default_factory=dict)
    boundaries: list[datetime] = field(default_factory=list)
    included: list[tuple[VersionRef, str, VersionRef]] = field(default_factory=list)
    omitted: list[tuple[VersionRef, str]] = field(default_factory=list)
    notices: set[str] = field(default_factory=set)


def evaluate_use(
    request: UseRequest, policy: PolicySource, control: CurrentControl, now: datetime
) -> Evaluation | GateFailure:
    """Evaluate one exact act. Returns a sealed real evaluation or the exact F3 failure."""
    now = aware(now)
    if not control.available(request.tenant_id or "", now):
        return gate_failure("current_epoch_unavailable", "intake")
    snapshot = policy.snapshot()
    if snapshot is None:
        return gate_failure("policy_service_unavailable", "intake")
    if not request.inputs:
        return gate_failure("evaluation_unavailable", "intake")
    work = _Work()
    _check_request(request, snapshot, now, work)
    if not work.reasons & {"invalid_request"}:
        for item in request.inputs:
            _check_input(request, item, snapshot, now, work)
        _check_entitlement(request, snapshot, now, work)
        if not work.included and not work.reasons:
            work.reasons.add("empty_projection")
    return _record(request, snapshot.epoch, snapshot.authority_id, now, work)


def _check_request(
    request: UseRequest, snapshot: PolicySnapshot, now: datetime, work: _Work
) -> None:
    scope = request.scope
    resources = {i.resource for i in request.inputs}
    if (
        request.purpose_class not in PURPOSE_CLASSES
        or scope.resource_versions != resources
        or any(
            not i.fields
            or not i.roles
            or not i.roles <= set(DEPENDENCY_ROLES)
            or not i.required_fields <= i.fields
            for i in request.inputs
        )
    ):
        work.reasons.add("invalid_request")
        return
    if scope.field_policy_versions != _field_policy_refs(request, snapshot):
        work.reasons.add("invalid_request")
        return
    if not all(k.known for k in scope.known_values()):
        work.reasons.add("material_unknown")
    if now < scope.valid_from or (scope.valid_until is not None and now >= scope.valid_until):
        work.reasons.add("request_window")
    elif scope.valid_until is not None:
        work.boundaries.append(scope.valid_until)
    if not request.lineage_complete:
        work.reasons.add("lineage_incomplete")
    if request.delegation is not None:
        d = snapshot.delegations.get(request.delegation)
        if (
            d is None
            or not d.current(now)
            or d.delegate not in scope.actors
            or scope.act not in d.acts
            or scope.purpose not in d.purposes
        ):
            work.reasons.add("delegation_invalid")
        else:
            work.boundaries.append(d.valid_until())
    for item in request.inputs:
        if item.tenant_id is not None and (
            item.tenant_id != request.tenant_id or scope.channels & _PUBLIC_CHANNELS
        ):
            work.reasons.add("tenant_scope")


def _field_policies(snapshot: PolicySnapshot, resource: VersionRef, name: str) -> list[FieldPolicy]:
    return [
        p
        for ref in snapshot.current_field_policies
        if resource in (p := snapshot.field_policies[ref]).resource_versions
        and name in p.native_fields
    ]


def _field_policy_refs(request: UseRequest, snapshot: PolicySnapshot) -> frozenset[VersionRef]:
    return frozenset(
        p.ref
        for i in request.inputs
        for name in i.fields
        for p in _field_policies(snapshot, i.resource, name)
    )


def _check_input(
    request: UseRequest,
    item: ContributingInput,
    snapshot: PolicySnapshot,
    now: datetime,
    work: _Work,
) -> None:
    scope = request.scope
    if item.resource not in snapshot.resources:
        work.reasons.add("unknown_resource")
        return
    state = snapshot.lifecycle[item.resource]
    if state in _BLOCKING:
        work.reasons.add("resource_unavailable")
    elif not lifecycle_admits(state, scope.act, sharing(scope.channels)):
        work.reasons.add("lifecycle_not_admitted")
    if any(h.blocks(item.resource, scope.act, now) for h in snapshot.holds.values()):
        work.reasons.add("source_hold")
    for case in snapshot.exceptions.values():
        if (
            case.pending
            and item.resource in case.scope.resource_versions
            and case.scope.act == scope.act
            and case.scope.purpose == scope.purpose
        ):
            work.reasons.add("open_exception")
    policies: dict[str, FieldPolicy] = {}
    for name in sorted(item.fields):
        found = _field_policies(snapshot, item.resource, name)
        if not found:
            # An unlisted field is withheld pending mapping: required/control use denies.
            if item.value_only and name not in item.required_fields:
                work.omitted.append((item.resource, name))
            else:
                work.reasons.add("unknown_field")
        elif len(found) > 1:
            work.reasons.add("conflicting_decisions")
        else:
            policies[name] = found[0]
    personal_needed = request.purpose_class != "general" or any(
        p.data_class == "personal_restricted"
        and (not item.value_only or name in item.required_fields)
        for name, p in policies.items()
    )
    dims = mandatory_dimensions(
        scope.act,
        derived=not item.value_only or scope.act == "derive",
        personal=personal_needed,
        purpose_class=request.purpose_class,
    )
    refs = frozenset(p.ref for p in policies.values())
    matches = [
        entry
        for entry in snapshot.decisions.values()
        if _current_entry(entry, snapshot, request.purpose_class)
        and scope_covers(entry.decision.scope, scope, item.resource, refs, now)
    ]
    if not matches:
        work.reasons.add("no_matching_decision")
        return
    outcomes = [
        decision_problems(
            e.decision,
            act=scope.act,
            purpose=scope.purpose,
            purpose_class=request.purpose_class,
            channels=scope.channels,
            dimensions=dims,
            personal=personal_needed,
            now=now,
        )
        for e in matches
    ]
    if len({not o for o in outcomes}) > 1:
        work.reasons.add("conflicting_decisions")
        return
    if outcomes[0]:
        work.reasons.update(*outcomes)
        return
    for e in matches:
        work.governing[e.decision.ref] = e.decision
        work.boundaries.append(e.decision.valid_until())
        work.boundaries.extend(e.decision.dimensions[d].valid_until() for d in dims)
    # An optional personal field is shared only if every governing decision would also permit
    # the act with personal data (contact dimension, U06 and prohibitions included).
    contact_ok = all(
        not decision_problems(
            e.decision,
            act=scope.act,
            purpose=scope.purpose,
            purpose_class=request.purpose_class,
            channels=scope.channels,
            dimensions=frozenset({"contact_personal"}),
            personal=True,
            now=now,
        )
        for e in matches
    )
    if _project(request, item, policies, contact_ok, work):
        # A shared personal field: its contact dimension bounds the evaluation's validity.
        work.boundaries.extend(
            e.decision.dimensions["contact_personal"].valid_until() for e in matches
        )


def _current_entry(entry: DecisionEntry, snapshot: PolicySnapshot, purpose_class: str) -> bool:
    d = entry.decision
    return (
        d.record_state == "effective"
        and d.ref not in snapshot.superseded
        and entry.purpose_class == purpose_class
    )


def field_disposition(
    policy: FieldPolicy, request: UseRequest, *, contact_ok: bool, same_tenant: bool
) -> str | None:
    """Pre-sharing classification/minimization of one field: ``None`` includes it."""
    scope = request.scope
    if policy.data_class == "excluded_unclassified":
        return "field_withheld"
    if {scope.purpose, request.purpose_class} & policy.excluded_purposes:
        return "field_withheld"
    if policy.data_class == "personal_restricted" and not contact_ok:
        return "field_withheld"
    if not sharing(scope.channels):
        return None
    if policy.output_projection_ref is None:
        return "field_withheld"
    if policy.data_class == "tenant_private_reference" and (
        not same_tenant or scope.channels & _PUBLIC_CHANNELS
    ):
        return "field_withheld"
    if policy.data_class == "first_party_service" and scope.act not in _NOTICE_ACTS:
        return "field_withheld"
    return None


def _project(
    request: UseRequest,
    item: ContributingInput,
    policies: Mapping[str, FieldPolicy],
    contact_ok: bool,
    work: _Work,
) -> bool:
    """Project one input's fields; True when a personal field was included."""
    personal = False
    same_tenant = item.tenant_id is not None and item.tenant_id == request.tenant_id
    for name, policy in sorted(policies.items()):
        problem = field_disposition(policy, request, contact_ok=contact_ok, same_tenant=same_tenant)
        if problem is None:
            # Attribution/notices of every contributing input combine, whatever its role.
            work.notices.update(policy.attribution_notice_refs)
            if "value" in item.roles:
                work.included.append((item.resource, name, policy.ref))
            personal = personal or policy.data_class == "personal_restricted"
        elif not item.value_only:
            work.reasons.add("restricted_control_input")
        elif name in item.required_fields:
            work.reasons.add("required_field_blocked")
        else:
            work.omitted.append((item.resource, name))
    return personal


def _check_entitlement(
    request: UseRequest, snapshot: PolicySnapshot, now: datetime, work: _Work
) -> None:
    scope = request.scope
    customer = scope.channels & CUSTOMER_CHANNELS
    if scope.act not in CUSTOMER_ACTS and not customer:
        return
    if scope.channels <= INTERNAL_CHANNELS:
        return
    e = None if request.entitlement is None else snapshot.entitlements.get(request.entitlement)
    if (
        e is None
        or not e.current(now)
        or e.tenant_id != request.tenant_id
        or not scope.recipients <= e.recipients
        or scope.act not in e.acts
        or not customer <= e.channels
        or scope.purpose not in e.purposes
        or not scope.resource_versions <= e.resources
    ):
        work.reasons.add("no_entitlement")
        return
    work.boundaries.append(e.valid_until)


def _record(
    request: UseRequest, epoch: int, authority_id: str, now: datetime, work: _Work
) -> Evaluation:
    reasons = work.reasons
    if not reasons <= REASONS:  # pragma: no cover - a coding error, never a client value
        raise AssertionError(f"unregistered reason codes {sorted(reasons - REASONS)}")
    if reasons - NEEDS_REVIEW_REASONS:
        result = "deny"
    elif reasons:
        result = "needs_review"
    else:
        result = "permit"
    evaluation_id = f"use-eval-{secrets.token_hex(16)}"
    permit = result == "permit"
    valid_until = min(work.boundaries) if permit else now
    projection = (
        Projection(
            ref=f"{evaluation_id}/projection",
            included=tuple(sorted(work.included)),
            omitted=tuple(sorted(set(work.omitted))),
        )
        if permit
        else None
    )
    governing = sorted(work.governing) if permit else []
    record = {
        "id": evaluation_id,
        "request_scope": thaw(request.scope.raw),
        "input_lineage_refs": [
            r.to_json() for r in sorted({i.lineage_ref for i in request.inputs})
        ],
        "policy_epoch": epoch,
        "evaluated_at": format_time(now),
        "valid_until": format_time(valid_until),
        "result": result,
        "decision_versions": [r.to_json() for r in governing],
        "allowed_projection_ref": None if projection is None else projection.ref,
        "required_notice_refs": sorted(work.notices) if permit else [],
        "reason_codes": ["permitted"] if permit else sorted(reasons),
        "recheck_at_publish": True,
    }
    validate(USE_EVALUATION, record)
    frozen = freeze(record)
    return _seal(
        Evaluation(frozen, result, request.scope.act, epoch, valid_until, projection,
                   request.tenant_id, authority_id)
    )  # fmt: skip


# ----------------------------------------------------------------------------------------
# Gate seam (F2 PolicyBinding / F3 PolicyGateFailure) and FUND03 adapter


def gate(
    evaluation: Evaluation | None,
    *,
    act: str,
    stage: str,
    policy: PolicySource,
    control: CurrentControl,
    retention_ref: VersionRef,
    retention_allowed: bool,
    evidence_locator: str,
    now: datetime,
) -> Binding | GateFailure:
    """Recheck at a gate. A prior check is history, not authority for a later epoch or act.

    The gate reads the current epoch itself from the policy source and rechecks the OPS01
    witness; nothing about current state is taken from the caller.
    """
    now = aware(now)
    if stage not in STAGES:
        raise ValueError(f"unknown gate stage {stage!r}")
    tenant = "" if evaluation is None else evaluation.tenant_id or ""
    if not control.available(tenant, now):
        return gate_failure("current_epoch_unavailable", stage)
    snapshot = policy.snapshot()
    if snapshot is None:
        return gate_failure("policy_service_unavailable", stage)
    current_epoch = snapshot.epoch
    if evaluation is None or not evaluation.sealed:
        return gate_failure("evaluation_unavailable", stage)
    if (
        evaluation.epoch != current_epoch
        or evaluation.authority_id != snapshot.authority_id
        or evaluation.act != act
        or (evaluation.result == "permit" and now >= evaluation.valid_until)
    ):
        return gate_failure("evaluation_unavailable", stage, evaluated=True)
    record = {
        "f1_schema_contract_version": F1_SCHEMA_CONTRACT_VERSION,
        "f1_evaluation": evaluation.record,  # deeply read-only
        "evaluation_evidence_locator": evidence_locator,
        # No registered digest profile covers F1 evaluation evidence; none is invented (ADR-009).
        "evaluation_evidence_sha256": None,
        "retention_ref": retention_ref.to_json(),
        "current_policy_epoch_at_gate": current_epoch,
        "gate_act": act,
    }
    validate(POLICY_BINDING, record)
    executable = (
        evaluation.record["result"] == "permit"
        and evaluation.record["allowed_projection_ref"] is not None
        and retention_allowed is True
    )
    return _seal(Binding(freeze(record), executable))


def release_policy(result: Binding | GateFailure) -> str:
    """FUND03 ``ReleaseRequest.current_policy``: only an executable sealed binding allows."""
    if isinstance(result, Binding) and result.sealed:
        return "allowed" if result.executable else "denied"
    return "unknown"


def evaluation_ref(evaluation: Evaluation) -> NativeRef:
    """The exact unversioned identity (FUND02 D201 NativeRef kind ``F1.UseEvaluation``)."""
    return NativeRef("F1.UseEvaluation", evaluation.id)


def artifact_ref(evaluation: Evaluation) -> dict[str, Any]:
    """The F6 ``ArtifactRef`` for lineage/directives: unversioned, no invented version."""
    value = {"kind": "unversioned_owned_record", "owner_type": "F1.UseEvaluation",
             "id": evaluation.id}  # fmt: skip
    validate(ARTIFACT_REF, value)
    return value


def storage_identity(evaluation: Evaluation) -> tuple[str, str, str]:
    """``(record_type, object_id, version_key)`` for g2_contract.validated_record."""
    return ("F1.UseEvaluation", evaluation.id, "")


__all__ = [
    "NEEDS_REVIEW_REASONS",
    "STAGES",
    "UNAVAILABLE_POLICY",
    "Binding",
    "ContributingInput",
    "Evaluation",
    "GateFailure",
    "PolicySource",
    "Projection",
    "UseRequest",
    "artifact_ref",
    "evaluate_use",
    "evaluation_ref",
    "field_disposition",
    "gate",
    "gate_failure",
    "release_policy",
    "storage_identity",
]
