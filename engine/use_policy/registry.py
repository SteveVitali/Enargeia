"""The sole versioned policy registry: append-only F1 records, delegation, holds, entitlements.

``PolicyRegistry`` holds its authority under one lock in process. Its ``store``
(``durable_records``) keeps every accepted write in PostgreSQL: the F1 records the core schema
holds as validated records (ADR-132) and, for every write, its ``RegistryFact`` in the separate
policy-registry journal (operator decision B71, ADR-219). ``PolicyRegistry.load`` rebuilds a
registry from that journal (a restart, another process) and ``refresh`` catches one up; a stale
registry's write is refused by the journal's epoch compare-and-set, so no two registries fork one
history. The in-process store keeps nothing. Every write:

* comes from an actor holding a *supplied* appointment (``appointments``) or a current
  delegation from such an appointee; the registry never infers an appointment, so the default
  registry has none and can record nothing;
* is append-only: a version is recorded once, never edited or deleted; a new decision version
  must supersede the current one (no forked history); expiry never renews, deletes or creates a
  record;
* advances the policy epoch, so every earlier evaluation becomes stale at the gate.

Collectors and discovery agents can propose resources, execute an approved envelope
(``rights_reviewed -> sampled``) and narrow (quarantine), but cannot record admission
decisions, review, qualify, activate or widen use. A delegated role cannot exceed its
delegation's acts/purposes, cannot be re-delegated, and records internal-channel decisions only.
A decision-recording role is never delegated to a collector or to an actor holding no
appointment, and a collector records no decision under any delegation.

Other write rules: a decision is never reviewed by its assessor or by whoever records it; a
transition is stamped with the recording clock itself; an exception opens pending and is resolved
only by naming a decision recorded after it whose scope covers it; an entitlement is revoked only
by ``revoke_entitlement``, always (a revocation only narrows) and finally (the id is never
re-versioned). These are the authority's provisional readings (operator decision B10, DEFERRALS
D-FUND04-6). See ADR-108.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from copy import copy
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

from . import vocabulary
from .durable_records import (
    IN_PROCESS,
    PolicyWrite,
    RecordStore,
    StoreConflict,
    StoredRecord,
    StoreUnavailable,
)
from .entitlement import entitlement_excess
from .records import (
    AdmissionDecision,
    ExceptionCase,
    FieldPolicy,
    LifecycleTransition,
    RecordError,
    RecordVersion,
    SourceResource,
    aware,
    thaw,
)
from .registry_facts import RegistryFact, SourceIdentity
from .registry_records import (
    CustomerEntitlement,
    DecisionEntry,
    Delegation,
    PolicySnapshot,
    SourceHold,
)
from .vocabulary import (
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

NON_DELEGABLE_ROLES: Final = frozenset({"accountable_operator", "independent_reviewer"})


class AuthorityError(PermissionError):
    """The actor holds no current authority for this write (nothing is recorded)."""


class HistoryError(ValueError):
    """The write would rewrite, fork or backdate history (nothing is recorded)."""


class ReplayRefused(HistoryError):
    """A journal row the live write rules refuse (ADR-222 §2): ``load``/``refresh`` fail whole
    and nothing is applied. ``epoch`` is the row, ``fact`` the recorded ``RegistryFact`` (``None``
    only for a row that never reached replay), ``kind`` its kind and ``reason`` the live rule's
    refusal (ADR-223 §5)."""

    def __init__(
        self, epoch: int, kind: str, reason: str, fact: RegistryFact | None = None
    ) -> None:
        super().__init__(f"journal epoch {epoch} ({kind}) is refused by the live rules: {reason}")
        self.epoch, self.kind, self.reason, self.fact = epoch, kind, reason, fact


class StaleRegistry(HistoryError):
    """The registry cannot confirm it stands at the journal's head (ADR-222 §2). The cause (the
    store's refusal, or the ``ReplayRefused`` of a refresh) is chained as ``__cause__`` and kept
    as ``PolicyRegistry.unavailable_cause`` (ADR-223 §5)."""


# The appointments in force through each epoch (ADR-223 §5): ``(last epoch, appointments)``,
# last epochs strictly increasing; an epoch after the last entry, up to the journal head the
# history was given at, is judged by the current ones; past that head, by nothing (ADR-224 §3).
AppointmentHistory = tuple[tuple[int, Mapping[str, frozenset[str]]], ...]


def _checked_appointments(
    appointments: Mapping[str, frozenset[str]] | None,
) -> Mapping[str, frozenset[str]]:
    supplied = dict(appointments or {})
    for actor, roles in supplied.items():
        if not roles <= ROLES:
            raise ValueError(f"unknown roles for {actor!r}: {sorted(roles - ROLES)}")
    return MappingProxyType(supplied)


class EpochChanged(HistoryError):
    """The write named the policy epoch it was judged at and policy has moved on since
    (``expected_epoch``; nothing is recorded)."""


@dataclass
class _State:
    epoch: int = 0
    resources: dict[RecordVersion, SourceResource] = field(default_factory=dict)
    proposer: dict[RecordVersion, str] = field(default_factory=dict)
    recorded_at: dict[RecordVersion, datetime] = field(default_factory=dict)
    lifecycle: dict[RecordVersion, str] = field(default_factory=dict)
    paused_from: dict[RecordVersion, str] = field(default_factory=dict)
    transitions: dict[RecordVersion, list[LifecycleTransition]] = field(default_factory=dict)
    field_policies: dict[RecordVersion, FieldPolicy] = field(default_factory=dict)
    current_field: dict[str, RecordVersion] = field(default_factory=dict)
    decisions: dict[RecordVersion, DecisionEntry] = field(default_factory=dict)
    current_decision: dict[str, RecordVersion] = field(default_factory=dict)
    superseded: set[RecordVersion] = field(default_factory=set)
    exceptions: dict[str, list[ExceptionCase]] = field(default_factory=dict)
    # Registry write order (the epoch each write committed): a resolution names a decision
    # recorded after its exception opened, whatever their timestamps say.
    decision_epoch: dict[RecordVersion, int] = field(default_factory=dict)
    exception_opened: dict[str, int] = field(default_factory=dict)
    holds: dict[str, list[SourceHold]] = field(default_factory=dict)
    delegations: dict[RecordVersion, Delegation] = field(default_factory=dict)
    current_delegation: dict[str, RecordVersion] = field(default_factory=dict)
    entitlements: dict[RecordVersion, CustomerEntitlement] = field(default_factory=dict)
    current_entitlement: dict[str, RecordVersion] = field(default_factory=dict)
    source_identity: dict[str, frozenset[str]] = field(default_factory=dict)  # resource -> sources

    def copy(self) -> _State:
        """An independent working copy (records are immutable; every container is copied)."""
        new = copy(self)
        for name, value in vars(self).items():
            if isinstance(value, dict):
                setattr(
                    new, name, {k: list(v) if isinstance(v, list) else v for k, v in value.items()}
                )
            elif isinstance(value, set):
                setattr(new, name, set(value))
        return new


class PolicyRegistry:
    """The sole policy authority (see the module docstring).

    ``store`` keeps every accepted write (``durable_records``; ADR-132, ADR-219). A write is
    committed to the in-process state only after the store accepted it, so a write the store
    refuses is refused whole. When the store cannot say whether a write was stored, the registry
    fails closed: it refuses every later write and its ``snapshot`` is ``None`` (an unavailable
    policy source); recovery is a new registry ``load``ed from the store.
    """

    def __init__(
        self,
        appointments: Mapping[str, frozenset[str]] | None = None,
        *,
        store: RecordStore = IN_PROCESS,
    ) -> None:
        self._appointments: Final = _checked_appointments(appointments)
        # Each journal epoch's appointments when they differ from the current ones (``load``'s
        # ``appointment_history``); a replayed write is judged by its own epoch's.
        self._history: AppointmentHistory = ()
        # The journal head ``load`` stood at when the history was given: the history is never
        # applied past it, and while a history is held a later row fails closed (ADR-224 §3).
        self._history_head: int | None = None
        self._replay_epoch: int | None = None
        # Why ``snapshot`` last answered ``None`` (or ``require_fresh`` raised), else ``None``.
        self._cause: BaseException | None = None
        # Every store call (reads included) runs under this one lock: the store's connection is
        # shared and never carries two transactions at once (ADR-223 §1).
        self._lock = threading.Lock()
        # Epochs are per-registry counters: an evaluation is bound to the registry instance.
        self._authority_id: Final = f"policy-registry-{secrets.token_hex(16)}"
        self._store: Final = store
        self._failed = False
        self._s = _State()
        # The thread replaying the journal in ``refresh`` (its writes take no second lock), and
        # the recorded fact the replayed write must reproduce exactly.
        self._replaying: int | None = None
        self._expected: RegistryFact | None = None

    @contextmanager
    def _writing(self) -> Iterator[None]:
        """One write under the lock on a working copy of the state: the copy becomes the state
        only when the write returns (a refused write, or one the store refuses, leaves nothing
        behind)."""
        if self._replaying == threading.get_ident():
            # A replayed write runs inside ``refresh``'s own working copy and lock.
            yield
            return
        with self._lock, self._working_copy():
            yield

    @contextmanager
    def _working_copy(self) -> Iterator[None]:
        """The working copy of one write (the caller holds ``_lock``)."""
        if self._failed:
            raise StoreUnavailable("the record store lost a write's outcome", unknown=True)
        prior = self._s
        self._s = prior.copy()
        try:
            yield
        except BaseException:
            self._s = prior
            raise

    def _appointed(self, actor: str) -> frozenset[str]:
        """The roles ``actor`` holds by appointment for this write: during replay, those in force
        at the replayed row's epoch (``appointment_history``), else the current ones."""
        appointments: Mapping[str, frozenset[str]] = self._appointments
        if self._replay_epoch is not None and self._replaying == threading.get_ident():
            for last, recorded in self._history:
                if self._replay_epoch <= last:
                    appointments = recorded
                    break
        return appointments.get(actor, frozenset())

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
        appointed = self._appointed(actor)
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

    @classmethod
    def load(
        cls,
        appointments: Mapping[str, frozenset[str]] | None = None,
        *,
        store: RecordStore,
        appointment_history: AppointmentHistory | None = None,
    ) -> PolicyRegistry:
        """A registry rebuilt from every write ``store`` keeps (a restart or another process).

        Each journal row is replayed through the live write it records (``_replay``): the same
        appointments, delegations, transition table, independence, time and hold-history rules a
        live write meets, judged at the row's recorded time, and the write must reproduce the row
        exactly. A row is judged by the appointments in force at its epoch: the first entry of
        ``appointment_history`` (``(last epoch, appointments)`` pairs, last epochs strictly
        increasing) whose last epoch is at or after the row's, else this registry's
        ``appointments``; so removing an appointment later never makes the history it
        authorized unloadable (ADR-223 §5). The journal does not record appointments
        (D-OPS04-14): the operator supplies their history. A row those rules refuse fails the
        load (``ReplayRefused`` with its epoch, fact and reason); it never loads as authority
        (ADR-222 §2). New writes are judged by ``appointments`` alone.

        The history is bounded by the journal head it is given at (ADR-224 §3): ``load`` reads
        the head first and refuses (``ValueError``) an entry whose last epoch lies beyond it.
        The history covers exactly the epochs up to that head. A row past it, which another
        process wrote later, is never judged by the history: a later ``refresh`` refuses it
        (``ReplayRefused`` with reason ``appointment_history_not_covering``; ``snapshot`` is
        ``None`` and ``require_fresh`` raises ``StaleRegistry``) until a new ``load`` gives a
        history covering it. Without a history every row is judged by ``appointments``."""
        registry = cls(appointments, store=store)
        history = _checked_history(appointment_history)
        if history:
            read_head = getattr(store, "journal_head", None)
            if read_head is None:
                raise TypeError("an appointment history needs a store that reads its head")
            head = read_head()
            if history[-1][0] > head:
                raise ValueError(
                    f"appointment history covers epoch {history[-1][0]}, beyond the journal "
                    f"head {head}"
                )
            registry._history, registry._history_head = history, head
        registry.refresh()
        return registry

    def refresh(self) -> int:
        """Apply every write the store keeps after this registry's epoch, all or none, and
        return the epoch reached. A journal that skips an epoch, or a row the live rules refuse
        (``ReplayRefused``), is refused and nothing is applied. A store that cannot read its
        journal (for example under a tenant context) raises its own refusal, never an empty
        journal (``durable_records.TenantContextRefused``)."""
        if getattr(self._store, "writes_after", None) is None:
            raise TypeError("this record store keeps no registry journal")
        with self._lock:
            return self._refresh_held()

    def _refresh_held(self) -> int:
        """``refresh`` with ``_lock`` held: the journal read and the replay run under it."""
        read = self._store.writes_after  # type: ignore[attr-defined]
        with self._working_copy():
            self._replaying = threading.get_ident()
            try:
                for epoch, fact in read(self._s.epoch):
                    if epoch != self._s.epoch + 1:
                        raise HistoryError(
                            f"the journal skips from epoch {self._s.epoch} to {epoch}"
                        )
                    if self._history_head is not None and epoch > self._history_head:
                        raise ReplayRefused(
                            epoch, fact.kind, "appointment_history_not_covering", fact
                        )
                    self._replay_epoch = epoch
                    self._replay(fact, epoch)
            finally:
                self._replaying = None
                self._replay_epoch = None
                self._expected = None
            return self._s.epoch

    def _replay(self, fact: RegistryFact, epoch: int) -> None:
        """Re-make one journal row's write through its live method at the recorded time."""
        self._expected = fact
        now, actor = fact.recorded_at, fact.actor
        value = fact.decode()  # a row that is not its kind's record: ``RecordError``
        try:
            if (fact.object_id, fact.version_key) != self._identity(fact.kind, value):
                raise HistoryError(
                    f"{fact.kind} fact {fact.object_id}@{fact.version_key} is out of place"
                )
            match fact.kind:
                case "F1.SourceResource":
                    self.record_resource(thaw(fact.body), actor=actor, now=now)
                case "F1.LifecycleTransition":
                    self.record_transition(thaw(fact.body), now=now, reviewer=fact.reviewer)
                case "F1.FieldPolicy":
                    self.record_field_policy(thaw(fact.body), actor=actor, now=now)
                case "F1.AdmissionDecision":
                    assert fact.purpose_class is not None  # RegistryFact requires it
                    self.record_decision(
                        thaw(fact.body), actor=actor, purpose_class=fact.purpose_class, now=now
                    )
                case "F1.ExceptionCase":
                    self.record_exception(thaw(fact.body), actor=actor, now=now)
                case "registry.SourceHold":
                    if value.released_at is None:
                        self.install_hold(value, now=now)
                    else:
                        self.release_hold(value.id, actor=actor, now=now)
                case "registry.Delegation":
                    if value.revoked:
                        if value.supersedes is None:
                            raise HistoryError("a revocation supersedes a delegation version")
                        self.revoke_delegation(
                            value.supersedes, value.ref.version, actor=actor, now=now
                        )
                    else:
                        self.record_delegation(value, now=now)
                case "registry.CustomerEntitlement":
                    if value.revoked:
                        if value.supersedes is None:
                            raise HistoryError("a revocation supersedes an entitlement version")
                        self.revoke_entitlement(
                            value.supersedes, value.ref.version, actor=actor, now=now
                        )
                    else:
                        self.record_entitlement(value, actor=actor, now=now)
                case "registry.SourceIdentity":
                    self.record_source_identity(
                        value.resource_id, value.source_id, actor=actor, now=now
                    )
        except (AuthorityError, HistoryError, RecordError) as error:
            if isinstance(error, ReplayRefused):
                raise
            raise ReplayRefused(epoch, fact.kind, str(error), fact) from error
        if self._s.epoch != epoch:
            raise ReplayRefused(epoch, fact.kind, "the row was not replayed", fact)

    def _accept(self, fact: RegistryFact, *records: StoredRecord) -> int:
        """Accept a fully checked write: apply its fact to the working copy, then persist. A
        replayed write persists nothing; it must reproduce the journal row exactly."""
        epoch = self._s.epoch + 1
        if self._replaying == threading.get_ident():
            if fact != self._expected:
                raise HistoryError("the live write does not reproduce the journal row")
            self._apply(fact, epoch)
            self._s.epoch = epoch
            return epoch
        self._apply(fact, epoch)
        return self._commit(fact.recorded_at, epoch, fact, records)

    def _fact(
        self,
        kind: str,
        value: Any,
        *,
        actor: str,
        now: datetime,
        purpose_class: str | None = None,
        reviewer: str | None = None,
    ) -> RegistryFact:
        object_id, version_key = self._identity(kind, value)
        body = value.raw if hasattr(value, "raw") else value.to_json()
        return RegistryFact(
            kind, object_id, version_key, body, actor, now,
            purpose_class=purpose_class, reviewer=reviewer,
        )  # fmt: skip

    def _identity(self, kind: str, value: Any) -> tuple[str, str]:
        """A record's identity in the registry's history (``registry_facts``)."""
        s = self._s
        match kind:
            case "F1.LifecycleTransition":
                ref = value.resource_ref
                return ref.id, f"{ref.version}#{len(s.transitions.get(ref, ()))}"
            case "F1.ExceptionCase":
                return value.id, str(len(s.exceptions.get(value.id, ())))
            case "registry.SourceHold":
                return value.id, str(len(s.holds.get(value.id, ())))
            case "registry.SourceIdentity":
                return value.resource_id, value.source_id
        return value.ref.id, value.ref.version

    def _apply(self, fact: RegistryFact, epoch: int) -> None:
        """The one state transition of an accepted write (a live write, or one replayed from
        the journal through its live method). It refuses a fact the current history cannot
        take: a version already recorded, one that does not supersede the current version, a
        transition from another state, or a fact whose identity is not its record's place in
        the history."""
        s, value = self._s, fact.decode()
        if (fact.object_id, fact.version_key) != self._identity(fact.kind, value):
            raise HistoryError(
                f"{fact.kind} fact {fact.object_id}@{fact.version_key} is out of place"
            )
        match fact.kind:
            case "F1.SourceResource":
                if value.ref in s.resources or value.lifecycle != "discovered":
                    raise HistoryError("a resource version is new and starts discovered")
                s.resources[value.ref] = value
                s.proposer[value.ref] = fact.actor
                s.recorded_at[value.ref] = fact.recorded_at
                s.lifecycle[value.ref] = "discovered"
                s.transitions[value.ref] = []
            case "F1.LifecycleTransition":
                state = s.lifecycle.get(value.resource_ref)
                if state is None or value.from_state != state:
                    raise HistoryError(
                        f"transition from {value.from_state!r}, current is {state!r}"
                    )
                if value.to_state in ("quarantined", "suspended") and state not in BLOCKING_STATES:
                    s.paused_from[value.resource_ref] = state
                s.lifecycle[value.resource_ref] = value.to_state
                s.transitions[value.resource_ref].append(value)
            case "F1.FieldPolicy":
                if value.ref in s.field_policies:
                    raise HistoryError("field policy version already recorded (immutable)")
                s.field_policies[value.ref] = value
                s.current_field[value.ref.id] = value.ref
            case "F1.AdmissionDecision":
                self._version(value.ref, value.supersedes, s.current_decision, s.decisions)
                if value.supersedes is not None:
                    s.superseded.add(value.supersedes)
                assert fact.purpose_class is not None  # RegistryFact requires it of a decision
                s.decisions[value.ref] = DecisionEntry(
                    value, fact.purpose_class, fact.actor, fact.recorded_at
                )
                s.current_decision[value.ref.id] = value.ref
                s.decision_epoch[value.ref] = epoch
            case "F1.ExceptionCase":
                s.exceptions[value.id] = [*s.exceptions.get(value.id, []), value]
                s.exception_opened.setdefault(value.id, epoch)
            case "registry.SourceHold":
                # The hold history (a new hold once, then one release of an active hold) is
                # ``install_hold``/``release_hold``'s, which replay runs too (ADR-222 §2).
                s.holds[value.id] = [*s.holds.get(value.id, []), value]
            case "registry.Delegation":
                self._version(value.ref, value.supersedes, s.current_delegation, s.delegations)
                s.delegations[value.ref] = value
                s.current_delegation[value.ref.id] = value.ref
            case "registry.CustomerEntitlement":
                self._version(value.ref, value.supersedes, s.current_entitlement, s.entitlements)
                s.entitlements[value.ref] = value
                s.current_entitlement[value.ref.id] = value.ref
            case "registry.SourceIdentity":
                recorded = s.source_identity.get(value.resource_id, frozenset())
                if value.source_id in recorded:
                    raise HistoryError("this source identity is already recorded")
                s.source_identity[value.resource_id] = recorded | {value.source_id}

    def _commit(
        self,
        now: datetime,
        epoch: int,
        fact: RegistryFact,
        records: tuple[StoredRecord, ...],
    ) -> int:
        """Accept the write: the store keeps its fact and durable records, then the epoch
        advances to ``epoch``."""
        try:
            self._store.persist(PolicyWrite(records, now, fact=fact, epoch=epoch))
        except StoreUnavailable as error:
            if error.unknown and not self._failed:
                self._failed, self._cause = True, error
            raise
        except StoreConflict:
            raise
        except BaseException as error:
            # Any other interruption: fail closed unless the store knows nothing was stored
            # (an exception before any write reached it, ADR-134 §6).
            known = getattr(self._store, "last_outcome_unknown", True) is False
            if not known and not self._failed:
                self._failed, self._cause = True, error
            raise
        self._s.epoch = epoch
        return epoch

    # -- delegation ----------------------------------------------------------------------
    def record_delegation(self, delegation: Delegation, *, now: datetime) -> int:
        now = aware(now)
        with self._writing():
            d = delegation
            if d.role not in ROLES or d.role in NON_DELEGABLE_ROLES:
                raise AuthorityError(f"role {d.role!r} cannot be delegated")
            if d.role not in self._appointed(d.delegator):
                raise AuthorityError("the delegator must hold the role by appointment")
            if d.role in DECISION_RECORDING_ROLES:
                # A collector making a rights judgment is not a delegated assessor (F1 section 5),
                # and an actor with no appointment is nobody the registry knows.
                held = self._appointed(d.delegate)
                if "collector" in held:
                    raise AuthorityError(
                        "a decision-recording role is not delegated to a collector"
                    )
                if not held:
                    raise AuthorityError(
                        "a decision-recording role is delegated only to an appointed delegate"
                    )
            if d.delegate == d.delegator or not d.rationale.strip():
                raise HistoryError("delegation needs a distinct delegate and a rationale")
            if not d.acts or not d.acts <= set(vocabulary.ACTS) or not d.purposes:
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
            return self._accept(self._fact("registry.Delegation", d, actor=d.delegator, now=now))

    def revoke_delegation(
        self, ref: RecordVersion, version: str, *, actor: str, now: datetime
    ) -> int:
        """Revocation is a new version (history kept), by the delegator or an operator."""
        now = aware(now)
        with self._writing():
            current = self._s.delegations.get(self._s.current_delegation.get(ref.id, ref))
            if current is None or current.ref != ref:
                raise HistoryError("revoke the current delegation version")
            if actor != current.delegator:
                self._authority(actor, frozenset({"accountable_operator"}), now)
            revoked = replace(
                current, ref=RecordVersion(ref.id, version), supersedes=ref, revoked=True
            )
            self._version(revoked.ref, ref, self._s.current_delegation, self._s.delegations)
            return self._accept(self._fact("registry.Delegation", revoked, actor=actor, now=now))

    @staticmethod
    def _version(
        ref: RecordVersion,
        supersedes: RecordVersion | None,
        current: Mapping[str, RecordVersion],
        store: Mapping[RecordVersion, Any],
    ) -> None:
        if ref in store:
            raise HistoryError(f"{ref.id}@{ref.version} is already recorded (immutable)")
        if current.get(ref.id) != supersedes:
            raise HistoryError("a new version must supersede exactly the current version")

    # -- source resources, lifecycle and field policies ----------------------------------
    def record_resource(self, value: Mapping[str, Any], *, actor: str, now: datetime) -> int:
        now = aware(now)
        resource = SourceResource.from_json(value)
        with self._writing():
            self._authority(actor, ROLES, now)
            if resource.ref in self._s.resources:
                raise HistoryError("resource version already recorded (immutable)")
            if resource.lifecycle != "discovered":
                raise HistoryError("a new resource version starts discovered (no carried state)")
            fact = self._fact("F1.SourceResource", resource, actor=actor, now=now)
            return self._accept(fact, _stored("F1.SourceResource", resource.ref, resource.raw))

    def record_transition(
        self,
        value: Mapping[str, Any],
        *,
        now: datetime,
        reviewer: str | None = None,
        expected_epoch: int | None = None,
    ) -> int:
        """Record one lifecycle transition. ``expected_epoch`` (optional) makes the write a
        compare-and-set: it is refused (``EpochChanged``) unless policy still stands at the epoch
        the caller judged it at (ADR-141 §5)."""
        now = aware(now)
        t = LifecycleTransition.from_json(value)
        with self._writing():
            if expected_epoch is not None and self._s.epoch != expected_epoch:
                raise EpochChanged("policy changed since the epoch this transition was judged at")
            state = self._s.lifecycle.get(t.resource_ref)
            if state is None:
                raise HistoryError("unknown resource version")
            if t.from_state != state:
                raise HistoryError(f"transition from {t.from_state!r}, current is {state!r}")
            prior = self._s.transitions[t.resource_ref]
            floor = prior[-1].at if prior else self._s.recorded_at[t.resource_ref]
            if t.at != now or t.at < floor:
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
            fact = self._fact(
                "F1.LifecycleTransition", t, actor=t.actor, now=now,
                reviewer=reviewer if t.to_state == "qualified" else None,
            )  # fmt: skip
            return self._accept(fact)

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
            and (delegated or self._appointed(t.actor) & AGENT_ROLES)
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
        with self._writing():
            # Field policies bind every decision on the resource: appointment only.
            self._authority(actor, DECISION_RECORDING_ROLES, now, delegable=False)
            self._no_self_admission(actor, policy.resource_versions, delegated=False)
            if policy.ref in self._s.field_policies:
                raise HistoryError("field policy version already recorded (immutable)")
            if not policy.resource_versions <= set(self._s.resources):
                raise HistoryError("field policy names an unrecorded resource version")
            prior_field = self._s.current_field.get(policy.ref.id)
            return self._accept(
                self._fact("F1.FieldPolicy", policy, actor=actor, now=now),
                _stored("F1.FieldPolicy", policy.ref, policy.raw, head=True, expected=prior_field),
            )

    # -- admission decisions and exceptions ----------------------------------------------
    def record_decision(
        self, value: Mapping[str, Any], *, actor: str, purpose_class: str, now: datetime
    ) -> int:
        now = aware(now)
        decision = AdmissionDecision.from_json(value)
        scope = decision.scope
        with self._writing():
            _role, delegated = self._authority(
                actor, DECISION_RECORDING_ROLES, now, act=scope.act, purpose=scope.purpose
            )
            if actor not in (decision.assessor, decision.accountable_operator):
                raise AuthorityError("only the named assessor or operator records a decision")
            if delegated and "collector" in self._appointed(actor):
                raise AuthorityError("a collector records no decision under a delegation")
            reviewer = decision.reviewer
            if reviewer.known and reviewer.value in (decision.assessor, actor):
                raise AuthorityError("a decision is never reviewed by its assessor or its recorder")
            if delegated and not scope.channels <= INTERNAL_CHANNELS:
                raise AuthorityError("delegated authority records internal-channel decisions only")
            self._no_self_admission(actor, scope.resource_versions, delegated=delegated)
            if "accountable_operator" not in self._appointed(decision.accountable_operator):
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
            stored = _stored(
                "F1.AdmissionDecision", decision.ref, decision.raw, head=True,
                expected=decision.supersedes, supersedes=decision.supersedes,
            )  # fmt: skip
            fact = self._fact(
                "F1.AdmissionDecision", decision, actor=actor, now=now, purpose_class=purpose_class
            )
            return self._accept(fact, stored)

    def _no_self_admission(
        self, actor: str, resources: frozenset[RecordVersion], *, delegated: bool
    ) -> None:
        """An agent (or a delegate) never admits a source it proposed itself."""
        agent = bool(self._appointed(actor) & AGENT_ROLES)
        if (agent or delegated) and any(self._s.proposer.get(r) == actor for r in resources):
            raise AuthorityError("an agent cannot admit the source it proposed")

    def record_exception(self, value: Mapping[str, Any], *, actor: str, now: datetime) -> int:
        """Any appointed worker may open an exception; it can only ever withhold."""
        now = aware(now)
        case = ExceptionCase.from_json(value)
        with self._writing():
            history = self._s.exceptions.get(case.id, [])
            if not history:
                self._authority(actor, ROLES, now)
                if not case.pending:
                    raise HistoryError("an exception opens pending (open or narrowed)")
            else:
                self._authority(actor, DECISION_RECORDING_ROLES, now, delegable=False)
                if not history[-1].pending:
                    raise HistoryError("a closed exception is not reopened; open a new one")
                if thaw(case.raw["scope"]) != thaw(history[-1].raw["scope"]):
                    raise HistoryError("an exception keeps its exact scope; open a new one")
                if case.pending and case.state == history[-1].state:
                    raise HistoryError("a new exception version changes its state")
            ref = case.resolution_decision_ref
            if ref is not None:
                self._resolution_guards(case, ref, now)
            # Only a fully checked write touches state (a refused write leaves nothing behind).
            return self._accept(self._fact("F1.ExceptionCase", case, actor=actor, now=now))

    def _resolution_guards(self, case: ExceptionCase, ref: RecordVersion, now: datetime) -> None:
        """A resolution names a current (unexpired, not superseded) effective decision recorded
        after the exception opened (in registry write order) whose scope covers the exception's:
        every resource version, same act and purpose."""
        entry = self._s.decisions.get(ref)
        if entry is None:
            raise HistoryError("resolution must name a recorded superseding decision")
        if (
            entry.decision.record_state != "effective"
            or ref in self._s.superseded
            or not now < entry.decision.valid_until()
        ):
            raise HistoryError("resolution must name a current effective decision")
        opened = self._s.exception_opened.get(case.id, self._s.epoch + 1)
        if self._s.decision_epoch[ref] <= opened:
            raise HistoryError("resolution must name a decision recorded after the exception")
        scope, covering = case.scope, entry.decision.scope
        if not (
            scope.resource_versions <= covering.resource_versions
            and covering.act == scope.act
            and covering.purpose == scope.purpose
        ):
            raise HistoryError("resolution decision must cover the exception's exact scope")

    # -- holds ---------------------------------------------------------------------------
    def install_hold(self, hold: SourceHold, *, now: datetime) -> int:
        now = aware(now)
        with self._writing():
            self._authority(hold.installed_by, QUARANTINE_ROLES, now)
            if hold.id in self._s.holds or not hold.resources or hold.installed_at > now:
                raise HistoryError("a hold is new, names resources and takes effect now")
            if hold.released_at is not None or not hold.acts <= set(vocabulary.ACTS):
                raise HistoryError("a new hold is unreleased with exact acts")
            return self._accept(
                self._fact("registry.SourceHold", hold, actor=hold.installed_by, now=now)
            )

    def release_hold(self, hold_id: str, *, actor: str, now: datetime) -> int:
        now = aware(now)
        with self._writing():
            history = self._s.holds.get(hold_id)
            if not history or history[-1].released_at is not None:
                raise HistoryError("no active hold")
            if history[-1].protected:
                raise AuthorityError("a protected hold is not released by policy authority")
            self._authority(actor, frozenset({"accountable_operator"}), now)
            released = replace(history[-1], released_at=now, released_by=actor)
            return self._accept(self._fact("registry.SourceHold", released, actor=actor, now=now))

    # -- catalog source identity (ADR-136) -------------------------------------------------
    def record_source_identity(
        self, resource_id: str, source_id: str, *, actor: str, now: datetime
    ) -> int:
        """Record that ``resource_id`` is a recording of the source ``source_id``, as catalog
        identity decided it: every hold naming any resource id joined to it through recorded
        sources then binds it too (``PolicySnapshot.same_source``). A resource id may be
        recorded as several sources (they are joined, never split), so each record only ever
        restricts and any appointed worker may make it (like a hold); a recorded identity is
        never changed or removed here."""
        now = aware(now)
        if type(resource_id) is not str or not resource_id:
            raise HistoryError("a source identity names a resource id")
        if type(source_id) is not str or not source_id:
            raise HistoryError("a source identity names a source id")
        with self._writing():
            self._authority(actor, QUARANTINE_ROLES, now)
            recorded = self._s.source_identity.get(resource_id, frozenset())
            if source_id in recorded:
                raise HistoryError("this source identity is already recorded")
            identity = SourceIdentity(resource_id, source_id)
            return self._accept(
                self._fact("registry.SourceIdentity", identity, actor=actor, now=now)
            )

    # -- customer entitlements (REQ-POL-0009) --------------------------------------------
    def record_entitlement(
        self, entitlement: CustomerEntitlement, *, actor: str, now: datetime
    ) -> int:
        now = aware(now)
        e = entitlement
        with self._writing():
            self._authority(actor, frozenset({"accountable_operator"}), now)
            if e.revoked:
                raise HistoryError("an entitlement is revoked only by revoke_entitlement")
            if any(x.revoked for r, x in self._s.entitlements.items() if r.id == e.ref.id):
                raise HistoryError("revocation is final for this entitlement; re-grant a new id")
            if not e.acts <= CUSTOMER_ACTS or not (e.acts and e.channels and e.resources):
                raise RecordError("entitlement names exact customer acts/channels/resources")
            if e.valid_from < now or e.valid_until <= e.valid_from:
                raise HistoryError("entitlements are prospective with finite validity")
            excess = entitlement_excess(e, self._snapshot(), now)
            if excess:
                raise AuthorityError(f"entitlement broader than upstream decisions: {excess}")
            self._version(e.ref, e.supersedes, self._s.current_entitlement, self._s.entitlements)
            return self._accept(self._fact("registry.CustomerEntitlement", e, actor=actor, now=now))

    def revoke_entitlement(
        self, ref: RecordVersion, version: str, *, actor: str, now: datetime
    ) -> int:
        """Revoke the current entitlement version: a new version superseding it with
        ``revoked`` set and every other field equal (history kept). Only an appointed accountable
        operator revokes. A revocation only narrows, so no upstream comparison runs and it is
        always recordable; it is final, so the id is never re-versioned (ADR-108 §2)."""
        now = aware(now)
        with self._writing():
            self._authority(actor, frozenset({"accountable_operator"}), now, delegable=False)
            current = self._s.entitlements.get(self._s.current_entitlement.get(ref.id, ref))
            if current is None or current.ref != ref:
                raise HistoryError("revoke the current entitlement version")
            if current.revoked:
                raise HistoryError("the entitlement is already revoked (revocation is final)")
            revoked = replace(
                current, ref=RecordVersion(ref.id, version), supersedes=ref, revoked=True
            )
            self._version(revoked.ref, ref, self._s.current_entitlement, self._s.entitlements)
            return self._accept(
                self._fact("registry.CustomerEntitlement", revoked, actor=actor, now=now)
            )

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

    def snapshot(self) -> PolicySnapshot | None:
        """The current policy, or ``None`` when it cannot be served: the registry failed closed
        (see the class), or it cannot stand at its journal's head.

        Freshness (ADR-222 §2): before serving, a registry whose store keeps a journal
        (``journal_head``) reads the head; behind it, the registry refreshes first (another
        process wrote). A head that cannot be read, or a refresh that fails, is an unavailable
        policy source (``None``), never the stale state. A store without a journal
        (``IN_PROCESS``) is a single-process registry: its state is the whole history."""
        with self._lock:
            if not self._fresh_held():
                return None
            return self._snapshot()

    def require_fresh(self) -> int:
        """The epoch after confirming the registry stands at its journal's head (refreshing
        first); ``StaleRegistry`` when it cannot, its cause chained."""
        with self._lock:
            if not self._fresh_held():
                raise StaleRegistry(
                    f"the registry cannot confirm the journal's head: {self._cause!r}"
                ) from self._cause
            return self._s.epoch

    @property
    def unavailable_cause(self) -> BaseException | None:
        """Why the last ``snapshot`` answered ``None`` (or ``require_fresh`` raised): the store's
        refusal, a refresh's ``ReplayRefused``, or the lost outcome that failed the registry
        closed; ``None`` once it serves again (ADR-223 §5)."""
        with self._lock:
            return self._cause

    def _fresh_held(self) -> bool:
        """Whether the registry stands at its journal's head (refreshing first), ``_lock`` held:
        the head read, the refresh and the snapshot are one critical section, so no store call
        of a reader ever shares the connection with a write (ADR-223 §1)."""
        if self._failed:
            # Failed closed: the store is not asked again.
            self._cause = self._cause or StoreUnavailable(
                "the record store lost a write's outcome", unknown=True
            )
            return False
        head = getattr(self._store, "journal_head", None)
        if head is None:
            self._cause = None
            return True
        try:
            if head() != self._s.epoch:
                self._refresh_held()
                if head() != self._s.epoch:
                    raise StaleRegistry("the journal moved during the refresh")
        except Exception as error:
            self._cause = error
            return False
        self._cause = None
        return True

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
            source_identity=MappingProxyType(dict(s.source_identity)),
            activations=MappingProxyType(
                {
                    r: tuple(s.transitions[r][-1].decision_versions)
                    for r, state in s.lifecycle.items()
                    if state == "active"
                }
            ),
        )


def _checked_history(history: AppointmentHistory | None) -> AppointmentHistory:
    """``appointment_history`` checked: last epochs positive and strictly increasing, each
    entry's appointments of known roles."""
    out: list[tuple[int, Mapping[str, frozenset[str]]]] = []
    for last, appointments in history or ():
        if type(last) is not int or last < 1 or (out and last <= out[-1][0]):
            raise ValueError("appointment history epochs are positive and strictly increase")
        out.append((last, _checked_appointments(appointments)))
    return tuple(out)


def _stored(
    record_type: str,
    ref: RecordVersion,
    body: Mapping[str, Any],
    *,
    head: bool = False,
    expected: RecordVersion | None = None,
    supersedes: RecordVersion | None = None,
) -> StoredRecord:
    """The durable form of one record a write created (``durable_records``)."""
    return StoredRecord(
        record_type, ref.id, ref.version, body, head=head,
        expected_head=None if expected is None else expected.version,
        supersedes=None if supersedes is None else supersedes.version,
    )  # fmt: skip


__all__ = [
    "NON_DELEGABLE_ROLES",
    "AppointmentHistory",
    "AuthorityError",
    "HistoryError",
    "PolicyRegistry",
    "ReplayRefused",
    "StaleRegistry",
]
