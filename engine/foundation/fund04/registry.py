"""The sole versioned policy registry: append-only F1 records, delegation, holds, entitlements.

``PolicyRegistry`` is an in-process restricted store (fixture-level authority, like FUND03's
``IdentityAuthority``; durable persistence is D-FUND04-2). Every write:

* comes from an actor holding a *supplied* appointment (``appointments``) or a current
  delegation from such an appointee; FUND04 never infers an appointment, so the default
  registry has none and can record nothing;
* is append-only: a version is recorded once, never edited or deleted; a new decision version
  must supersede the current one (no forked history); expiry never renews, deletes or creates a
  record;
* advances the policy epoch, so every earlier evaluation becomes stale at the gate.

Collectors and discovery agents can propose resources, execute an approved envelope
(``rights_reviewed -> sampled``) and narrow (quarantine), but cannot record admission
decisions, review, qualify, activate or widen use. A delegated role cannot exceed its
delegation's acts/purposes, cannot be re-delegated, and records internal-channel decisions only.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

from .catalog import (
    ACTS,
    AGENT_ROLES,
    BLOCKING_STATES,
    CUSTOMER_ACTS,
    DECISION_RECORDING_ROLES,
    FORWARD_ORDER,
    FORWARD_TRANSITIONS,
    INTERNAL_CHANNELS,
    PURPOSE_CLASSES,
    QUARANTINE_ROLES,
    RETIRE_ROLES,
    ROLES,
    SUSPEND_ROLES,
    UNRESOLVED_USES,
)
from .records import (
    AdmissionDecision,
    ExceptionCase,
    FieldPolicy,
    LifecycleTransition,
    RecordError,
    SourceResource,
    VersionRef,
    aware,
    thaw,
)

NON_DELEGABLE_ROLES: Final = frozenset({"accountable_operator", "independent_reviewer"})


class AuthorityError(PermissionError):
    """The actor holds no current authority for this write (nothing is recorded)."""


class HistoryError(ValueError):
    """The write would rewrite, fork or backdate history (nothing is recorded)."""


@dataclass(frozen=True, slots=True)
class Delegation:
    """FUND04 purpose-scoped delegation (internal record, not an F1 schema type)."""

    ref: VersionRef
    supersedes: VersionRef | None
    delegator: str
    delegate: str
    role: str
    acts: frozenset[str]
    purposes: frozenset[str]
    rationale: str
    granted_at: datetime
    review_by: datetime
    hard_expires_at: datetime | None = None
    revoked: bool = False

    def valid_until(self) -> datetime:
        hard = self.hard_expires_at
        return self.review_by if hard is None else min(self.review_by, hard)

    def current(self, now: datetime) -> bool:
        return not self.revoked and self.granted_at <= now < self.valid_until()


@dataclass(frozen=True, slots=True)
class SourceHold:
    """An active source/protected-file hold: restricts immediately, never grants."""

    id: str
    resources: frozenset[VersionRef]
    acts: frozenset[str]  # empty: every act
    reason: str
    protected: bool
    installed_by: str
    installed_at: datetime
    released_at: datetime | None = None
    released_by: str | None = None

    def blocks(self, resource: VersionRef, act: str, now: datetime) -> bool:
        active = self.installed_at <= now and (self.released_at is None or now < self.released_at)
        return active and resource in self.resources and (not self.acts or act in self.acts)


@dataclass(frozen=True, slots=True)
class CustomerEntitlement:
    """A customer (tenant) use entitlement: necessary for customer channels, never sufficient."""

    ref: VersionRef
    supersedes: VersionRef | None
    tenant_id: str
    recipients: frozenset[str]
    acts: frozenset[str]
    channels: frozenset[str]
    purposes: frozenset[str]
    resources: frozenset[VersionRef]
    valid_from: datetime
    valid_until: datetime
    revoked: bool = False

    def current(self, now: datetime) -> bool:
        return not self.revoked and self.valid_from <= now < self.valid_until


@dataclass(frozen=True, slots=True)
class DecisionEntry:
    decision: AdmissionDecision
    purpose_class: str
    recorded_by: str
    recorded_at: datetime


@dataclass(frozen=True, slots=True)
class PolicySnapshot:
    """An immutable, consistent view of current policy at one epoch."""

    authority_id: str
    epoch: int
    resources: Mapping[VersionRef, SourceResource]
    lifecycle: Mapping[VersionRef, str]
    field_policies: Mapping[VersionRef, FieldPolicy]
    current_field_policies: frozenset[VersionRef]
    decisions: Mapping[VersionRef, DecisionEntry]
    superseded: frozenset[VersionRef]
    exceptions: Mapping[str, ExceptionCase]
    holds: Mapping[str, SourceHold]
    delegations: Mapping[VersionRef, Delegation]
    entitlements: Mapping[VersionRef, CustomerEntitlement]


@dataclass
class _State:
    epoch: int = 0
    resources: dict[VersionRef, SourceResource] = field(default_factory=dict)
    proposer: dict[VersionRef, str] = field(default_factory=dict)
    recorded_at: dict[VersionRef, datetime] = field(default_factory=dict)
    lifecycle: dict[VersionRef, str] = field(default_factory=dict)
    paused_from: dict[VersionRef, str] = field(default_factory=dict)
    transitions: dict[VersionRef, list[LifecycleTransition]] = field(default_factory=dict)
    field_policies: dict[VersionRef, FieldPolicy] = field(default_factory=dict)
    current_field: dict[str, VersionRef] = field(default_factory=dict)
    decisions: dict[VersionRef, DecisionEntry] = field(default_factory=dict)
    current_decision: dict[str, VersionRef] = field(default_factory=dict)
    superseded: set[VersionRef] = field(default_factory=set)
    exceptions: dict[str, list[ExceptionCase]] = field(default_factory=dict)
    holds: dict[str, list[SourceHold]] = field(default_factory=dict)
    delegations: dict[VersionRef, Delegation] = field(default_factory=dict)
    current_delegation: dict[str, VersionRef] = field(default_factory=dict)
    entitlements: dict[VersionRef, CustomerEntitlement] = field(default_factory=dict)
    current_entitlement: dict[str, VersionRef] = field(default_factory=dict)


class PolicyRegistry:
    """The sole FUND04 policy authority (in-process; see the module docstring)."""

    def __init__(self, appointments: Mapping[str, frozenset[str]] | None = None) -> None:
        supplied = dict(appointments or {})
        for actor, roles in supplied.items():
            if not roles <= ROLES:
                raise ValueError(f"unknown roles for {actor!r}: {sorted(roles - ROLES)}")
        self._appointments: Final = MappingProxyType(supplied)
        self._lock = threading.Lock()
        # Epochs are per-registry counters: an evaluation is bound to the registry instance.
        self._authority_id: Final = f"policy-registry-{secrets.token_hex(16)}"
        self._s = _State()

    # -- authority -----------------------------------------------------------------------
    def _authority(
        self,
        actor: str,
        roles: frozenset[str],
        now: datetime,
        *,
        act: str | None = None,
        purpose: str | None = None,
        delegable: bool = True,
    ) -> tuple[str, bool]:
        """The first of ``roles`` the actor holds now: ``(role, delegated)``."""
        appointed = self._appointments.get(actor, frozenset())
        for role in sorted(roles & appointed):
            return role, False
        if not delegable:
            raise AuthorityError(f"{actor!r} holds none of {sorted(roles)} by appointment")
        for ref in self._s.current_delegation.values():
            d = self._s.delegations[ref]
            if (
                d.delegate == actor
                and d.role in roles
                and d.current(now)
                and (act is None or act in d.acts)
                and (purpose is None or purpose in d.purposes)
            ):
                return d.role, True
        raise AuthorityError(f"{actor!r} holds none of {sorted(roles)} now")

    def _commit(self) -> int:
        self._s.epoch += 1
        return self._s.epoch

    # -- delegation ----------------------------------------------------------------------
    def record_delegation(self, delegation: Delegation, *, now: datetime) -> int:
        now = aware(now)
        with self._lock:
            d = delegation
            if d.role not in ROLES or d.role in NON_DELEGABLE_ROLES:
                raise AuthorityError(f"role {d.role!r} cannot be delegated")
            if d.role not in self._appointments.get(d.delegator, frozenset()):
                raise AuthorityError("the delegator must hold the role by appointment")
            if d.delegate == d.delegator or not d.rationale.strip():
                raise HistoryError("delegation needs a distinct delegate and a rationale")
            if not d.acts or not d.acts <= set(ACTS) or not d.purposes:
                raise HistoryError("delegation names exact acts and purposes")
            if aware(d.granted_at) < now or d.valid_until() <= d.granted_at:
                raise HistoryError("delegation is prospective with a finite validity")
            self._version(d.ref, d.supersedes, self._s.current_delegation, self._s.delegations)
            if d.supersedes is not None:
                prior = self._s.delegations[d.supersedes]
                if (prior.delegator, prior.delegate, prior.role) != (
                    d.delegator, d.delegate, d.role,
                ):  # fmt: skip
                    raise HistoryError("a delegation version keeps its delegator/delegate/role")
            self._s.delegations[d.ref] = d
            self._s.current_delegation[d.ref.id] = d.ref
            return self._commit()

    def revoke_delegation(self, ref: VersionRef, version: str, *, actor: str, now: datetime) -> int:
        """Revocation is a new version (history kept), by the delegator or an operator."""
        now = aware(now)
        with self._lock:
            current = self._s.delegations.get(self._s.current_delegation.get(ref.id, ref))
            if current is None or current.ref != ref:
                raise HistoryError("revoke the current delegation version")
            if actor != current.delegator:
                self._authority(actor, frozenset({"accountable_operator"}), now)
            revoked = replace(
                current, ref=VersionRef(ref.id, version), supersedes=ref, revoked=True
            )
            self._version(revoked.ref, ref, self._s.current_delegation, self._s.delegations)
            self._s.delegations[revoked.ref] = revoked
            self._s.current_delegation[ref.id] = revoked.ref
            return self._commit()

    @staticmethod
    def _version(
        ref: VersionRef,
        supersedes: VersionRef | None,
        current: Mapping[str, VersionRef],
        store: Mapping[VersionRef, Any],
    ) -> None:
        if ref in store:
            raise HistoryError(f"{ref.id}@{ref.version} is already recorded (immutable)")
        if current.get(ref.id) != supersedes:
            raise HistoryError("a new version must supersede exactly the current version")

    # -- source resources, lifecycle and field policies ----------------------------------
    def record_resource(self, value: Mapping[str, Any], *, actor: str, now: datetime) -> int:
        now = aware(now)
        resource = SourceResource.from_json(value)
        with self._lock:
            self._authority(actor, ROLES, now)
            if resource.ref in self._s.resources:
                raise HistoryError("resource version already recorded (immutable)")
            if resource.lifecycle != "discovered":
                raise HistoryError("a new resource version starts discovered (no carried state)")
            self._s.resources[resource.ref] = resource
            self._s.proposer[resource.ref] = actor
            self._s.recorded_at[resource.ref] = now
            self._s.lifecycle[resource.ref] = "discovered"
            self._s.transitions[resource.ref] = []
            return self._commit()

    def record_transition(
        self, value: Mapping[str, Any], *, now: datetime, reviewer: str | None = None
    ) -> int:
        now = aware(now)
        t = LifecycleTransition.from_json(value)
        with self._lock:
            state = self._s.lifecycle.get(t.resource_ref)
            if state is None:
                raise HistoryError("unknown resource version")
            if t.from_state != state:
                raise HistoryError(f"transition from {t.from_state!r}, current is {state!r}")
            prior = self._s.transitions[t.resource_ref]
            floor = prior[-1].at if prior else self._s.recorded_at[t.resource_ref]
            if t.at > now or t.at < floor:
                raise HistoryError("transition time is the actual recording time (no backdating)")
            # Only narrowing (quarantine, suspension) may be exercised under a delegation; every
            # other transition needs the role by appointment (a delegation's acts/purposes do
            # not scope a lifecycle change).
            role, delegated = self._authority(
                t.actor, self._transition_roles(t, state), now,
                delegable=t.to_state in ("quarantined", "suspended"),
            )  # fmt: skip
            if role != t.delegated_role:
                raise AuthorityError("delegated_role must be the role actually exercised")
            self._transition_guards(t, state, role, delegated, reviewer, now)
            if t.to_state in ("quarantined", "suspended") and state not in BLOCKING_STATES:
                self._s.paused_from[t.resource_ref] = state
            self._s.lifecycle[t.resource_ref] = t.to_state
            prior.append(t)
            return self._commit()

    def _transition_roles(self, t: LifecycleTransition, state: str) -> frozenset[str]:
        if state == "retired":
            raise HistoryError("retired is final for this version; reactivation needs a new one")
        match t.to_state:
            case "quarantined" if state not in ("discovered", "quarantined"):
                return QUARANTINE_ROLES
            case "suspended" if state != "suspended":
                return SUSPEND_ROLES
            case "retired":
                return RETIRE_ROLES
        if state in ("quarantined", "suspended"):
            resume_from = self._s.paused_from[t.resource_ref]
            order = FORWARD_ORDER
            if t.to_state not in order or order.index(t.to_state) > order.index(resume_from):
                raise HistoryError("resume only to a supported prior stage")
            if order.index(t.to_state) <= order.index("rights_reviewed"):
                return frozenset({"source_assessor", "accountable_operator"})
            return frozenset({"accountable_operator"})
        roles = FORWARD_TRANSITIONS.get((state, t.to_state))
        if roles is None:
            raise HistoryError(f"illegal lifecycle transition {state} -> {t.to_state}")
        return roles

    def _transition_guards(
        self,
        t: LifecycleTransition,
        state: str,
        role: str,
        delegated: bool,
        reviewer: str | None,
        now: datetime,
    ) -> None:
        forward = (state, t.to_state) in FORWARD_TRANSITIONS
        proposer = self._s.proposer[t.resource_ref]
        if (
            forward
            and t.to_state != "sampled"
            and t.actor == proposer
            and (delegated or self._appointments.get(t.actor, frozenset()) & AGENT_ROLES)
        ):
            raise AuthorityError("an agent cannot promote the source it proposed")
        if t.to_state == "qualified":
            if reviewer is None or reviewer == t.actor:
                raise AuthorityError("qualification needs a distinct independent reviewer")
            self._authority(reviewer, frozenset({"independent_reviewer"}), now)
        if t.to_state == "active":
            effective = [self._s.decisions.get(v) for v in t.decision_versions]
            if not effective or not all(
                e is not None
                and e.decision.record_state == "effective"
                and e.decision.ref not in self._s.superseded
                and t.resource_ref in e.decision.scope.resource_versions
                and now < e.decision.valid_until()
                for e in effective
            ):
                raise AuthorityError("activation needs a current effective exact-use decision")

    def record_field_policy(self, value: Mapping[str, Any], *, actor: str, now: datetime) -> int:
        now = aware(now)
        policy = FieldPolicy.from_json(value)
        with self._lock:
            # Field policies bind every decision on the resource: appointment only.
            self._authority(actor, DECISION_RECORDING_ROLES, now, delegable=False)
            self._no_self_admission(actor, policy.resource_versions, delegated=False)
            if policy.ref in self._s.field_policies:
                raise HistoryError("field policy version already recorded (immutable)")
            if not policy.resource_versions <= set(self._s.resources):
                raise HistoryError("field policy names an unrecorded resource version")
            self._s.field_policies[policy.ref] = policy
            self._s.current_field[policy.ref.id] = policy.ref
            return self._commit()

    # -- admission decisions and exceptions ----------------------------------------------
    def record_decision(
        self, value: Mapping[str, Any], *, actor: str, purpose_class: str, now: datetime
    ) -> int:
        now = aware(now)
        decision = AdmissionDecision.from_json(value)
        scope = decision.scope
        with self._lock:
            _role, delegated = self._authority(
                actor, DECISION_RECORDING_ROLES, now, act=scope.act, purpose=scope.purpose
            )
            if actor not in (decision.assessor, decision.accountable_operator):
                raise AuthorityError("only the named assessor or operator records a decision")
            if delegated and not scope.channels <= INTERNAL_CHANNELS:
                raise AuthorityError("delegated authority records internal-channel decisions only")
            self._no_self_admission(actor, scope.resource_versions, delegated=delegated)
            if "accountable_operator" not in self._appointments.get(
                decision.accountable_operator, frozenset()
            ):
                raise AuthorityError("the named accountable operator is not appointed")
            if purpose_class not in PURPOSE_CLASSES:
                raise RecordError(f"unknown purpose class {purpose_class!r}")
            if not decision.unresolved_use_ids <= set(UNRESOLVED_USES):
                raise RecordError("unresolved_use_ids must name F1 U01-U06")
            if decision.assessed_at > now or scope.valid_from < now:
                raise HistoryError("decisions are prospective: no backdated effect")
            if not scope.resource_versions <= set(self._s.resources):
                raise HistoryError("decision names an unrecorded resource version")
            if not scope.field_policy_versions <= set(self._s.field_policies):
                raise HistoryError("decision names an unrecorded field policy version")
            self._version(
                decision.ref, decision.supersedes, self._s.current_decision, self._s.decisions
            )
            if decision.supersedes is not None:
                self._s.superseded.add(decision.supersedes)
            self._s.decisions[decision.ref] = DecisionEntry(decision, purpose_class, actor, now)
            self._s.current_decision[decision.ref.id] = decision.ref
            return self._commit()

    def _no_self_admission(
        self, actor: str, resources: frozenset[VersionRef], *, delegated: bool
    ) -> None:
        """An agent (or a delegate) never admits a source it proposed itself."""
        agent = bool(self._appointments.get(actor, frozenset()) & AGENT_ROLES)
        if (agent or delegated) and any(self._s.proposer.get(r) == actor for r in resources):
            raise AuthorityError("an agent cannot admit the source it proposed")

    def record_exception(self, value: Mapping[str, Any], *, actor: str, now: datetime) -> int:
        """Any appointed worker may open an exception; it can only ever withhold."""
        now = aware(now)
        case = ExceptionCase.from_json(value)
        with self._lock:
            history = self._s.exceptions.get(case.id, [])
            if not history:
                self._authority(actor, ROLES, now)
            else:
                self._authority(actor, DECISION_RECORDING_ROLES, now, delegable=False)
                if not history[-1].pending:
                    raise HistoryError("a closed exception is not reopened; open a new one")
                if thaw(case.raw["scope"]) != thaw(history[-1].raw["scope"]):
                    raise HistoryError("an exception keeps its exact scope; open a new one")
                if case.pending and case.state == history[-1].state:
                    raise HistoryError("a new exception version changes its state")
            ref = case.resolution_decision_ref
            if ref is not None and ref not in self._s.decisions:
                raise HistoryError("resolution must name a recorded superseding decision")
            # Only a fully checked write touches state (a refused write leaves nothing behind).
            self._s.exceptions[case.id] = [*history, case]
            return self._commit()

    # -- holds ---------------------------------------------------------------------------
    def install_hold(self, hold: SourceHold, *, now: datetime) -> int:
        now = aware(now)
        with self._lock:
            self._authority(hold.installed_by, QUARANTINE_ROLES, now)
            if hold.id in self._s.holds or not hold.resources or hold.installed_at > now:
                raise HistoryError("a hold is new, names resources and takes effect now")
            if hold.released_at is not None or not hold.acts <= set(ACTS):
                raise HistoryError("a new hold is unreleased with exact acts")
            self._s.holds[hold.id] = [hold]
            return self._commit()

    def release_hold(self, hold_id: str, *, actor: str, now: datetime) -> int:
        now = aware(now)
        with self._lock:
            history = self._s.holds.get(hold_id)
            if not history or history[-1].released_at is not None:
                raise HistoryError("no active hold")
            if history[-1].protected:
                raise AuthorityError("a protected hold is not released by policy authority")
            self._authority(actor, frozenset({"accountable_operator"}), now)
            history.append(replace(history[-1], released_at=now, released_by=actor))
            return self._commit()

    # -- customer entitlements (REQ-POL-0009) --------------------------------------------
    def record_entitlement(
        self, entitlement: CustomerEntitlement, *, actor: str, now: datetime
    ) -> int:
        from .entitlement import entitlement_excess

        now = aware(now)
        e = entitlement
        with self._lock:
            self._authority(actor, frozenset({"accountable_operator"}), now)
            if not e.acts <= CUSTOMER_ACTS or not (e.acts and e.channels and e.resources):
                raise RecordError("entitlement names exact customer acts/channels/resources")
            if e.valid_from < now or e.valid_until <= e.valid_from:
                raise HistoryError("entitlements are prospective with finite validity")
            excess = entitlement_excess(e, self._snapshot(), now)
            if excess:
                raise AuthorityError(f"entitlement broader than upstream decisions: {excess}")
            self._version(e.ref, e.supersedes, self._s.current_entitlement, self._s.entitlements)
            self._s.entitlements[e.ref] = e
            self._s.current_entitlement[e.ref.id] = e.ref
            return self._commit()

    # -- reads ---------------------------------------------------------------------------
    def history(self, kind: str, object_id: str) -> tuple[Any, ...]:
        """Every recorded version of one object, oldest first (nothing is ever removed)."""
        with self._lock:
            s = self._s
            match kind:
                case "decision":
                    return tuple(e for r, e in s.decisions.items() if r.id == object_id)
                case "field_policy":
                    return tuple(p for r, p in s.field_policies.items() if r.id == object_id)
                case "resource":
                    return tuple(p for r, p in s.resources.items() if r.id == object_id)
                case "transitions":
                    return tuple(
                        t for r, ts in s.transitions.items() if r.id == object_id for t in ts
                    )
                case "exception":
                    return tuple(s.exceptions.get(object_id, ()))
                case "hold":
                    return tuple(s.holds.get(object_id, ()))
                case "delegation":
                    return tuple(d for r, d in s.delegations.items() if r.id == object_id)
                case "entitlement":
                    return tuple(e for r, e in s.entitlements.items() if r.id == object_id)
        raise ValueError(f"unknown history kind {kind!r}")

    @property
    def epoch(self) -> int:
        with self._lock:
            return self._s.epoch

    def snapshot(self) -> PolicySnapshot:
        with self._lock:
            return self._snapshot()

    def _snapshot(self) -> PolicySnapshot:
        s = self._s
        return PolicySnapshot(
            authority_id=self._authority_id,
            epoch=s.epoch,
            resources=MappingProxyType(dict(s.resources)),
            lifecycle=MappingProxyType(dict(s.lifecycle)),
            field_policies=MappingProxyType(dict(s.field_policies)),
            current_field_policies=frozenset(s.current_field.values()),
            decisions=MappingProxyType(dict(s.decisions)),
            superseded=frozenset(s.superseded),
            exceptions=MappingProxyType({k: v[-1] for k, v in s.exceptions.items()}),
            holds=MappingProxyType({k: v[-1] for k, v in s.holds.items()}),
            delegations=MappingProxyType(
                {r: s.delegations[r] for r in s.current_delegation.values()}
            ),
            entitlements=MappingProxyType(
                {r: s.entitlements[r] for r in s.current_entitlement.values()}
            ),
        )


__all__ = [
    "NON_DELEGABLE_ROLES",
    "AuthorityError",
    "CustomerEntitlement",
    "DecisionEntry",
    "Delegation",
    "HistoryError",
    "PolicyRegistry",
    "PolicySnapshot",
    "SourceHold",
]
