"""The ontology registry: immutable module versions under a guarded lifecycle, per realm.

One ``OntologyRegistry`` holds, for each realm, the registered modules: every immutable version
(append-only, identified by its ``logical-artifact/1`` digest), every review and the lifecycle
history. The registry is tenantless within its realm: an ontology module is shared engine
meaning, not tenant data (an arbitrary customer ontology editor is excluded, charter §3.3); who
may read or change it is decided by the caller's current grant before the registry is reached.

Lifecycle (ADR-122 §4, corrected by ADR-124 §§1-2): ``create`` registers a new module's first
version (``draft``); ``revise`` appends a version whose parent is exactly the current head
(``draft``; the previous active version keeps serving); ``review`` records a reviewer's decision
on the exact head: only a reviewer who is not its author, against the published rubric and the
exact computed impact (``approve`` → ``reviewed``; ``reject``/``request_changes`` → ``draft``;
``abstain`` records only); ``activate`` makes the exact reviewed head (or a suspended version)
active, superseding the previous active version, only for an activator who is neither its author
nor any principal who evaluated it (approved, rejected or requested changes), citing exactly its
approving review and impact, with every dependency active, no held family, a breaking change
declared, and no breaking change to a version another active module pins (``dependents_active``);
``suspend`` and ``retire`` act on the exact active version or head. A superseded version that an
active dependent pins exactly keeps serving that dependent: its types resolve through the
dependent's predicates (``ResolvedPredicate.pinned_types``), never on their own. Retirement is
final. Each refusal is a ``RegistryRefusal`` made before any change; nothing here activates a
source, profile, schedule or entitlement.

Module-family checks (ADR-235 §4): ``register_family_check(family, module_ids, check)`` lets the
owner of a module family (e.g. ``engine.workload_profiles`` for the NYC type modules) add its
exact conformance check for those module ids. ``create`` and ``revise`` then run it, after the
signature checks pass, on every version of those modules, whichever caller or route submits it
(the library and the ONT-REG routes share the one path). The registry owns the seam and never
depends on a family owner; a check registers once, before any version of its modules exists.

Process-local: the registry is held in memory under one lock. A restart-safe store behind the
same interface is owed (D-FUND05-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from types import MappingProxyType
from typing import Final

from engine.codec import JsonValue, encode

from .compatibility import (
    BREAKING,
    Compatibility,
    ConsumerFit,
    ConsumerRequirement,
    Incompatibility,
    check_consumer,
    classify,
    declaration_problem,
)
from .conformance import ResolvedPredicate
from .signatures import (
    ContractRef,
    DependencyTypes,
    ModuleVersion,
    OntologyError,
    Problem,
    TypeSignature,
    signature_problems,
    version_digest,
    version_ref,
)
from .vocabulary import (
    ACTIVE,
    BREAKING_MIGRATION,
    DRAFT,
    E201_CONTRACTS,
    HELD_HORIZONS,
    IMPACT_KIND,
    RETIRED,
    REVIEW_DECISIONS,
    REVIEW_KIND,
    REVIEWED,
    RUBRIC_KIND,
    SUPERSEDED,
    SUSPENDED,
)

# The published review rubric every module review cites (B201 §7 ONT-C01).
RUBRIC_TEXT: Final = (
    "Module/type/predicate review: exact schema and signature diff, dependency graph, incompatible "
    "consumers and history; reject unknown signatures or version mismatch. A new compatible module "
    "leaves existing answers intact; an incompatible change cannot silently activate."
)


def _digest(value: JsonValue) -> str:
    return hashlib.sha256(encode(value)).hexdigest()


REVIEW_RUBRIC: Final = ContractRef(
    E201_CONTRACTS, RUBRIC_KIND, "ont-c01-module-review", "1", _digest({"rubric": RUBRIC_TEXT})
)
ACTIONS: Final = ("activate", "suspend", "retire")
# The review decisions that evaluate a version (E201 x-semantic-guards: independent author,
# evaluator and approver): none of their reviewers may activate it (ADR-124 §2).
EVALUATING_DECISIONS: Final = ("approve", "reject", "request_changes")

# A module family's conformance check: every problem of a version of one of its modules, given
# the registry's resolver of exact dependency versions (ADR-235 §4).
ModuleFamilyCheck = Callable[[ModuleVersion, DependencyTypes], list[Problem]]


class RegistryRefusal(OntologyError):
    """A refusal before any change. ``kind`` is ``absent``, ``conflict``, ``forbidden`` or
    ``invalid``; ``problems`` locate an invalid document."""

    def __init__(self, kind: str, code: str, problems: Sequence[Problem] = ()) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code, self.problems = kind, code, tuple(problems)


@dataclass(frozen=True, slots=True)
class VersionRecord:
    sequence: int
    digest: str
    version: ModuleVersion
    author_id: str
    command_id: str
    recorded_at: datetime

    @property
    def ref(self) -> ContractRef:
        return version_ref(self.version, self.digest)


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    review_id: str
    candidate: ContractRef
    decision: str
    reviewer_id: str
    rubric_ref: ContractRef
    impact_ref: ContractRef
    readout_refs: tuple[ContractRef, ...]
    remaining_obligation_refs: tuple[ContractRef, ...]
    command_id: str
    recorded_at: datetime

    @property
    def ref(self) -> ContractRef:
        # The reviewer is bound through the review's own command (a server identifier served only
        # in the reviewer's own receipt), never its principal ID: a served digest must not confirm
        # a guessed reviewer (ADR-124 §6).
        body: JsonValue = {
            "review_id": self.review_id,
            "candidate": self.candidate.to_json(),
            "decision": self.decision,
            "command_id": self.command_id,
            "impact": self.impact_ref.to_json(),
        }
        return ContractRef(E201_CONTRACTS, REVIEW_KIND, self.review_id, "1", _digest(body))


@dataclass(frozen=True, slots=True)
class Event:
    """One lifecycle history entry of a module."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: ContractRef | None
    after: ContractRef | None
    command_id: str
    evidence: tuple[ContractRef, ...]


@dataclass(frozen=True, slots=True)
class ModuleState:
    """An immutable snapshot of one module."""

    module_id: str
    versions: tuple[VersionRecord, ...]
    states: MappingProxyType[str, str] = field(repr=False)
    reviews: tuple[ReviewRecord, ...]
    events: tuple[Event, ...]

    @property
    def head(self) -> VersionRecord:
        return self.versions[-1]

    @property
    def lifecycle(self) -> str:
        return self.states[self.head.version.version]

    @property
    def retired(self) -> bool:
        return self.lifecycle == RETIRED

    @property
    def active(self) -> VersionRecord | None:
        return next((v for v in self.versions if self.states[v.version.version] == ACTIVE), None)

    @property
    def serving(self) -> VersionRecord | None:
        """The version consumers were last served: the active one, else a suspended one."""
        found = [v for v in self.versions if self.states[v.version.version] in (ACTIVE, SUSPENDED)]
        return found[-1] if found else None

    def record(self, ref: ContractRef) -> VersionRecord | None:
        """The registered version ``ref`` names exactly (kind, id, version and digest)."""
        return next((v for v in self.versions if v.ref == ref), None)

    def state_of(self, record: VersionRecord) -> str:
        return self.states[record.version.version]

    def evaluators(self, record: VersionRecord) -> frozenset[str]:
        """Every principal who evaluated ``record``: recorded an approval, a rejection or a
        request for changes of that exact version (an abstention evaluates nothing)."""
        return frozenset(
            r.reviewer_id
            for r in self.reviews
            if r.candidate == record.ref and r.decision in EVALUATING_DECISIONS
        )

    def approval(self, record: VersionRecord) -> ReviewRecord | None:
        """The approving review in force for ``record``: its latest approve with no later
        reject or request for changes."""
        found = None
        for review in self.reviews:
            if review.candidate != record.ref:
                continue
            if review.decision == "approve":
                found = review
            elif review.decision in ("reject", "request_changes"):
                found = None
        return found

    @property
    def etag(self) -> str:
        """The transport head: changes with every version, review and lifecycle event."""
        return _digest(
            {
                "head": self.head.digest,
                "states": [[k, v] for k, v in sorted(self.states.items())],
                "reviews": len(self.reviews),
                "events": len(self.events),
            }
        )[:32]


@dataclass
class _Module:
    module_id: str
    versions: list[VersionRecord] = field(default_factory=list)
    states: dict[str, str] = field(default_factory=dict)
    reviews: list[ReviewRecord] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)

    def snapshot(self) -> ModuleState:
        return ModuleState(
            self.module_id,
            tuple(self.versions),
            MappingProxyType(dict(self.states)),
            tuple(self.reviews),
            tuple(self.events),
        )


def impact(
    state: ModuleState, candidate: VersionRecord, action: str
) -> tuple[ContractRef, Compatibility]:
    """The exact impact a reviewer or operator sees before ``action`` on ``candidate``: its
    compatibility with the version it would supersede (the one consumers were last served: active
    or suspended), as a digest-bound ref."""
    active = state.serving
    base = None if active is None or active.ref == candidate.ref else active
    compatibility = classify(None if base is None else base.version, candidate.version)
    if base is None and active is not None:  # the candidate itself is active: no change
        compatibility = Compatibility("unchanged", ())
    document: JsonValue = {
        "module_id": state.module_id,
        "action": action,
        "candidate": [candidate.version.version, candidate.digest],
        "base": None if base is None else [base.version.version, base.digest],
        "classification": compatibility.classification,
        "changes": [[c.subject, c.change, c.breaking] for c in compatibility.changes],
    }
    digest = _digest(document)
    ref = ContractRef(
        E201_CONTRACTS, IMPACT_KIND, f"impact:{digest[:32]}", candidate.version.version, digest
    )
    return ref, compatibility


def review_blockers(state: ModuleState, actor_id: str) -> list[str]:
    """Why ``actor_id`` may not review the head now (empty: reviewable)."""
    if state.retired:
        return ["module_retired"]
    out = []
    if state.lifecycle not in (DRAFT, REVIEWED):
        out.append("head_not_reviewable")
    if state.head.author_id == actor_id:
        out.append("independent_review_required")
    return out


def activation_target(state: ModuleState) -> VersionRecord:
    """The version ``activate`` acts on: the head once it is reviewed, else a suspended version
    (its reactivation), else the head."""
    if state.state_of(state.head) == REVIEWED:
        return state.head
    return state.serving or state.head


def activation_blockers(
    state: ModuleState,
    candidate: VersionRecord,
    actor_id: str,
    dependency_active: Callable[[ContractRef], bool],
    pinned: Callable[[ContractRef], bool],
) -> list[str]:
    """Why ``actor_id`` may not activate ``candidate`` now (empty: it may);
    ``dependency_active`` answers whether a dependency's exact version is active, ``pinned``
    whether another module's active version depends on that exact version (directly or through
    the versions it pins)."""
    if state.retired:
        return ["module_retired"]
    out = []
    current = state.state_of(candidate)
    if current not in (REVIEWED, SUSPENDED) or state.approval(candidate) is None:
        out.append("review_required")
    if candidate.author_id == actor_id:
        out.append("independent_activation_required")
    if actor_id in state.evaluators(candidate):
        out.append("independent_approval_required")
    if HELD_HORIZONS & set(candidate.version.horizon_ids):
        out.append("horizon_held")
    if any(not dependency_active(dep) for dep in candidate.version.dependency_refs):
        out.append("dependency_not_active")
    _, compatibility = impact(state, candidate, "activate")
    if (
        compatibility.classification == BREAKING
        and candidate.version.compatibility_plan_ref.kind != BREAKING_MIGRATION
    ):
        out.append("undeclared_breaking_change")
    superseded = state.serving
    if (
        compatibility.classification == BREAKING
        and superseded is not None
        and superseded.ref != candidate.ref
        and pinned(superseded.ref)
    ):
        # A breaking successor would change the meaning an active dependent pins: refused while
        # any pins it (a compatible one leaves the pinned version serving them, ADR-124 §1).
        out.append("dependents_active")
    return out


class OntologyRegistry:
    """The process-local registry of every realm's modules (module docstring)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._realms: dict[str, dict[str, _Module]] = {}
        self._family_checks: dict[str, tuple[str, ModuleFamilyCheck]] = {}

    # --- module-family checks ---------------------------------------------------------------

    def register_family_check(
        self, family: str, module_ids: Iterable[str], check: ModuleFamilyCheck
    ) -> None:
        """Run ``check`` on every version of ``module_ids`` that ``create`` or ``revise`` is
        given (module docstring). Refused when a module id is already checked or already holds a
        version in any realm (a check never applies to versions registered before it)."""
        ids = tuple(module_ids)
        if (
            type(family) is not str
            or not family
            or not ids
            or any(type(i) is not str or not i for i in ids)
            or len(set(ids)) != len(ids)
            or not callable(check)
        ):
            raise RegistryRefusal("invalid", "family_check_form")
        with self._lock:
            if any(i in self._family_checks for i in ids):
                raise RegistryRefusal("conflict", "family_check_registered")
            if any(i in modules for modules in self._realms.values() for i in ids):
                raise RegistryRefusal("conflict", "family_module_registered")
            for i in ids:
                self._family_checks[i] = (family, check)

    def family_of(self, module_id: str) -> str | None:
        """The module family whose check covers ``module_id`` (``None``: none)."""
        with self._lock:
            found = self._family_checks.get(module_id)
            return None if found is None else found[0]

    # --- reads ----------------------------------------------------------------------------

    def module(self, realm: str, module_id: str) -> ModuleState | None:
        with self._lock:
            found = self._realms.get(realm, {}).get(module_id)
            return None if found is None else found.snapshot()

    def modules(self, realm: str) -> tuple[ModuleState, ...]:
        """Every module of ``realm`` in module-id order."""
        with self._lock:
            realm_modules = self._realms.get(realm, {})
            return tuple(realm_modules[k].snapshot() for k in sorted(realm_modules))

    def resolve(self, realm: str, ref: ContractRef) -> ModuleVersion | None:
        """The registered version ``ref`` names exactly (``None``: no such version)."""
        state = self.module(realm, ref.id)
        record = None if state is None else state.record(ref)
        return None if record is None else record.version

    def resolve_type(self, realm: str, type_ref_id: str, version: str) -> TypeSignature | None:
        """The type a D201 ``TypeRef`` names (``<module_id>/<type_id>`` at a module version), only
        while that exact version is active (a draft, superseded or retired version types nothing
        canonical on its own; a superseded version an active dependent pins types only through
        that dependent's predicates: ``ResolvedPredicate.pinned_types``)."""
        found = self._by_version(realm, type_ref_id, version)
        if found is None or found[0].state_of(found[1]) != ACTIVE:
            return None
        return found[1].version.type(found[2])

    def resolve_predicate(
        self, realm: str, predicate_ref_id: str, version: str
    ) -> ResolvedPredicate | None:
        """The predicate a D201 ``PredicateRef`` names, with its module version and whether that
        exact version is active now."""
        found = self._by_version(realm, predicate_ref_id, version)
        if found is None:
            return None
        state, record, name = found
        predicate = record.version.predicate(name)
        if predicate is None:
            return None
        with self._lock:
            pins = self._pinned_types_locked(realm, record.version)
        return ResolvedPredicate(
            record.version, record.ref, predicate, state.state_of(record) == ACTIVE, pins
        )

    def _by_version(
        self, realm: str, qualified: str, version: str
    ) -> tuple[ModuleState, VersionRecord, str] | None:
        if qualified.count("/") != 1:
            return None
        module_id, name = qualified.split("/")
        state = self.module(realm, module_id)
        if state is None:
            return None
        record = next((v for v in state.versions if v.version.version == version), None)
        return None if record is None else (state, record, name)

    def is_active(self, realm: str, ref: ContractRef) -> bool:
        state = self.module(realm, ref.id)
        record = None if state is None else state.record(ref)
        return record is not None and state is not None and state.state_of(record) == ACTIVE

    def is_pinned(self, realm: str, ref: ContractRef) -> bool:
        """Whether another module's active version depends on exactly ``ref`` (directly or
        through the exact versions it pins)."""
        with self._lock:
            return ref in self._pinned_locked(realm)

    def is_served(self, realm: str, ref: ContractRef) -> bool:
        """Whether exactly ``ref`` serves answers now: active, or superseded and pinned by an
        active dependent (a compatible successor leaves the dependent's answers intact)."""
        with self._lock:
            state = self._state_locked(realm, ref)
            return state == ACTIVE or (state == SUPERSEDED and ref in self._pinned_locked(realm))

    def consumer(
        self, realm: str, requirement: ConsumerRequirement
    ) -> ConsumerFit | Incompatibility:
        """Whether this realm's registry serves a consumer built against ``requirement``."""
        state = self.module(realm, requirement.module_id)
        if state is None:
            return Incompatibility("module_unknown", requirement.module_id, "not registered")
        versions = {(r.version.module_id, r.version.version): (r.digest, r.version)
                    for r in state.versions}  # fmt: skip
        active = state.active
        return check_consumer(
            requirement,
            {state.module_id: state.lifecycle},
            versions,
            {} if active is None else {state.module_id: (active.digest, active.version)},
        )

    # --- commands -------------------------------------------------------------------------

    def create(
        self, realm: str, version: ModuleVersion, author_id: str, command_id: str, now: datetime
    ) -> VersionRecord:
        """Register a new module's first version (``draft``)."""
        with self._lock:
            if version.module_id in self._realms.get(realm, {}):
                raise RegistryRefusal("conflict", "module_exists")
            if version.parent_ref is not None:
                raise RegistryRefusal(
                    "invalid", "parent_not_allowed", [Problem("/parent_ref", "parent_not_allowed")]
                )
            self._check(realm, None, version)
            modules = self._realms.setdefault(realm, {})
            module = _Module(version.module_id)
            record = self._append(module, version, author_id, command_id, now, "created")
            modules[version.module_id] = module
            return record

    def revise(
        self,
        realm: str,
        module_id: str,
        version: ModuleVersion,
        author_id: str,
        command_id: str,
        now: datetime,
    ) -> VersionRecord:
        """Append a version whose parent is exactly the current head (``draft``)."""
        with self._lock:
            module = self._module(realm, module_id)
            if version.module_id != module_id:
                raise RegistryRefusal(
                    "invalid", "module_id_differs", [Problem("/module_id", "module_id_differs")]
                )
            if module.states[module.versions[-1].version.version] == RETIRED:
                raise RegistryRefusal("conflict", "module_retired")
            if version.parent_ref != module.versions[-1].ref:
                raise RegistryRefusal("conflict", "head_differs")
            if version.version in module.states:
                raise RegistryRefusal("conflict", "version_exists")
            self._check(realm, module.versions[-1].version, version)
            return self._append(module, version, author_id, command_id, now, "revised")

    def review(
        self,
        realm: str,
        module_id: str,
        candidate: ContractRef,
        decision: str,
        reviewer_id: str,
        evidence: tuple[ContractRef, ContractRef, tuple[ContractRef, ...], tuple[ContractRef, ...]],
        command_id: str,
        now: datetime,
    ) -> ReviewRecord:
        """Record one independent review of the exact head. ``evidence`` is the cited
        ``(rubric, impact, readouts, remaining obligations)``."""
        rubric, impact_ref, readouts, remaining = evidence
        if decision not in REVIEW_DECISIONS:
            raise RegistryRefusal("invalid", "decision", [Problem("/input/decision", "enum")])
        with self._lock:
            module = self._module(realm, module_id)
            state = module.snapshot()
            if candidate != state.head.ref:
                raise RegistryRefusal("conflict", "head_differs")
            blockers = review_blockers(state, reviewer_id)
            if "independent_review_required" in blockers:
                raise RegistryRefusal("forbidden", "independent_review_required")
            if blockers:
                raise RegistryRefusal("conflict", blockers[0])
            self._require_evidence(state, state.head, "activate", rubric, impact_ref)
            review = ReviewRecord(
                f"review-{len(module.reviews) + 1}", candidate, decision, reviewer_id, rubric,
                impact_ref, readouts, remaining, command_id, now,
            )  # fmt: skip
            module.reviews.append(review)
            before = module.states[state.head.version.version]
            after = {"approve": REVIEWED, "reject": DRAFT, "request_changes": DRAFT}.get(
                decision, before
            )
            module.states[state.head.version.version] = after
            self._event(module, now, reviewer_id, f"review: {decision}", candidate, candidate,
                        command_id, (review.ref, impact_ref))  # fmt: skip
            return review

    def activate(
        self,
        realm: str,
        module_id: str,
        candidate: ContractRef,
        actor_id: str,
        evidence: tuple[ContractRef, ContractRef, tuple[ContractRef, ...]],
        command_id: str,
        now: datetime,
    ) -> VersionRecord:
        """Activate the exact reviewed head or suspended version (``evidence``: the cited
        ``(rubric, impact, readouts)``; the readouts must be exactly its approving review)."""
        rubric, impact_ref, readouts = evidence
        with self._lock:
            module = self._module(realm, module_id)
            state = module.snapshot()
            target = activation_target(state)
            if candidate != target.ref:
                raise RegistryRefusal("conflict", "candidate_differs")
            pinned = self._pinned_locked(realm)
            blockers = activation_blockers(
                state,
                target,
                actor_id,
                lambda ref: self._active_locked(realm, ref),
                lambda ref: ref in pinned,
            )
            for independence in (
                "independent_activation_required",
                "independent_approval_required",
            ):
                if independence in blockers:
                    raise RegistryRefusal("forbidden", independence)
            if blockers:
                raise RegistryRefusal("conflict", blockers[0])
            approval = state.approval(target)
            if approval is None or readouts != (approval.ref,):
                raise RegistryRefusal("conflict", "review_differs")
            # A first activation cites the very impact its reviewer approved; a suspended
            # version's reactivation restores what consumers were served (its impact is
            # "unchanged") under the approval in force.
            first = state.state_of(target) == REVIEWED
            if first and approval.impact_ref != impact_ref:
                raise RegistryRefusal("conflict", "impact_differs")
            self._require_evidence(state, target, "activate", rubric, impact_ref)
            previous = state.serving
            if previous is not None and previous.ref != target.ref:
                module.states[previous.version.version] = SUPERSEDED
            module.states[target.version.version] = ACTIVE
            self._event(module, now, actor_id, "activate",
                        None if previous is None else previous.ref, target.ref, command_id,
                        (approval.ref, impact_ref))  # fmt: skip
            return target

    def suspend(
        self,
        realm: str,
        module_id: str,
        candidate: ContractRef,
        actor_id: str,
        evidence: tuple[ContractRef, ContractRef],
        command_id: str,
        now: datetime,
    ) -> VersionRecord:
        """Suspend the exact active version (``evidence``: the cited ``(rubric, impact)``)."""
        with self._lock:
            module = self._module(realm, module_id)
            state = module.snapshot()
            if state.retired:
                raise RegistryRefusal("conflict", "module_retired")
            active = state.active
            if active is None:
                raise RegistryRefusal("conflict", "no_active_version")
            if candidate != active.ref:
                raise RegistryRefusal("conflict", "candidate_differs")
            if self._dependents_locked(realm, module_id):
                raise RegistryRefusal("conflict", "dependents_active")
            self._require_evidence(state, active, "suspend", *evidence)
            module.states[active.version.version] = SUSPENDED
            self._event(module, now, actor_id, "suspend", active.ref, active.ref, command_id,
                        (evidence[1],))  # fmt: skip
            return active

    def retire(
        self,
        realm: str,
        module_id: str,
        candidate: ContractRef,
        actor_id: str,
        evidence: tuple[ContractRef, ContractRef],
        command_id: str,
        now: datetime,
    ) -> VersionRecord:
        """Retire the module for good, naming its exact head (``evidence``: rubric, impact)."""
        with self._lock:
            module = self._module(realm, module_id)
            state = module.snapshot()
            if state.retired:
                raise RegistryRefusal("conflict", "module_retired")
            if candidate != state.head.ref:
                raise RegistryRefusal("conflict", "head_differs")
            if self._dependents_locked(realm, module_id):
                raise RegistryRefusal("conflict", "dependents_active")
            self._require_evidence(state, state.head, "retire", *evidence)
            for name in module.states:
                module.states[name] = RETIRED
            self._event(module, now, actor_id, "retire", state.head.ref, None, command_id,
                        (evidence[1],))  # fmt: skip
            return state.head

    def dependents(self, realm: str, module_id: str) -> tuple[str, ...]:
        """The modules whose active version depends on ``module_id`` (they keep it serving:
        it is neither suspended nor retired while any exists)."""
        with self._lock:
            return self._dependents_locked(realm, module_id)

    # --- internals ------------------------------------------------------------------------

    def _dependents_locked(self, realm: str, module_id: str) -> tuple[str, ...]:
        found = []
        for other in self._realms.get(realm, {}).values():
            active = next(
                (v for v in other.versions if other.states[v.version.version] == ACTIVE), None
            )
            if active is not None and any(
                d.id == module_id for d in active.version.dependency_refs
            ):
                found.append(other.module_id)
        return tuple(sorted(found))

    def _module(self, realm: str, module_id: str) -> _Module:
        module = self._realms.get(realm, {}).get(module_id)
        if module is None:
            raise RegistryRefusal("absent", "module_absent")
        return module

    def _state_locked(self, realm: str, ref: ContractRef) -> str | None:
        module = self._realms.get(realm, {}).get(ref.id)
        record = (
            None if module is None else next((v for v in module.versions if v.ref == ref), None)
        )
        return None if module is None or record is None else module.states[record.version.version]

    def _active_locked(self, realm: str, ref: ContractRef) -> bool:
        return self._state_locked(realm, ref) == ACTIVE

    def _record_locked(self, realm: str, ref: ContractRef) -> VersionRecord | None:
        module = self._realms.get(realm, {}).get(ref.id)
        return None if module is None else next((v for v in module.versions if v.ref == ref), None)

    def _closure_locked(self, realm: str, roots: Sequence[ContractRef]) -> list[VersionRecord]:
        """The registered, unretired exact versions ``roots`` name and, transitively, the exact
        versions those pin, in first-reached order."""
        found: list[VersionRecord] = []
        seen: set[ContractRef] = set()
        queue = list(roots)
        while queue:
            ref = queue.pop(0)
            if ref in seen:
                continue
            seen.add(ref)
            record = self._record_locked(realm, ref)
            if record is None or self._state_locked(realm, ref) == RETIRED:
                continue
            found.append(record)
            queue.extend(record.version.dependency_refs)
        return found

    def _pinned_locked(self, realm: str) -> frozenset[ContractRef]:
        """Every exact version an active module version pins, directly or transitively."""
        roots = [
            dep
            for module in self._realms.get(realm, {}).values()
            for version in module.versions
            if module.states[version.version.version] == ACTIVE
            for dep in version.version.dependency_refs
        ]
        return frozenset(r.ref for r in self._closure_locked(realm, roots))

    def _pinned_types_locked(
        self, realm: str, version: ModuleVersion
    ) -> MappingProxyType[tuple[str, str], TypeSignature]:
        """The types of the exact versions ``version`` pins (transitively), by D201 ``TypeRef``
        ``(id, version)``: what its predicates' endpoints resolve through, whatever the pinned
        version's later supersession."""
        types: dict[tuple[str, str], TypeSignature] = {}
        for record in self._closure_locked(realm, version.dependency_refs):
            for signature in record.version.type_signatures:
                key = (f"{record.version.module_id}/{signature.type_id}", record.version.version)
                types.setdefault(key, signature)
        return MappingProxyType(types)

    def _resolve_locked(self, realm: str, ref: ContractRef) -> ModuleVersion | None:
        module = self._realms.get(realm, {}).get(ref.id)
        if module is None:
            return None
        record = next((v for v in module.versions if v.ref == ref), None)
        if record is None or module.states[record.version.version] == RETIRED:
            return None
        return record.version

    def _check(self, realm: str, base: ModuleVersion | None, version: ModuleVersion) -> None:
        def resolve(ref: ContractRef) -> ModuleVersion | None:
            return self._resolve_locked(realm, ref)

        problems = signature_problems(version, resolve)
        family = self._family_checks.get(version.module_id)
        if family is not None and not problems:
            problems += family[1](version, resolve)
        declared = declaration_problem(classify(base, version), version)
        if declared is not None:
            problems.append(declared)
        if problems:
            raise RegistryRefusal("invalid", problems[0].code, problems)

    def _append(
        self,
        module: _Module,
        version: ModuleVersion,
        author_id: str,
        command_id: str,
        now: datetime,
        action: str,
    ) -> VersionRecord:
        before = module.versions[-1].ref if module.versions else None
        record = VersionRecord(
            len(module.versions) + 1, version_digest(version), version, author_id, command_id, now
        )
        module.versions.append(record)
        module.states[version.version] = DRAFT
        self._event(module, now, author_id, action, before, record.ref, command_id, ())
        return record

    def _require_evidence(
        self,
        state: ModuleState,
        candidate: VersionRecord,
        action: str,
        rubric: ContractRef,
        impact_ref: ContractRef,
    ) -> None:
        if rubric != REVIEW_RUBRIC:
            raise RegistryRefusal("conflict", "rubric_differs")
        if impact_ref != impact(state, candidate, action)[0]:
            raise RegistryRefusal("conflict", "impact_differs")

    @staticmethod
    def _event(
        module: _Module,
        now: datetime,
        actor_id: str,
        action: str,
        before: ContractRef | None,
        after: ContractRef | None,
        command_id: str,
        evidence: tuple[ContractRef, ...],
    ) -> None:
        module.events.append(
            Event(len(module.events), now, actor_id, action, before, after, command_id, evidence)
        )
