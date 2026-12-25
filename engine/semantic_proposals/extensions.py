"""Ontology extension proposals and the ontology owner's adjudication (E201
``OntologyExtensionDraft``; 07 §4.2).

``OntologyExtensions`` records a tenant's extension drafts in process (D-SEM01C-1). A create
(``sem_c12_4``) records the first version with ``expected_previous`` null; a revision
(``sem_c12_5``) names exactly the current head's E201 ref as its ``expected_previous``, compared
with the head under the book's lock (409 ``expected_previous_stale``/``expected_previous_missing``;
the typed expected head of ADR-183). Before a version is recorded:

* its ``proposed_signature`` is decoded and checked by the ontology registry's own
  ``decode_module_version`` and ``signature_problems`` (dependencies resolved exactly in the one
  ``OntologyRegistry``, and only while that exact version is active: a draft, reviewed,
  suspended or superseded version is no dependency), its horizons lie within its ``family_ids``
  (``signature_beyond_families``)
  and its declared ``backward_compatibility`` agrees with ``engine.ontology.classify`` against the
  module version it would supersede (a breaking change is ``migration_required`` with a migration
  plan: ``compatibility_understated``, ``migration_plan_required``);
* each ``nearest_existing_refs`` entry names exactly an ontology version (or a type of one)
  active now in that registry (``nearest_not_registered``); a ``shared`` extension never
  duplicates a type another module serves now (same definition and grain:
  ``duplicates_served_type``); at least one evidence ref is cited and every
  evidence, counterexample, evaluation case and migration plan ref resolves through
  ``ProposalReferences``;
* a ``shared`` (global) extension cites at least two independent evidence bases
  (``independent_support_required``): repeated copies are one basis, while one well-documented
  source can justify a ``source_local`` or ``jurisdiction`` extension.

The adjudication (``sem_c12_6``, ``decide``) is an independent decision of the ontology owner on
exactly the head, recorded in the one review-decision book through this kind's own target (only
``sem_c12_6`` reaches it): ``approve`` adjudicates ``local_extension`` (a local scope) or
``shared_candidate``; ``request_changes`` ``needs_evidence``; ``reject`` ``reject``, or
``out_of_horizon`` when a family is outside the eight horizons or held (H7/H8), which an approval
can never adjudicate (``out_of_horizon``); ``abstain`` is not representable in the book
(D-DISC01A-5). An adjudication activates nothing and never edits the ontology: a shared candidate
reaches the ontology registry only through ``register_candidate`` (a platform-scope act, no route
until D-OPS03-10), which hands its exact proposed signature to ``OntologyRegistry.create`` or
``revise`` as a draft module version authored by the extension's author (so that author fails the
registry's independent-review check; a draft of several authors cannot be carried by the
registry's one author and is refused ``extension_authors_not_single``, D-SEM01C-8) for that
registry's own independent review and activation
("never a second registry"; global adoption is B201's module process, 07 §4.2). A local extension
stays source-native knowledge and is never registered.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final, cast

from engine.codec import encode
from engine.ontology import (
    BREAKING,
    HELD_HORIZONS,
    HORIZONS,
    ContractRef,
    ModuleVersion,
    OntologyRegistry,
    RegistryRefusal,
    VersionRecord,
    classify,
    decode_module_version,
    signature_problems,
)
from engine.review_decisions import (
    DECISIONS,
    DecisionRecord,
    EvidenceRole,
    Locator,
    ReviewDecisionBook,
    ReviewRefusal,
    ReviewRequest,
    ReviewSubject,
    ReviewTargets,
)
from engine.semantic_rules import freeze, plain, same, scoped_id

from .book import Snapshot, VersionBook
from .checks import active_in, as_read_refusal, unless_withheld
from .documents import decode_extension, e201_ref, extension_ref
from .records import (
    Event,
    ProposalReferences,
    ProposalRefusal,
    RecordState,
    RefusalKind,
    Version,
)
from .vocabulary import (
    DECIDE_PERMISSION,
    E201_SCHEMA,
    EXTENSION_KIND,
    EXTENSION_RUBRIC_ID,
    EXTENSION_RUBRIC_KIND,
    EXTENSION_RUBRIC_TEXT,
    LIFECYCLE_OF_DECISION,
    LOCAL_SCOPES,
    ONTOLOGY_TYPE_KIND,
    ONTOLOGY_VERSION_KIND,
    SCHEMA_URI,
    SHARED_MIN_BASES,
)

EXTENSION_RUBRIC: Final = Locator(
    E201_SCHEMA,
    EXTENSION_RUBRIC_KIND,
    EXTENSION_RUBRIC_ID,
    "1",
    hashlib.sha256(encode({"rubric": EXTENSION_RUBRIC_TEXT})).hexdigest(),
)


def out_of_horizon(body: Mapping[str, Any]) -> bool:
    """Whether a family the draft names is outside the eight horizons or held (H7/H8)."""
    families = set(body["family_ids"])
    signature = body["proposed_signature"]
    families |= set(signature.get("horizon_ids", ()))
    return any(f not in HORIZONS or f in HELD_HORIZONS for f in families)


def adjudication(body: Mapping[str, Any], decision: str | None) -> str | None:
    """The ontology owner's adjudication of a version from its decision (module docstring)."""
    if decision is None:
        return None
    if decision == "reviewed":
        return "local_extension" if body["scope"] in LOCAL_SCOPES else "shared_candidate"
    if decision == "needs_evidence":
        return "needs_evidence"
    return "out_of_horizon" if out_of_horizon(body) else "reject"


def _locator_of(ref: Mapping[str, Any]) -> Locator | None:
    if "version" not in ref or "digest" not in ref:
        return None
    return Locator(
        str(ref["schema_uri"]),
        str(ref["kind"]),
        str(ref["id"]),
        str(ref["version"]),
        str(ref["digest"]),
    )


class OntologyExtensions:
    """The in-process registry of a tenant's ontology extension drafts (module docstring)."""

    def __init__(
        self,
        ontology: OntologyRegistry,
        book: ReviewDecisionBook,
        *,
        references: ProposalReferences | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.ontology = ontology
        self.book = book
        self.references = references
        self.clock = clock or (lambda: datetime.now(UTC))
        self.targets = ReviewTargets().with_target(EXTENSION_KIND, ExtensionTarget(self))
        self._records = VersionBook(EXTENSION_KIND)
        # One registration at a time (the check and the registry write run under it).
        self._registering = threading.Lock()

    # --- reads ----------------------------------------------------------------------------

    def extension(self, realm: str, extension_id: str, *, tenant_id: str) -> RecordState | None:
        snapshot = self._records.snapshot(realm, extension_id, tenant_id=tenant_id)
        return None if snapshot is None else self._state(realm, snapshot)

    def extensions(self, realm: str, *, tenant_id: str) -> tuple[RecordState, ...]:
        found = (
            self.extension(realm, i, tenant_id=tenant_id)
            for i in self._records.ids(realm, tenant_id=tenant_id)
        )
        return tuple(s for s in found if s is not None)

    def locate(self, extension_id: str) -> tuple[str, str] | None:
        return self._records.locate(extension_id)

    def _decisions(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> list[Any]:
        return [
            d.body()
            for d in self.book.decisions(realm, tenant_id)
            if same(d.document["subject_ref"], ref)
        ]

    def _state(self, realm: str, snapshot: Snapshot) -> RecordState:
        head = snapshot.versions[-1]
        decisions = self._decisions(realm, snapshot.tenant_id, head.ref)
        latest = str(decisions[-1]["decision"]) if decisions else None
        every = [
            d for v in snapshot.versions for d in self._decisions(realm, snapshot.tenant_id, v.ref)
        ]
        state = "draft" if latest is None else LIFECYCLE_OF_DECISION[latest]
        if any(e.action.startswith("registered") for e in snapshot.events):
            state = "registered"
        return RecordState(
            snapshot.record_id,
            snapshot.tenant_id,
            EXTENSION_KIND,
            snapshot.versions,
            state,
            tuple(freeze(d) for d in decisions),
            snapshot.events,
            tuple(freeze(d) for d in every),
            adjudication(head.document(), latest),
        )

    # --- checks ---------------------------------------------------------------------------

    def _cited(self, realm: str, tenant_id: str, member: str, ref: Any, pointer: str) -> None:
        if self.references is None:
            raise ProposalRefusal("unavailable", "references_unavailable")
        if not self.references.resolves(realm, tenant_id, member, plain(ref)):
            raise ProposalRefusal("invalid", "reference_unresolved", pointer)

    def _nearest(self, realm: str, ref: Mapping[str, Any], pointer: str) -> None:
        if ref.get("schema_uri") != E201_SCHEMA or ref.get("kind") not in (
            ONTOLOGY_VERSION_KIND,
            ONTOLOGY_TYPE_KIND,
        ):
            raise ProposalRefusal("invalid", "nearest_not_registered", pointer)
        if not active_in(self.ontology, realm, ref):
            raise ProposalRefusal("invalid", "nearest_not_registered", pointer)

    def _active(self, realm: str, ref: ContractRef) -> ModuleVersion | None:
        """A dependency resolves only while that exact version is active."""
        if not ref.versioned or not self.ontology.is_active(realm, ref):
            return None
        return self.ontology.resolve(realm, ref)

    def _duplicate(self, realm: str, signature: ModuleVersion) -> str | None:
        """The pointer of a proposed type that another module serves now with the same
        definition and grain (``None``: none)."""
        for state in self.ontology.modules(realm):
            if state.module_id == signature.module_id:
                continue
            served = [r for r in state.versions if self.ontology.is_served(realm, r.ref)]
            for i, mine in enumerate(signature.type_signatures):
                if any(
                    (t.definition, t.grain) == (mine.definition, mine.grain)
                    for record in served
                    for t in record.version.type_signatures
                ):
                    return f"/proposed_signature/type_signatures/{i}"
        return None

    def check(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], signature: ModuleVersion
    ) -> None:
        problems = signature_problems(signature, lambda ref: self._active(realm, ref))
        if problems:
            where = f"/proposed_signature{problems[0].pointer}"
            raise ProposalRefusal("invalid", "signature_invalid", where)
        if not set(signature.horizon_ids) <= set(body["family_ids"]):
            raise ProposalRefusal("invalid", "signature_beyond_families", "/family_ids")
        state = self.ontology.module(realm, signature.module_id)
        base = None if state is None else state.head.version
        if classify(base, signature).classification == BREAKING:
            if body["backward_compatibility"] != "migration_required":
                raise ProposalRefusal(
                    "invalid", "compatibility_understated", "/backward_compatibility"
                )
            if body["migration_plan_ref"] is None:
                raise ProposalRefusal("invalid", "migration_plan_required", "/migration_plan_ref")
        for i, ref in enumerate(body["nearest_existing_refs"]):
            self._nearest(realm, ref, f"/nearest_existing_refs/{i}")
        if not body["evidence_refs"]:
            raise ProposalRefusal("invalid", "evidence_required", "/evidence_refs")
        for member in ("evidence_refs", "counterexample_refs", "evaluation_case_refs"):
            for i, ref in enumerate(body[member]):
                self._cited(realm, tenant_id, member, ref, f"/{member}/{i}")
        if body["migration_plan_ref"] is not None:
            self._cited(
                realm,
                tenant_id,
                "migration_plan_ref",
                body["migration_plan_ref"],
                "/migration_plan_ref",
            )
        if body["scope"] == "shared":
            duplicate = self._duplicate(realm, signature)
            if duplicate is not None:
                raise ProposalRefusal("invalid", "duplicates_served_type", duplicate)
            assert self.references is not None  # checked by the evidence refs above
            bases = set()
            for i, ref in enumerate(body["evidence_refs"]):
                basis = self.references.basis(realm, tenant_id, plain(ref))
                if basis is None:
                    raise ProposalRefusal("invalid", "reference_unresolved", f"/evidence_refs/{i}")
                bases.add(basis)
            if len(bases) < SHARED_MIN_BASES:
                raise ProposalRefusal("invalid", "independent_support_required", "/evidence_refs")

    # --- acts -----------------------------------------------------------------------------

    @staticmethod
    def _version(
        body: Mapping[str, Any],
        identifier: str,
        number: str,
        actor: str,
        command: str,
        now: datetime,
    ) -> Version:
        return Version(
            freeze(extension_ref(identifier, number, body)),
            actor,
            command,
            now,
            freeze(plain(body)),
        )

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> RecordState:
        """Record a new extension draft (``sem_c12_4``)."""
        body, signature = decode_extension(raw)
        if body["expected_previous"] is not None:
            raise ProposalRefusal("invalid", "expected_previous_on_create", "/expected_previous")
        self.check(realm, tenant_id, body, signature)
        extension_id = scoped_id("ontology-extension", realm, tenant_id, command_id)
        version = self._version(body, extension_id, "1", actor, command_id, now)
        self._records.add(realm, tenant_id, extension_id, version)
        return self.require(realm, tenant_id, extension_id)

    def revise(
        self,
        realm: str,
        extension_id: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> RecordState:
        """A new version over exactly the head its ``expected_previous`` names (``sem_c12_5``).
        A revision is the repair of a withheld head (ADR-192): its new body is fully checked, so
        the head's withheld use does not refuse it; unknown control does."""
        body, signature = decode_extension(raw)
        current = self.require(realm, tenant_id, extension_id)
        expected = body["expected_previous"]
        if expected is None:
            raise ProposalRefusal("conflict", "expected_previous_missing", "/expected_previous")
        if current.lifecycle == "registered":
            raise ProposalRefusal("conflict", "extension_registered")
        if plain(expected) != e201_ref(current.head.ref):
            raise ProposalRefusal("conflict", "expected_previous_stale", "/expected_previous")
        unless_withheld(lambda: self.current_use(realm, tenant_id, current))
        self.check(realm, tenant_id, body, signature)
        self._records.append(
            realm,
            tenant_id,
            extension_id,
            current.head.ref,
            lambda n: self._version(body, extension_id, n, actor, command_id, now),
            changed="expected_previous_stale",
        )
        return self.require(realm, tenant_id, extension_id)

    def decide(
        self,
        realm: str,
        extension_id: str,
        request: ReviewRequest,
        *,
        tenant_id: str,
        reviewer_id: str,
        permissions: frozenset[str],
        authority: Mapping[str, str],
        command_id: str,
        now: datetime,
    ) -> tuple[RecordState, DecisionRecord]:
        """The ontology owner's adjudication of exactly the path's head (``sem_c12_6``). Only an
        approval relies on the head's use (ADR-192): a withheld head refuses it (``forbidden``
        with the reason), while a ``reject`` or ``request_changes`` that closes or returns the
        draft is recorded; unknown control refuses every decision."""
        current = self.require(realm, tenant_id, extension_id)
        candidate = request.candidate
        if (candidate.schema_uri, candidate.kind) != (SCHEMA_URI[EXTENSION_KIND], EXTENSION_KIND):
            raise ProposalRefusal("invalid", "target_wrong_kind", "/input/candidate_ref")
        if candidate.id != extension_id:
            raise ProposalRefusal("invalid", "target_differs", "/input/candidate_ref")
        if current.lifecycle == "registered":
            raise ProposalRefusal("conflict", "extension_registered")
        if DECISIONS.get(request.decision) == "reviewed":
            self.current_use(realm, tenant_id, current)
        else:
            unless_withheld(lambda: self.current_use(realm, tenant_id, current))
        try:
            record = self.book.record(
                self.targets,
                realm,
                tenant_id,
                request,
                reviewer_id=reviewer_id,
                permissions=permissions,
                authority=authority,
                command_id=command_id,
                now=now,
            )
        except ReviewRefusal as refusal:
            raise ProposalRefusal(
                cast(RefusalKind, refusal.kind), refusal.code, refusal.pointer
            ) from None
        return self.require(realm, tenant_id, extension_id), record

    def register_candidate(
        self, realm: str, extension_id: str, *, actor: str, command_id: str, now: datetime
    ) -> VersionRecord:
        """Hand a ``shared_candidate`` head's exact proposed signature to the ontology registry
        as a draft module version (a platform-scope act; module docstring)."""
        located = self.locate(extension_id)
        if located is None or located[0] != realm:
            raise ProposalRefusal("absent", "extension_absent")
        tenant = located[1]
        with self._registering:
            current = self.require(realm, tenant, extension_id)
            if current.adjudication != "shared_candidate" or current.lifecycle == "registered":
                raise ProposalRefusal("conflict", "not_a_shared_candidate")
            if len(current.author_ids) != 1:
                raise ProposalRefusal("conflict", "extension_authors_not_single")
            (author,) = current.author_ids
            signature = decode_module_version(current.head.document()["proposed_signature"])
            try:
                if self.ontology.module(realm, signature.module_id) is None:
                    record = self.ontology.create(realm, signature, author, command_id, now)
                else:
                    record = self.ontology.revise(
                        realm, signature.module_id, signature, author, command_id, now
                    )
            except RegistryRefusal as refusal:
                known = ("absent", "conflict", "forbidden")
                kind = cast(RefusalKind, refusal.kind if refusal.kind in known else "invalid")
                raise ProposalRefusal(kind, refusal.code) from None
            evidence = record.ref.to_json()  # the registered version's exact E201 ``Ref``
            head = current.head.ref
            self._records.note(
                realm,
                tenant,
                extension_id,
                Event(0, now, actor, "registered", head, head, (evidence,)),
            )
            return record

    def current_use(self, realm: str, tenant_id: str, state: RecordState) -> None:
        """Judge the head's cited evidence, counterexample, evaluation case and migration plan
        refs again now (a read serves a draft only while its evidence may be cited):
        ``forbidden`` ``reference_unresolved``, ``unavailable`` for unknown control or no seam."""
        body = state.head.document()
        try:
            for member in ("evidence_refs", "counterexample_refs", "evaluation_case_refs"):
                for i, ref in enumerate(body[member]):
                    self._cited(realm, tenant_id, member, ref, f"/{member}/{i}")
            if body["migration_plan_ref"] is not None:
                self._cited(realm, tenant_id, "migration_plan_ref", body["migration_plan_ref"],
                            "/migration_plan_ref")  # fmt: skip
        except ProposalRefusal as refusal:
            raise as_read_refusal(refusal) from None

    def require(self, realm: str, tenant_id: str, extension_id: str) -> RecordState:
        state = self.extension(realm, extension_id, tenant_id=tenant_id)
        if state is None:
            raise ProposalRefusal("absent", "extension_absent")
        return state


class ExtensionTarget:
    """The ``OntologyExtensionDraft`` adjudication target (only ``sem_c12_6`` reaches it): the
    subject is the exact head, its rubric the published adjudication rubric, its readouts the
    head's own evidence refs, its impact the head itself."""

    permission: Final = DECIDE_PERMISSION
    single_decision: Final = True

    def __init__(self, extensions: OntologyExtensions) -> None:
        self.extensions = extensions

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        if tenant_id is None or (cited.schema_uri, cited.kind) != (
            SCHEMA_URI[EXTENSION_KIND],
            EXTENSION_KIND,
        ):
            return None
        state = self.extensions.extension(realm, cited.id, tenant_id=tenant_id)
        if state is None:
            return None
        head = state.head
        return ReviewSubject(
            Locator(
                SCHEMA_URI[EXTENSION_KIND],
                EXTENSION_KIND,
                state.record_id,
                head.version,
                str(head.ref["digest"]),
            ),
            plain(head.ref),
            state.author_ids,
            EXTENSION_RUBRIC,
        )

    def evidence(
        self, realm: str, tenant_id: str | None, cited: Locator, role: EvidenceRole
    ) -> Mapping[str, str] | None:
        if tenant_id is None:
            return None
        if role == "rubric":
            if cited != EXTENSION_RUBRIC:
                return None
            return {
                "id": cited.id,
                "version": "1",
                "kind": cited.kind,
                "schema_version": "1",
                "digest": str(cited.digest),
            }
        for state in self.extensions.extensions(realm, tenant_id=tenant_id):
            head = state.head
            if role == "impact":
                if _same_locator(
                    Locator(
                        SCHEMA_URI[EXTENSION_KIND],
                        EXTENSION_KIND,
                        state.record_id,
                        head.version,
                        str(head.ref["digest"]),
                    ),
                    cited,
                ):
                    return {k: str(v) for k, v in head.ref.items()}
                continue
            for ref in head.document()["evidence_refs"]:
                found = _locator_of(ref)
                if found is not None and _same_locator(found, cited):
                    return {
                        "id": found.id,
                        "version": str(found.version),
                        "kind": found.kind,
                        "schema_version": "1",
                        "digest": str(found.digest),
                    }
        return None

    def check(self, subject: ReviewSubject, decision: str, review: Any) -> Sequence[str]:
        located = self.extensions.locate(subject.current.id)
        if located is None:
            return ["candidate_changed"]
        realm, tenant = located
        state = self.extensions.extension(realm, subject.current.id, tenant_id=tenant)
        if state is None or state.head.version != subject.current.version:
            return ["candidate_changed"]
        request: ReviewRequest = review
        body = state.head.document()
        evidence = [_locator_of(r) for r in body["evidence_refs"]]
        if not request.readouts or not all(r in evidence for r in request.readouts):
            return ["readout_not_extension_evidence"]
        impact = Locator(
            SCHEMA_URI[EXTENSION_KIND],
            EXTENSION_KIND,
            state.record_id,
            state.head.version,
            str(state.head.ref["digest"]),
        )
        if request.impact != impact:
            return ["impact_not_extension"]
        if decision != "reviewed":
            return []
        if out_of_horizon(body):
            return ["out_of_horizon"]
        try:
            _, signature = decode_extension(body)
            self.extensions.check(realm, tenant, body, signature)
        except ProposalRefusal as refusal:
            if refusal.kind == "unavailable":
                raise
            return [refusal.code]
        return []


def _same_locator(left: Locator, right: Locator) -> bool:
    return (left.schema_uri, left.kind, left.id, left.version, left.digest) == (
        right.schema_uri,
        right.kind,
        right.id,
        right.version,
        right.digest,
    )
