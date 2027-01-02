"""The C201-UI06 candidate triage and exact per-use admission owner on the shared protocol.

``CandidateAdmissionOwner`` installs the handlers of ``c201_ui06_4`` (triage a candidate),
``c201_ui06_5`` (review one exact use), ``c201_ui06_6`` (author an admission proposal draft) and
``c201_ui06_7`` (the review owner's activation decision) on the shared command registry
(``with_handler`` only), each under the ``candidate admission`` purpose only, so every one runs
after the shared protocol's admission, idempotency, scope, policy-epoch, control-generation and
budget-root checks, and the browser and API clients reach the same handler. It installs the
closed authoring kind ``AdmissionProposalDraft`` (``with_kind``) for its immutable read only:
the kind's author permission is "use existing owning command permission", which the generic
authoring create never grants (403), so a proposal is authored through ``c201_ui06_6`` alone.
``read_candidates`` serves the three reads (``c201_ui06_1``-``3``) after the same current-scope
check.

Each handler decodes its closed E201 input (malformed: 400 with every field pointer) and hands it,
with the caller's realm and server-derived principal and tenant, to ``engine.admission``, whose
refusal comes before any change: absent 404, another tenant's or a shared candidate 403, stale
head or reliance 409, a stale policy epoch 412, invalid meaning 422, unknown current control or
policy 503. ``target_head`` gives the shared admission the candidate's transport ETag and head
reference, so a stale triage preview is 412.

Nothing is connected in the shipped runtime (``Runtime.admission`` is ``None``): every UI06 route
refuses with a typed 503 (ADR-140).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import (
    DECISION_KIND,
    DISPOSITIONS,
    EVALUATION_KIND,
    PROPOSAL_KIND,
    PROPOSAL_SCHEMA,
    RESOURCE_KIND,
    ActivationInput,
    AdmissionRefusal,
    CandidateAdmission,
    Cited,
    ProposalBody,
    RecordVersion,
    TriageInput,
    UseReviewInput,
    use_scope_shape_valid,
)
from engine.security import DigestKey, SecurityContext
from engine.source_catalog import CATALOG_OBJECT_SCHEMA, GROUP_KIND, OBJECT_KINDS, CatalogRef

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    FieldReader,
    Invocation,
    KindOwner,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from ..source_catalog import catalog_document
from ..source_catalog import catalog_wire as wire
from . import projection

ADMISSION_PURPOSE: Final = "candidate admission"
READS: Final = ("c201_ui06_1", "c201_ui06_2", "c201_ui06_3")
COMMANDS: Final = ("c201_ui06_4", "c201_ui06_5", "c201_ui06_6", "c201_ui06_7")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}


def _refused(refusal: AdmissionRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _cited(value: Ref) -> Cited:
    return Cited(value.schema_uri, value.kind, value.id, value.version, value.digest)


def _candidate(value: Ref, identifier: str) -> CatalogRef:
    """The exact catalog object head a triage names (422 otherwise)."""
    if (
        value.version is None
        or value.digest is None
        or value.kind not in OBJECT_KINDS
        or value.schema_uri != CATALOG_OBJECT_SCHEMA
    ):
        raise CommandRefusal("invalid_semantics", 422, "candidate_ref_not_exact")
    if value.id != identifier:
        raise CommandRefusal("invalid_semantics", 422, "candidate_ref_differs")
    return CatalogRef(value.kind, value.id, value.version, value.digest)


def _scope_document(reader: FieldReader, value: object, pointer: str) -> dict[str, Any]:
    """A closed F1 ``UseScope`` document (400 with its pointer when it is not one)."""
    if type(value) is not dict:
        reader.fail(pointer, "type")
        return {}
    if not use_scope_shape_valid(value):
        reader.fail(pointer, "use_scope_shape")
    return value


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


class CandidateAdmissionOwner:
    """The owner of the C201-UI06 handlers, reads and proposal kind (module docstring)."""

    def __init__(
        self, desk: CandidateAdmission, operations: Catalog, pseudonyms: DigestKey | None = None
    ) -> None:
        self.desk = desk
        self.operations = operations
        # The history pseudonym key: process-local, like the desk it describes (ADR-124 §6).
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with this owner's four command handlers, each under the admission
        purpose only, and the ``AdmissionProposalDraft`` kind's immutable read. A runtime with
        several kind owners passes the one ``StoredKinds`` they share (default: this owner's
        own lookup)."""
        handlers = {
            "c201_ui06_4": self.triage,
            "c201_ui06_5": self.review_use,
            "c201_ui06_6": self.propose,
            "c201_ui06_7": self.activate,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=ADMISSION_PURPOSE
            )
        kind = KindOwner(author=self._author_generic, read=self.read_proposal)
        return registry.with_kind(PROPOSAL_KIND, kind, stored_kinds or self.stored_kind)

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's proposal (``None``: absent to it)."""
        if self.desk.tenant_of(realm, artifact_id) != tenant_id:
            return None
        return PROPOSAL_KIND, ADMISSION_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The candidate's current transport head for a triage (``None``: absent)."""
        if operation_id != "c201_ui06_4":
            return None
        names = {p.name: p.value for p in path_parameters}
        state = self.desk.catalog.record(scope.realm, names.get("id", ""))
        if state is None or state.kind == GROUP_KIND:
            return None
        # Another tenant's head never counts this candidate's admission activity (no disclosure).
        own = state.tenant_id is not None and state.tenant_id == scope.tenant_id
        admission = self.desk.state(scope.realm, state.record_id) if own else None
        return TargetHead(projection.etag(state, admission), (wire(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def triage(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui06_4``: one triage decision on the candidate at its exact head."""
        tenant = _tenant(invocation)
        review = decode_review_input(invocation.input)
        identifier = next(p.value for p in invocation.path_parameters if p.name == "id")
        candidate = _candidate(review.candidate_ref, identifier)
        given = TriageInput(
            candidate,
            review.decision,
            tuple(_cited(r) for r in review.readout_refs if r.kind == RESOURCE_KIND),
            tuple(_cited(r) for r in (review.rubric_ref, *review.readout_refs, review.impact_ref)),
            tuple(_cited(r) for r in review.remaining_obligation_refs),
        )
        try:
            advanced = self.desk.triage(
                invocation.realm, identifier, given, invocation.principal_id,
                invocation.command_id, invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except AdmissionRefusal as refusal:
            raise _refused(refusal) from None
        after = candidate if advanced is None else advanced.ref
        return self._result(invocation, wire(after), (wire(after),), "candidate triage")

    def review_use(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui06_5``: evaluate one exact use tuple with the sole evaluator."""
        tenant = _tenant(invocation)
        reader = FieldReader()
        names = ("scope", "instrument_refs", "input_lineage_refs", "expected_policy_epoch")
        got = reader.members(invocation.input, "/input", names)
        scope = _scope_document(reader, got.get("scope"), "/input/scope")
        instruments = reader.refs(got.get("instrument_refs"), "/input/instrument_refs")
        lineage = reader.refs(got.get("input_lineage_refs"), "/input/input_lineage_refs")
        epoch = got.get("expected_policy_epoch")
        if "expected_policy_epoch" in got and (type(epoch) is not int or epoch < 0):
            reader.fail("/input/expected_policy_epoch", "type")
        reader.done("use_review_shape")
        versions = []
        for index, item in enumerate(lineage):
            if item.version is None:
                raise CommandRefusal(
                    "invalid_semantics", 422, "lineage_ref_unversioned",
                    field_errors=[FieldError(f"/input/input_lineage_refs/{index}", "version")],
                )  # fmt: skip
            versions.append(RecordVersion(item.id, item.version))
        given = UseReviewInput(
            scope, tuple(_cited(r) for r in instruments), tuple(versions), int(epoch or 0)
        )
        try:
            review = self.desk.review_use(
                invocation.realm, given, invocation.principal_id, invocation.command_id,
                invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except AdmissionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.ref(review.ref)
        return self._result(invocation, result, (result,), "use review")

    def propose(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui06_6``: append an admission proposal draft version."""
        tenant = _tenant(invocation)
        body = _decode_proposal(invocation.input)
        try:
            proposal = self.desk.propose(
                invocation.realm, body, invocation.principal_id, invocation.command_id,
                invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except AdmissionRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.ref(proposal.ref)
        return self._result(invocation, result, (result,), "admission proposal version")

    def activate(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui06_7``: the review owner's decision over an exact proposal head."""
        tenant = _tenant(invocation)
        review = decode_review_input(invocation.input)
        proposal = review.candidate_ref
        if (
            proposal.version is None
            or proposal.kind != PROPOSAL_KIND
            or proposal.schema_uri != PROPOSAL_SCHEMA
        ):
            raise CommandRefusal("invalid_semantics", 422, "proposal_ref_not_exact")
        evaluations = [r for r in review.readout_refs if r.kind == EVALUATION_KIND]
        if len(evaluations) > 1:
            raise CommandRefusal("invalid_semantics", 422, "evaluation_ambiguous")
        given = ActivationInput(
            _cited(proposal),
            review.decision,
            tuple(_cited(r) for r in review.readout_refs if r.kind == DECISION_KIND),
            _cited(evaluations[0]) if evaluations else None,
            tuple(_cited(r) for r in (review.rubric_ref, *review.readout_refs, review.impact_ref)),
            tuple(_cited(r) for r in review.remaining_obligation_refs),
        )
        try:
            self.desk.activate(
                invocation.realm, given, invocation.principal_id, invocation.command_id,
                invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except AdmissionRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, proposal, (proposal,), "activation decision")

    @staticmethod
    def _author_generic(invocation: Invocation) -> OwnerResult:
        """The generic authoring create never reaches here (its permission is the owning
        command's, which grants nothing by itself); refuse it if it ever does."""
        raise CommandRefusal("forbidden", 403, "owning_command_only")

    @staticmethod
    def _result(
        invocation: Invocation, target: Ref, results: tuple[Ref, ...], unit: str
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=results,
            audit_ref=_audit(invocation),
        )

    # --- reads ------------------------------------------------------------------------------

    def read_proposal(
        self,
        scope: GrantScope,
        artifact_id: str,
        version: str | None,
        now: datetime,
        invocation: ReadInvocation,
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """The authoring read of one admission proposal (``None``: absent to the caller)."""
        versions = self.desk.proposal(scope.realm, artifact_id)
        if not versions or versions[0].tenant_id != scope.tenant_id:
            return None
        chosen = versions[-1] if version is None else next(
            (v for v in versions if v.number == version), None
        )  # fmt: skip
        if chosen is None:
            return None
        state = projection.proposal_state(versions, scope, self.operations, now)
        return state, projection.authored_document(chosen, scope, self.pseudonyms)

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        realm = grant.realm
        if operation_id == "c201_ui06_1":
            heads = [
                s for s in self.desk.catalog.objects(realm) if only is None or s.record_id == only
            ]
            start = 0
            if cursor is not None:
                found = [i for i, s in enumerate(heads) if s.head.ref.digest == cursor]
                if not found and re.fullmatch(r"[0-9a-f]{64}", cursor):
                    raise CommandRefusal("expired", 410, "cursor_expired")
                if not found:
                    raise CommandRefusal("invalid_request", 400, "cursor_parameter")
                start = found[0] + 1
            shown = heads[start : start + limit]
            more = shown[-1].head.ref.digest if start + limit < len(heads) else None
            items = [catalog_document(s, s.head, grant, self.pseudonyms) for s in shown]
            return page(items, more, [], grant, "CandidatePage")
        state = self.desk.catalog.record(realm, identifier)
        if state is None or state.kind == GROUP_KIND:
            raise CommandRefusal("absent", 404, "candidate_absent")
        own = state.tenant_id is not None and state.tenant_id == grant.tenant_id
        admission = self.desk.state(realm, state.record_id) if own else None
        if operation_id == "c201_ui06_2":
            reliance = self.desk.reliance(realm, state.record_id, now) if own else ()
            return {
                "state": projection.candidate_state(
                    state,
                    admission,
                    reliance,
                    self.desk.lifecycles(),
                    grant,
                    self.operations,
                    now,
                ),
                "document": catalog_document(state, state.head, grant, self.pseudonyms),
            }
        if not own:
            return history_page([], cursor, limit, only, grant, "CandidateHistory",
                                [projection.ADMISSION_WITHHELD])  # fmt: skip
        events = () if admission is None else admission.events
        entries = projection.history(events, receipt, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "CandidateHistory")


def _decode_proposal(plain: object) -> ProposalBody:
    """A closed E201 ``AdmissionProposalDraft`` at ``/input`` (400 with every field error)."""
    reader = FieldReader()
    names = ("name", "version", "expected_previous", "resource_ref", "requested_scope",
             "evidence_refs", "field_policy_refs", "uncertainties", "requested_disposition",
             "review_owner")  # fmt: skip
    got = reader.members(plain, "/input", names)
    name = reader.text(got.get("name"), "/input/name")
    version = reader.text(got.get("version"), "/input/version")
    previous_raw = got.get("expected_previous")
    previous = None
    if previous_raw is not None:
        previous = reader.ref(previous_raw, "/input/expected_previous")
    resource = reader.ref(got.get("resource_ref"), "/input/resource_ref")
    scope = _scope_document(reader, got.get("requested_scope"), "/input/requested_scope")
    evidence = reader.refs(got.get("evidence_refs"), "/input/evidence_refs")
    policies = reader.refs(got.get("field_policy_refs"), "/input/field_policy_refs")
    for member, items in (("evidence_refs", evidence), ("field_policy_refs", policies)):
        if len(items) > 1000:
            reader.fail(f"/input/{member}", "max_items")
    uncertainties = reader.items(got.get("uncertainties"), "/input/uncertainties", 1000)
    for index, text in enumerate(uncertainties):
        reader.text(text, f"/input/uncertainties/{index}", 4096)
    disposition = got.get("requested_disposition")
    if "requested_disposition" in got and disposition not in DISPOSITIONS:
        reader.fail("/input/requested_disposition", "enum")
    owner = reader.text(got.get("review_owner"), "/input/review_owner")
    reader.done("admission_proposal_shape")
    return ProposalBody(
        name, version, None if previous is None else _cited(previous), _cited(resource), scope,
        tuple(_cited(r) for r in evidence), tuple(_cited(r) for r in policies),
        tuple(uncertainties), str(disposition), owner,
    )  # fmt: skip


def read_candidates(
    service: CommandService,
    owner: CandidateAdmissionOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI06 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, ADMISSION_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "candidate_admission_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> str | None:
        # Only the caller's own retained receipt, as the receipt read itself answers it.
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        return entry.operation.operation_id

    return owner.read(operation_id, grant, identifier, query, receipt, now)
