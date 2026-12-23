"""The admission desk: candidate triage and exact per-use admission (C201 §5, C201-UI06).

``CandidateAdmission`` (in-process, per realm; D-DISC01B-1 owes the durable store) keeps, append-
only, the admission records of each **candidate** (a catalog object of ``engine.source_catalog``)
and reaches every policy fact through the sole policy registry and evaluator
(``engine.use_policy``). Four axes stay independent (C201 §5; AC1):

* **catalog readiness** (the catalog object's ``readiness``): a triage ``approve`` by a reviewer
  who did not author the candidate advances it one metadata-review step (``discovered`` →
  ``provenance_checked`` → ``access_reviewed`` → ``rights_reviewed``) through
  ``SourceCatalog.advance_readiness``, and only when every bound, non-retired F1 ``SourceResource``
  version already stands at that stage or later in the policy registry (the assessor's recorded F1
  review; readiness never runs ahead of it). Past
  ``rights_reviewed`` a step needs an actual sample run (``sample_run_required``): metadata review
  never reaches row acquisition (C201 I01).
* **per-use admission**: the F1 lifecycle of each bound resource version (policy registry) plus
  this desk's use reviews (each a sealed F1 ``UseEvaluation`` from ``evaluate_use`` over the exact
  submitted act tuple), admission proposals (drafts; never a decision or a grant) and activations
  (the owner-declared F1 transition ``qualified`` → ``active``, or the resumption of a paused
  version, recorded through ``PolicyRegistry.record_transition`` at platform scope, relying only
  on current exact-scope decisions of the review's purpose class and an admissible review of the
  current epoch, compare-and-set on that epoch; ADR-140 §6, ADR-141 §5). The sole evaluator
  admits an active version only for the uses its activation's decisions name (ADR-141 §1).
* **health** (the catalog object's ``health``): never read or changed here.
* **evidence availability**: a candidate holds metadata only; no row is acquired here.

**Binding.** ``bind`` (a platform-scope act; no tenant grant reaches it, D-OPS03-10) binds exact F1
``SourceResource`` versions (cited by the digest of their recorded body) to a candidate:
``SourceCatalog.bind_source`` records the source identity in the sole policy registry (restrict-
only; holds then follow every recording of the candidate, D-REPAIR01A-2). A resource id is bound to
one candidate only; a tenant triage citing an unbound version is ``platform_scope_required``.

**Reliance (REQ-POL-0007).** ``reliance`` re-evaluates, with the sole evaluator at the current
state, the exact request each activation relied on: a withdrawn, superseded, expired or newly held
term makes it ``review_required`` (the old evaluation is never treated as current). A ``reject``
over an active version suspends it (an owner-declared F1 transition), preserving every prior
record. A quarantined or suspended version resumes only through a repair (C201 §5, ADR-141 §2):
an admission proposal drafted after the pause (never the paused one) citing new evidence, a new
current use review, and decisions the paused activation did not rely on. A retired candidate
takes no binding, use review, proposal or activation (its suspension stays possible).

**Tenant scope (ADR-139 §1, ADR-140).** A candidate is triaged only by the tenant that owns its
catalog record: a shared (tenantless) candidate is refused to every caller until D-OPS03-10
defines platform scope (``platform_scope_required``), another tenant's is
``record_of_another_tenant``. Every write of
shared policy state (a binding, an F1 transition) is a platform-scope act (``tenant_id`` ``None``).
Use reviews and proposals belong to their tenant; another tenant's are absent.

Every refusal is an ``AdmissionRefusal`` raised before the desk records anything; a refusal of the
catalog or the policy registry propagates as one. A command's shared writes come last, then the
desk's own records (a binding's restrict-only identity writes may stand after a later refusal;
the desk records none of it). A policy-store write whose outcome is unknown is re-raised as it is
(never as a refusal), so the shared protocol reports the outcome unknown and keeps the command's
identity; an activation whose outcome is unknown is recorded (``outcome_unknown``) first.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from types import MappingProxyType
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest
from engine.control import CurrentControl, is_available
from engine.source_catalog import (
    GROUP_KIND,
    METADATA_REVIEW_STEPS,
    CatalogRef,
    CatalogRefusal,
    CatalogVersion,
    RecordState,
    SourceCatalog,
)
from engine.use_policy import (
    BLOCKING_STATES,
    FORWARD_ORDER,
    AuthorityError,
    ContributingInput,
    EpochChanged,
    Evaluation,
    GateFailure,
    HistoryError,
    PolicyRegistry,
    PolicySnapshot,
    RecordError,
    RecordVersion,
    SchemaError,
    StoreConflict,
    StoreUnavailable,
    UseRequest,
    UseScope,
    body_sha256,
    evaluate_use,
    format_time,
)

from .records import (
    DECISION_KIND,
    DECISION_SCHEMA,
    FIELD_POLICY_KIND,
    FIELD_POLICY_SCHEMA,
    PROPOSAL_KIND,
    PROPOSAL_SCHEMA,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    Activation,
    ActivationInput,
    AdmissionEvent,
    AdmissionRefusal,
    CandidateAdmissionState,
    Cited,
    ProposalBody,
    ProposalVersion,
    Reliance,
    TriageInput,
    UseReview,
    UseReviewInput,
    plain,
)

# The one F6 dependency role of a reviewed act's input: its permitted field values.
INPUT_ROLES: Final = frozenset({"value"})
# The F1 role an activation decision exercises (F1 §5: qualified -> active, and a suspension).
ACTIVATION_ROLE: Final = "accountable_operator"
PAUSED: Final = frozenset({"quarantined", "suspended"})
# The catalog events that author a candidate's content (its reviewer may have made none).
AUTHORING: Final = frozenset({"create", "revise"})
# The evaluator's reasons an activation itself removes: the operational lifecycle step, and for a
# paused version its pause (``engine.use_policy`` reason codes).
ACTIVATION_REMOVES: Final = frozenset({"lifecycle_not_admitted"})
PAUSE_REMOVES: Final = frozenset({"resource_unavailable"})
# A cited reference's digest made of zeros is a placeholder, never an exact reference.
PLACEHOLDER_DIGEST: Final = "0" * 64
MAX_INSTRUMENTS: Final = 64
_REGISTRY_REFUSALS: Final = (
    (EpochChanged, "conflict", "evaluation_stale"),
    (AuthorityError, "forbidden", "policy_authority_refused"),
    (StoreConflict, "conflict", "policy_store_conflict"),
    (HistoryError, "conflict", "policy_history_refused"),
    (RecordError, "invalid", "policy_record_invalid"),
)


def _identifier(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


def catalog_cited(ref: CatalogRef) -> Cited:
    """A catalog version as an E201 ``Ref``."""
    return Cited(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


@dataclass
class _Candidate:
    candidate_id: str
    tenant_id: str | None
    resources: list[RecordVersion] = field(default_factory=list)
    events: list[AdmissionEvent] = field(default_factory=list)
    reviews: list[UseReview] = field(default_factory=list)
    proposals: list[str] = field(default_factory=list)  # proposal artifact ids
    activations: list[Activation] = field(default_factory=list)


class CandidateAdmission:
    """The in-process admission desk of one deployment (module docstring). One lock serializes
    every change; the catalog and the policy registry take their own locks under it and never
    call back into the desk."""

    def __init__(
        self,
        catalog: SourceCatalog,
        policy: PolicyRegistry,
        control: CurrentControl,
        purpose_classes: Mapping[str, str] | None = None,
        new_id: Callable[[str], str] = _identifier,
    ) -> None:
        self._lock = threading.Lock()
        self.catalog = catalog
        self.policy = policy
        self.control = control
        # The F1 purpose class of each use purpose: an operator-supplied policy fact (ADR-140 §4),
        # fixed at construction (ADR-141 §6); a purpose it does not name is refused, never guessed.
        self._purpose_classes: Mapping[str, str] = MappingProxyType(dict(purpose_classes or {}))
        self._new_id = new_id
        self._candidates: dict[tuple[str, str], _Candidate] = {}
        # resource id -> (realm, candidate id): the policy registry is shared by every realm, so a
        # resource id is bound to one candidate of one realm (ADR-141 §5).
        self._bound: dict[str, tuple[str, str]] = {}
        self._reviews: dict[tuple[str, str], UseReview] = {}  # (realm, evaluation id)
        self._proposals: dict[tuple[str, str], list[ProposalVersion]] = {}

    @property
    def purpose_classes(self) -> Mapping[str, str]:
        """The operator-supplied purpose -> F1 purpose class map (read-only)."""
        return self._purpose_classes

    # --- reads ------------------------------------------------------------------------------

    def state(self, realm: str, candidate_id: str) -> CandidateAdmissionState | None:
        """The candidate's admission records (``None``: nothing recorded for it yet)."""
        with self._lock:
            record = self._candidates.get((realm, candidate_id))
            if record is None:
                return None
            proposals = tuple(
                v for artifact in record.proposals for v in self._proposals[(realm, artifact)]
            )
            return CandidateAdmissionState(
                record.candidate_id,
                record.tenant_id,
                tuple(record.resources),
                tuple(record.events),
                tuple(record.reviews),
                proposals,
                tuple(record.activations),
            )

    def proposal(self, realm: str, artifact_id: str) -> tuple[ProposalVersion, ...]:
        """Every version of one admission proposal, in order (empty: absent)."""
        with self._lock:
            return tuple(self._proposals.get((realm, artifact_id), ()))

    def review(self, realm: str, evaluation_id: str) -> UseReview | None:
        with self._lock:
            return self._reviews.get((realm, evaluation_id))

    def reviewed_version(self, realm: str, candidate_id: str) -> CatalogVersion | None:
        """The exact catalog version of the candidate its latest triage approval reviewed: the
        head an approver who never created or revised the candidate saw (``triage``; the
        approval event's ``before``), as the catalog keeps it. ``None``: no approval is recorded,
        or the catalog no longer holds exactly that version. What a later revision records, no
        independent step has seen (ADR-144 §1). Nothing is recorded."""
        with self._lock:
            record = self._candidates.get((realm, candidate_id))
            events = () if record is None else tuple(record.events)
            approved = next(
                (e.before for e in reversed(events) if e.action == "triage_approve"), None
            )
            if approved is None:
                return None
            state = self.catalog.record(realm, candidate_id)
            version = None if state is None else state.version(str(approved.version))
            if version is None or catalog_cited(version.ref) != approved:
                return None
            return version

    def reliance(self, realm: str, candidate_id: str, now: datetime) -> tuple[Reliance, ...]:
        """Whether each activated use of the candidate still rests on current terms: the exact
        request its activation relied on is evaluated again now by the sole evaluator (module
        docstring). Nothing is recorded."""
        with self._lock:
            record = self._candidates.get((realm, candidate_id))
            if record is None:
                return ()
            latest: dict[RecordVersion, Activation] = {}
            for activation in record.activations:
                if activation.transition is not None and activation.transition[1] == "active":
                    latest[activation.resource] = activation
            relied = [
                (a, self._reviews.get((realm, a.evaluation_id or ""))) for a in latest.values()
            ]
        snapshot = self.policy.snapshot()
        out = []
        for activation, review in relied:
            stage = None if snapshot is None else snapshot.lifecycle.get(activation.resource)
            if snapshot is None or review is None:
                out.append(Reliance(activation.resource, activation.proposal, "unknown",
                                    ("policy_service_unavailable",)))  # fmt: skip
                continue
            if stage != "active":
                out.append(
                    Reliance(activation.resource, activation.proposal, "paused", (str(stage),))
                )
                continue
            outcome = evaluate_use(review.request, self.policy, self.control, now)
            if isinstance(outcome, GateFailure):
                reason = str(outcome.record["reason_code"])
                out.append(Reliance(activation.resource, activation.proposal, "unknown", (reason,)))
                continue
            reasons = set()
            if outcome.result != "permit":
                reasons |= {str(r) for r in outcome.record["reason_codes"]}
            state = "review_required" if reasons else "current"
            out.append(
                Reliance(activation.resource, activation.proposal, state, tuple(sorted(reasons)))
            )
        return tuple(out)

    def lifecycles(self) -> tuple[int, Mapping[RecordVersion, str]] | None:
        """The policy registry's current epoch (the ``expected_policy_epoch`` a use review names)
        and the F1 lifecycle of every recorded resource version (``None``: it cannot be read)."""
        snapshot = self.policy.snapshot()
        return None if snapshot is None else (snapshot.epoch, snapshot.lifecycle)

    def tenant_of(self, realm: str, artifact_id: str) -> str | None:
        """The tenant of an admission proposal (``None``: absent)."""
        with self._lock:
            versions = self._proposals.get((realm, artifact_id))
            return None if not versions else versions[0].tenant_id

    # --- triage -----------------------------------------------------------------------------

    def bind(
        self,
        realm: str,
        candidate_id: str,
        citations: tuple[Cited, ...],
        actor: str,
        command_id: str,
        now: datetime,
    ) -> tuple[RecordVersion, ...]:
        """A platform-scope act (D-OPS03-10; no tenant grant reaches it): bind exact F1
        ``SourceResource`` versions to the candidate as recordings of it. The source identity is
        recorded in the sole policy registry through ``SourceCatalog.bind_source`` (shared,
        restrict-only: holds follow every recording of the candidate, D-REPAIR01A-2); a resource id
        stays bound to one candidate. No readiness step: a new version (revised terms) is bound at
        any readiness. Returns the candidate's bound versions."""
        with self._lock:
            state = self._object(realm, candidate_id)
            if state.retired:
                raise AdmissionRefusal("conflict", "candidate_retired")
            snapshot = self._snapshot()
            versions = tuple(_resource(snapshot, c) for c in citations)
            if not versions:
                raise AdmissionRefusal("invalid", "resource_binding_required")
            for version in versions:
                owner = self._bound.get(version.id)
                if owner is not None and owner != (realm, candidate_id):
                    raise AdmissionRefusal("conflict", "resource_bound_elsewhere")
            source = self.catalog.source_id(realm, candidate_id)
            recorded: set[str] = set()  # resource ids whose identity this call already wrote
            # The shared identity writes first (each restrict-only: a refusal after one leaves
            # only a further restriction), then the desk's own records, all or none (ADR-141 §6).
            for version in versions:
                known = snapshot.source_identity.get(version.id, frozenset())
                if source not in known and version.id not in recorded:
                    recorded.add(version.id)
                    bind = partial(self.catalog.bind_source, realm, candidate_id, version.id,
                                   self.policy, actor=actor, now=now)  # fmt: skip
                    _registry(bind)
            record = self._record(realm, candidate_id, state.tenant_id)
            for citation, version in zip(citations, versions, strict=True):
                self._bound[version.id] = (realm, candidate_id)
                if version not in record.resources:
                    record.resources.append(version)
                    self._event(record, now, actor, "bind_resource", None, citation, None,
                                command_id, basis=(citation,))  # fmt: skip
            return tuple(record.resources)

    def triage(
        self,
        realm: str,
        candidate_id: str,
        given: TriageInput,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion | None:
        """Record one triage decision on the candidate at its exact head. ``approve`` advances
        the readiness one metadata-review step (the new catalog version is returned) when every
        cited F1 resource version is bound to this candidate (binding is a platform-scope act,
        ``bind``) and every bound, non-retired version already stands at that stage or later; it
        changes only the candidate's own catalog record. Its approver may not have created or
        revised the candidate (independent author and reviewer). Every other decision is
        recorded with no change of any record (``None``): the candidate and its missing duties
        stay (C201 §5)."""
        with self._lock:
            state = self._object(realm, candidate_id)
            _may_admit(state, tenant_id)
            if state.retired:
                raise AdmissionRefusal("conflict", "candidate_retired")
            if given.candidate != state.head.ref:
                raise AdmissionRefusal("conflict", "target_not_head")
            _exact(given.basis, given.remaining)
            snapshot = self._snapshot()
            cited = tuple(_resource(snapshot, c) for c in given.resources)
            known = self._candidates.get((realm, candidate_id))
            bound = tuple(known.resources) if known else ()
            if any(version not in bound for version in cited):
                # Binding writes the shared policy registry: never a tenant grant's act.
                raise AdmissionRefusal("forbidden", "platform_scope_required")
            head = catalog_cited(state.head.ref)
            record = self._record(realm, candidate_id, state.tenant_id)
            if given.decision != "approve":
                self._event(record, now, actor, f"triage_{given.decision}", head, head,
                            given, command_id)  # fmt: skip
                return None
            if any(e.actor_id == actor and e.action in AUTHORING for e in state.events):
                raise AdmissionRefusal("forbidden", "self_review")
            readiness = str(state.head.document["readiness"])
            step = METADATA_REVIEW_STEPS.get(readiness)
            if step is None:
                # Past rights review a step needs an actual sample run, never metadata alone.
                code = (
                    "sample_run_required"
                    if readiness == "rights_reviewed"
                    else "readiness_step_unsupported"
                )
                raise AdmissionRefusal("invalid", code)
            live = [v for v in bound if snapshot.lifecycle.get(v) != "retired"]
            if not live:
                raise AdmissionRefusal("invalid", "resource_binding_required")
            for version in live:
                stage = snapshot.lifecycle.get(version)
                if stage in BLOCKING_STATES:
                    raise AdmissionRefusal("conflict", "resource_blocked")
                if stage not in FORWARD_ORDER or FORWARD_ORDER.index(stage) < FORWARD_ORDER.index(
                    step
                ):
                    raise AdmissionRefusal("conflict", "resource_review_pending")
                if _protected_hold(snapshot, version, now):
                    # A legally held source does not advance (ADR-141 §5).
                    raise AdmissionRefusal("conflict", "source_held")
            try:
                advanced = self.catalog.advance_readiness(
                    realm, candidate_id, state.head.ref, step,
                    tuple(c.wire() for c in given.basis), actor, command_id, now,
                    tenant_id=tenant_id,
                )  # fmt: skip
            except CatalogRefusal as refusal:
                raise AdmissionRefusal(_CATALOG_KIND[refusal.kind], refusal.code) from None
            after = catalog_cited(advanced.ref)
            self._event(record, now, actor, "triage_approve", head, after, given, command_id)
            return advanced

    # --- use review -------------------------------------------------------------------------

    def review_use(
        self,
        realm: str,
        given: UseReviewInput,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> UseReview:
        """Evaluate one exact act tuple with the sole evaluator and record its sealed evaluation
        (a permit, a denial or needs-review alike) on every candidate its resources are bound
        to. The requester's ``expected_epoch`` must be the registry's current epoch (stale
        otherwise): an evaluation is never made against terms the requester did not see."""
        with self._lock:
            snapshot = self._snapshot()
            scope = _scope(given.scope)
            order = [RecordVersion(r["id"], r["version"]) for r in given.scope["resource_versions"]]
            if len(set(order)) != len(order):
                raise AdmissionRefusal("invalid", "resource_repeated")
            candidates = [self._bound_candidate(realm, v, tenant_id) for v in order]
            for candidate_id in dict.fromkeys(candidates):
                self._live(realm, candidate_id)
            if not given.instruments:
                raise AdmissionRefusal("invalid", "instrument_missing")
            if len(given.instruments) > MAX_INSTRUMENTS:
                raise AdmissionRefusal("invalid", "instrument_refs_excess")
            _exact(given.instruments)
            if len(given.lineage) != len(order) or len(set(given.lineage)) != len(order):
                raise AdmissionRefusal("invalid", "lineage_incomplete")
            purpose_class = self.purpose_classes.get(scope.purpose)
            if purpose_class is None:
                raise AdmissionRefusal("invalid", "purpose_class_unknown")
            inputs = tuple(
                ContributingInput(lineage, version, _fields(snapshot, scope, version), INPUT_ROLES)
                for lineage, version in zip(given.lineage, order, strict=True)
            )
            request = UseRequest(scope, purpose_class, inputs, True, tenant_id)
            outcome = evaluate_use(request, self.policy, self.control, now)
            if isinstance(outcome, GateFailure):
                raise AdmissionRefusal("unavailable", str(outcome.record["reason_code"]))
            if outcome.epoch != given.expected_epoch:
                # The sealed epoch is the one judged: an earlier read, or a write landing between
                # this read and the seal, is stale. Nothing is recorded.
                raise AdmissionRefusal("stale", "policy_epoch_stale")
            review = UseReview(
                outcome, request, scope.raw, tuple(dict.fromkeys(candidates)),
                given.instruments, actor, now, tenant_id, command_id,
            )  # fmt: skip
            self._reviews[(realm, outcome.id)] = review
            for candidate_id in review.candidates:
                record = self._candidates[(realm, candidate_id)]
                record.reviews.append(review)
                self._event(record, now, actor, f"use_review_{outcome.result}", None, review.ref,
                            None, command_id, basis=given.instruments)  # fmt: skip
            return review

    # --- admission proposals ----------------------------------------------------------------

    def propose(
        self,
        realm: str,
        body: ProposalBody,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> ProposalVersion:
        """Append an admission proposal version: a new draft (``expected_previous`` null) or the
        next version of the caller's draft whose head it names exactly (compare-and-set). A
        proposal is a draft: it records no F1 decision, transition or grant."""
        with self._lock:
            snapshot = self._snapshot()
            try:
                version = _resource(snapshot, body.resource)
            except AdmissionRefusal:
                # Answered as an unbound version: the order of checks discloses nothing.
                raise AdmissionRefusal("invalid", "resource_unbound") from None
            candidate_id = self._bound_candidate(realm, version, tenant_id)
            self._live(realm, candidate_id)
            _exact(body.evidence)
            scope = _scope(body.requested_scope)
            if version not in scope.resource_versions:
                raise AdmissionRefusal("invalid", "scope_excludes_resource")
            for policy in body.field_policies:
                named = _field_policy(snapshot, policy)
                if named not in scope.field_policy_versions:
                    raise AdmissionRefusal("invalid", "field_policy_outside_scope")
            previous = body.expected_previous
            if previous is None:
                artifact_id = self._fresh(realm)
                lineage: list[ProposalVersion] = []
            else:
                lineage = self._proposals.get((realm, previous.id), [])
                if not lineage or lineage[0].tenant_id != tenant_id:
                    raise AdmissionRefusal("absent", "proposal_absent")
                if lineage[-1].ref != previous:
                    raise AdmissionRefusal("conflict", "expected_previous_stale")
                if lineage[-1].candidate_id != candidate_id:
                    raise AdmissionRefusal("invalid", "proposal_candidate_changed")
                rests = self._candidates[(realm, candidate_id)].activations
                if any(
                    a.proposal.id == previous.id and a.transition is not None
                    and a.transition[1] == "active"
                    for a in rests
                ):  # fmt: skip
                    # An activated use rests on this version: a revision could shield it from
                    # its own suspension. A changed use is a new proposal.
                    raise AdmissionRefusal("conflict", "proposal_activated")
                artifact_id = previous.id
            number = str(len(lineage) + 1)
            record = {
                "artifact": {"kind": PROPOSAL_KIND, "id": artifact_id, "version": number},
                "schema_uri": PROPOSAL_SCHEMA,
                "document": body.document(),
            }
            digest = owner_digest("logical-artifact/1", cast(JsonValue, record)).hex
            proposal = ProposalVersion(
                artifact_id, number, digest, body, candidate_id, actor, now,
                None if previous is None else previous, tenant_id, command_id,
            )  # fmt: skip
            self._proposals[(realm, artifact_id)] = [*lineage, proposal]
            candidate = self._candidates[(realm, candidate_id)]
            if artifact_id not in candidate.proposals:
                candidate.proposals.append(artifact_id)
            self._event(candidate, now, actor, "proposal", previous, proposal.ref, None, command_id,
                        basis=body.evidence)  # fmt: skip
            return proposal

    # --- activation -------------------------------------------------------------------------

    def activate(
        self,
        realm: str,
        given: ActivationInput,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> Activation:
        """Record the proposal's review owner's decision over its exact head. ``approve`` of an
        ``admit`` proposal executes the F1 transition to ``active`` (from ``qualified``, or a
        resumption from ``quarantined``/``suspended``) through the policy registry when the
        cited F1 decisions admit exactly the proposal's scope now and the cited use review, of
        the current epoch, finds nothing missing but that very transition (``admissible``);
        ``reject`` of the ``admit`` proposal the current activation rests on suspends it; every
        other decision is recorded with no transition. An F1 transition writes the shared policy
        registry, so only a platform-scope caller (``tenant_id`` ``None``, D-OPS03-10) executes
        one; a tenant grant's approval or rejection that would is refused
        ``platform_scope_required``. The approver may neither have authored the proposal nor
        made the use review it relies on."""
        with self._lock:
            lineage = self._proposals.get((realm, given.proposal.id), [])
            if not lineage or tenant_id not in (None, lineage[0].tenant_id):
                raise AdmissionRefusal("absent", "proposal_absent")
            head = lineage[-1]
            if head.ref != given.proposal:
                raise AdmissionRefusal("conflict", "target_not_head")
            if any(v.author == actor for v in lineage):
                raise AdmissionRefusal("forbidden", "self_review")
            if actor != head.body.review_owner:
                raise AdmissionRefusal("forbidden", "review_owner_differs")
            _exact(given.basis, given.remaining)
            snapshot = self._snapshot()
            resource = _resource(snapshot, head.body.resource)
            stage = str(snapshot.lifecycle.get(resource))
            record = self._candidates[(realm, head.candidate_id)]
            transition: tuple[str, str] | None = None
            evaluation_id: str | None = None
            expected_epoch: int | None = None
            decisions: list[dict[str, Any]] = []
            admit = head.body.disposition == "admit"
            relied = next(
                (a for a in reversed(record.activations)
                 if a.resource == resource and a.transition is not None
                 and a.transition[1] == "active"),
                None,
            )  # fmt: skip
            if given.decision == "approve" and admit:
                if stage == "active":
                    raise AdmissionRefusal("conflict", "already_active")
                if stage not in ("qualified", *PAUSED):
                    raise AdmissionRefusal("conflict", "resource_not_qualified")
                # A retired candidate is never activated (retirement stops future use; its
                # suspension, a narrowing, stays possible).
                self._live(realm, head.candidate_id)
                transition = (stage, "active")
            elif (
                given.decision == "reject"
                and admit
                and stage == "active"
                and relied is not None
                and relied.proposal.id == head.artifact_id
            ):
                # Only the proposal the current activation rests on suspends it.
                transition = ("active", "suspended")
            if transition is not None and tenant_id is not None:
                # The F1 lifecycle is shared: never a tenant grant's act (D-OPS03-10).
                raise AdmissionRefusal("forbidden", "platform_scope_required")
            if transition == (stage, "active"):
                decisions = _current_decisions(snapshot, given.decisions, head, resource, now)
                others = _scope(head.body.requested_scope).resource_versions - {resource}
                if any(snapshot.lifecycle.get(v) != "active" for v in others):
                    raise AdmissionRefusal("conflict", "scope_resource_not_active")
                if stage in PAUSED:
                    self._repaired(realm, head, resource, decisions, relied)
                review = self._admissible(realm, given, head, stage, actor, snapshot, now)
                _relied_on(snapshot, decisions, review)
                evaluation_id = review.evaluation.id
                expected_epoch = review.evaluation.epoch
            elif transition is not None and relied is not None:
                decisions = [d.to_json() for d in relied.decisions]

            def recorded(unknown: bool) -> Activation:
                activation = Activation(
                    head.ref, evaluation_id, resource, given.decision, transition, actor, now,
                    head.tenant_id, command_id,
                    tuple(RecordVersion(d["id"], d["version"]) for d in decisions), unknown,
                )  # fmt: skip
                record.activations.append(activation)
                self._event(record, now, actor, f"activation_{given.decision}", head.ref,
                            head.ref, None, command_id, basis=given.basis,
                            remaining=given.remaining)  # fmt: skip
                return activation

            if transition is not None:
                step = transition
                try:
                    _registry(
                        partial(
                            self.policy.record_transition,
                            _transition(
                                resource, step, actor, decisions, head, given, command_id, now
                            ),
                            now=now,
                            expected_epoch=expected_epoch,
                        )
                    )
                except StoreUnavailable:
                    # The transition may be stored: the attempt is recorded (reliance, a
                    # rejection and a revision see it) and the unknown outcome re-raised.
                    recorded(True)
                    raise
            return recorded(False)

    # --- internals (called under the lock) --------------------------------------------------

    def _object(self, realm: str, candidate_id: str) -> RecordState:
        state = self.catalog.record(realm, candidate_id)
        if state is None or state.kind == GROUP_KIND:
            raise AdmissionRefusal("absent", "candidate_absent")
        return state

    def _snapshot(self) -> PolicySnapshot:
        snapshot = self.policy.snapshot()
        if snapshot is None:
            raise AdmissionRefusal("unavailable", "policy_service_unavailable")
        return snapshot

    def _record(self, realm: str, candidate_id: str, tenant_id: str | None) -> _Candidate:
        key = (realm, candidate_id)
        if key not in self._candidates:
            self._candidates[key] = _Candidate(candidate_id, tenant_id)
        return self._candidates[key]

    def _bound_candidate(self, realm: str, version: RecordVersion, tenant_id: str) -> str:
        """The caller's candidate the resource version is bound to: an unbound version and one
        bound to another tenant's candidate are refused alike (nothing is disclosed)."""
        bound = self._bound.get(version.id)
        record = None if bound is None or bound[0] != realm else self._candidates.get(bound)
        if record is None or record.tenant_id != tenant_id or version not in record.resources:
            raise AdmissionRefusal("invalid", "resource_unbound")
        return record.candidate_id

    def _live(self, realm: str, candidate_id: str) -> None:
        """Refuse a use review, proposal or activation of a retired candidate (C201 §5:
        retirement stops future scheduling)."""
        state = self.catalog.record(realm, candidate_id)
        if state is None or state.retired:
            raise AdmissionRefusal("conflict", "candidate_retired")

    def _repaired(
        self,
        realm: str,
        head: ProposalVersion,
        resource: RecordVersion,
        decisions: list[dict[str, Any]],
        relied: Activation | None,
    ) -> None:
        """A paused version resumes only through a repair (C201 §5; ADR-141 §2): an admission
        proposal drafted after the pause (never the one whose activation was paused), with
        evidence the paused proposal did not cite, relying on decisions the paused activation
        did not (the current review is checked by ``_admissible``)."""
        history = [
            t for t in self.policy.history("transitions", resource.id)
            if t.resource_ref == resource
        ]  # fmt: skip
        pause = next((t for t in reversed(history) if t.to_state in PAUSED), None)
        paused = next((t for t in reversed(history) if t.to_state == "active"), None)
        if pause is None or paused is None:  # pragma: no cover - a paused active version
            raise AdmissionRefusal("conflict", "repair_required")
        # The paused proposal itself was drafted before its activation (and an activated proposal
        # is never revised), so this refuses it too.
        if head.created_at <= pause.at:
            raise AdmissionRefusal("conflict", "repair_required")
        before = set()
        if relied is not None:
            before = set(self._proposals[(realm, relied.proposal.id)][-1].body.evidence)
        if not set(head.body.evidence) - before:
            raise AdmissionRefusal("invalid", "repair_evidence_required")
        old = set(paused.decision_versions)
        if any(RecordVersion(d["id"], d["version"]) in old for d in decisions):
            raise AdmissionRefusal("conflict", "decision_not_new")

    def _fresh(self, realm: str) -> str:
        for _ in range(8):
            candidate = self._new_id("admission-proposal")
            if (realm, candidate) not in self._proposals:
                return candidate
        raise AdmissionRefusal("conflict", "identifier_exhausted")

    def _admissible(
        self,
        realm: str,
        given: ActivationInput,
        head: ProposalVersion,
        stage: str,
        actor: str,
        snapshot: PolicySnapshot,
        now: datetime,
    ) -> UseReview:
        """The use review an approval relies on, rechecked now: a sealed evaluation of the
        proposal's own tenant over exactly the proposal's scope, at the current epoch (a permit also
        unexpired), whose result is a permit or whose only reasons are those the activation removes
        (the lifecycle step; for a paused version, its pause). A prior check is history, never
        authority for a later epoch: stale or revoked terms are refused (AC2)."""
        cited = given.evaluation
        if cited is None:
            raise AdmissionRefusal("invalid", "evaluation_required")
        review = self._reviews.get((realm, cited.id))
        if review is None or review.tenant_id != head.tenant_id or review.ref != cited:
            raise AdmissionRefusal("invalid", "evaluation_unresolved")
        if review.actor == actor:
            raise AdmissionRefusal("forbidden", "self_review")  # evaluator and approver differ
        authors = {v.author for v in self._proposals[(realm, head.artifact_id)]}
        state = self.catalog.record(realm, head.candidate_id)
        if state is not None:
            authors |= {e.actor_id for e in state.events if e.action in AUTHORING}
        if review.actor in authors:
            # Independent author and evaluator: the proposal's or candidate's author never
            # makes the use review an activation relies on (ADR-141 §6).
            raise AdmissionRefusal("forbidden", "self_review")
        evaluation: Evaluation = review.evaluation
        if not evaluation.sealed:
            raise AdmissionRefusal("invalid", "evaluation_unresolved")
        if plain(review.scope) != plain(head.body.requested_scope):
            raise AdmissionRefusal("invalid", "evaluation_scope_differs")
        if evaluation.epoch != snapshot.epoch:
            raise AdmissionRefusal("conflict", "evaluation_stale")
        # A permit is valid until its boundary; any other result only at its own instant, so
        # what such a review still proves is its epoch (unchanged) and its reasons.
        if evaluation.result == "permit" and now >= evaluation.valid_until:
            raise AdmissionRefusal("conflict", "evaluation_expired")
        removable = ACTIVATION_REMOVES | (PAUSE_REMOVES if stage in PAUSED else frozenset())
        reasons = {str(r) for r in evaluation.record["reason_codes"]}
        if evaluation.result != "permit" and not reasons <= removable:
            raise AdmissionRefusal("conflict", "evaluation_not_admissible")
        if not is_available(self.control, head.tenant_id, now):
            raise AdmissionRefusal("unavailable", "current_epoch_unavailable")
        return review

    @staticmethod
    def _event(
        record: _Candidate,
        at: datetime,
        actor: str,
        action: str,
        before: Cited | None,
        after: Cited | None,
        given: TriageInput | None,
        command_id: str,
        *,
        basis: tuple[Cited, ...] = (),
        remaining: tuple[Cited, ...] = (),
    ) -> None:
        if given is not None:
            basis, remaining = given.basis, given.remaining
        sequence = len(record.events) + 1
        event = AdmissionEvent(
            sequence, at, actor, action, before, after, basis, remaining, command_id,
            record.tenant_id,
        )  # fmt: skip
        record.events.append(event)


_CATALOG_KIND: Final = {
    "absent": "absent",
    "conflict": "conflict",
    "forbidden": "forbidden",
    "invalid": "invalid",
}


def _may_admit(state: RecordState, tenant_id: str | None) -> None:
    """Only the candidate's own tenant admits it; a shared candidate needs platform scope."""
    if state.tenant_id is None:
        raise AdmissionRefusal("forbidden", "platform_scope_required")
    if state.tenant_id != tenant_id:
        raise AdmissionRefusal("forbidden", "record_of_another_tenant")


def _exact(*groups: tuple[Cited, ...]) -> None:
    """Refuse a cited reference whose digest is a placeholder (zeros): it names no exact version
    (resolving each cited rubric, readout, impact or instrument is owed, D-DISC01B-11)."""
    if any(c.digest == PLACEHOLDER_DIGEST for group in groups for c in group):
        raise AdmissionRefusal("invalid", "reference_digest_placeholder")


def _protected_hold(snapshot: PolicySnapshot, version: RecordVersion, now: datetime) -> bool:
    """Whether an active protected source hold names the version (or a resource of its source)."""
    identities = snapshot.same_source(version.id)
    return any(
        hold.protected
        and any(hold.blocks(version, act, now, identities) for act in hold.acts or ("",))
        for hold in snapshot.holds.values()
    )


def _relied_on(
    snapshot: PolicySnapshot, decisions: list[dict[str, Any]], review: UseReview
) -> None:
    """An activation cites only decisions its use review relied on (ADR-141 §5): of the review's
    purpose class. With the exact scope and the review's own epoch this is the evaluation's
    governing set: an exact-scope current decision of its purpose class is a match of the
    review, and a match with any problem would have left the review a reason beyond the
    lifecycle step's (not admissible)."""
    for cited in decisions:
        version = RecordVersion(cited["id"], cited["version"])
        if snapshot.decisions[version].purpose_class != review.request.purpose_class:
            raise AdmissionRefusal("invalid", "decision_not_relied_on")


def _registry[T](act: Callable[[], T]) -> T:
    """Run one policy-registry (or catalog binding) write, mapping its refusal."""
    try:
        return act()
    except CatalogRefusal as refusal:
        raise AdmissionRefusal(_CATALOG_KIND[refusal.kind], refusal.code) from None
    except StoreUnavailable as error:
        if error.unknown:
            raise  # the write may be stored: an unknown outcome, never a refusal
        raise AdmissionRefusal("unavailable", "policy_store_unavailable") from None
    except Exception as error:
        for kind, status, code in _REGISTRY_REFUSALS:
            if isinstance(error, kind):
                raise AdmissionRefusal(status, code) from None
        raise


def _resource(snapshot: PolicySnapshot, cited: Cited) -> RecordVersion:
    """The F1 ``SourceResource`` version a citation names exactly: recorded in the registry,
    with the digest of its recorded body (``body_sha256``)."""
    version = cited.record_version
    if cited.kind != RESOURCE_KIND or cited.schema_uri != RESOURCE_SCHEMA or version is None:
        raise AdmissionRefusal("invalid", "resource_ref_unresolved")
    resource = snapshot.resources.get(version)
    if resource is None or body_sha256(resource.raw) != cited.digest:
        raise AdmissionRefusal("invalid", "resource_ref_unresolved")
    return version


def _field_policy(snapshot: PolicySnapshot, cited: Cited) -> RecordVersion:
    """The F1 ``FieldPolicy`` version a citation names exactly (its recorded body's digest)."""
    version = cited.record_version
    policy = None if version is None else snapshot.field_policies.get(version)
    if (
        cited.kind != FIELD_POLICY_KIND
        or cited.schema_uri != FIELD_POLICY_SCHEMA
        or version is None
        or policy is None
        or body_sha256(policy.raw) != cited.digest
    ):
        raise AdmissionRefusal("invalid", "field_policy_unresolved")
    return version


def _current_decisions(
    snapshot: PolicySnapshot,
    cited: tuple[Cited, ...],
    head: ProposalVersion,
    resource: RecordVersion,
    now: datetime,
) -> list[dict[str, Any]]:
    """The F1 ``AdmissionDecision`` versions an activation relies on, each named exactly (its
    recorded body's digest) and current now: effective, not superseded, unexpired, naming the
    resource, with a scope equal to the proposal's requested scope (exact per-use)."""
    if not cited:
        raise AdmissionRefusal("invalid", "decision_required")
    out = []
    for citation in cited:
        version = citation.record_version
        entry = None if version is None else snapshot.decisions.get(version)
        if (
            citation.kind != DECISION_KIND
            or citation.schema_uri != DECISION_SCHEMA
            or entry is None
            or body_sha256(entry.decision.raw) != citation.digest
        ):
            raise AdmissionRefusal("invalid", "decision_unresolved")
        decision = entry.decision
        if (
            decision.record_state != "effective"
            or decision.ref in snapshot.superseded
            or not now < decision.valid_until()
            or resource not in decision.scope.resource_versions
        ):
            raise AdmissionRefusal("conflict", "decision_not_current")
        if plain(decision.scope.raw) != plain(head.body.requested_scope):
            raise AdmissionRefusal("invalid", "decision_scope_differs")
        out.append(decision.ref.to_json())
    return out


def _scope(raw: Mapping[str, Any]) -> UseScope:
    try:
        return UseScope.from_json(raw)
    except (RecordError, SchemaError):
        raise AdmissionRefusal("invalid", "use_scope_invalid") from None


def _fields(snapshot: PolicySnapshot, scope: UseScope, version: RecordVersion) -> frozenset[str]:
    """The native fields a reviewed act uses of one resource version: those of the scope's
    field policies that cover it (an act reads only what its scope names)."""
    fields: set[str] = set()
    for named in scope.field_policy_versions:
        policy = snapshot.field_policies.get(named)
        if policy is not None and version in policy.resource_versions:
            fields |= set(policy.native_fields)
    return frozenset(fields)


def _transition(
    resource: RecordVersion,
    step: tuple[str, str],
    actor: str,
    decisions: list[dict[str, Any]],
    head: ProposalVersion,
    given: ActivationInput,
    command_id: str,
    now: datetime,
) -> dict[str, Any]:
    """The F1 ``LifecycleTransition`` of an activation decision (ADR-140 §6): its use scope is
    the proposal version (whose ``requested_scope`` it is), its decisions those the relied-on
    evaluation cites, its evidence the review owner's decision over the proposal's exact digest."""
    return {
        "resource_ref": resource.to_json(),
        "use_scope_ref": {"id": head.artifact_id, "version": head.number},
        "from_state": step[0],
        "to_state": step[1],
        "actor": actor,
        "delegated_role": ACTIVATION_ROLE,
        "at": format_time(now),
        "evidence_refs": [
            {
                "path_or_url": PROPOSAL_SCHEMA,
                "selector": f"/{head.artifact_id}/{head.number}",
                "capture_class": "operator_decision",
                "observed_at": None,
                "effective_at": format_time(now),
                "hash": head.digest,
                "hash_subject": "logical-artifact/1",
                "limitations": [f"{given.decision} by command {command_id}; no source row read"],
            }
        ],
        "decision_versions": decisions,
        "reason": f"{given.decision} of admission proposal {head.artifact_id}@{head.number}",
    }


__all__ = ["CandidateAdmission", "catalog_cited"]
