"""The E201-EVAL frame, label, metric-policy, split-policy and rubric owner on the shared protocol.

``EvaluationDesignOwner`` installs the handlers of ``e201_evaluation_frames_create``/``_decide``
(a frame draft; its freeze), ``e201_evaluation_labels_create``/``_decide`` (a label; its
adjudication), ``e201_evaluation_metric_policies_post``, ``e201_evaluation_split_policies_post``
and ``e201_evaluationrubric_propose`` on the shared command registry (``with_handler`` only), each
under the ``evaluation design`` purpose, so every one runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. It installs the six closed authored kinds
(``EvaluationOpportunityManifest``, ``StrataPolicy``, ``EvaluationRuleSet``,
``MinimumSamplePolicy``, ``ConfidenceMethod``, ``PromotionPredicate``) and the prospective study
protocol (``StudyProtocolV1``: SP-AUTHOR in the registry, EVAL01B, ADR-230; its authoring read
names the protocol's undecided values and each cited evidence item the reader may not read now)
and the first-complete milestone protocol (``MilestoneProtocolV1``: MP-AUTHOR in the registry,
PROOF03A, ADR-238; authored only under the trusted BR-PROOF ``author`` phase, else 503
``milestone_phase_untrusted``; its authoring read names the head's pending decisions and checks
and the later duties it leaves, ``MILESTONE_DUTIES``, with each duty's next operation and its
catalog owner as an ``unsupported`` action and its typed reason, and a superseded version) with
``with_kind``: the
generic authoring create reaches this owner's author under the kind's own permission, and only
under the evaluation design purpose. ``read_evaluation_design`` serves the eight reads
(``e201_eval_1``-``3``, the frame, label, metric-policy, split-policy and rubric reads) after the
same current-scope check.

A body is decoded by ``engine.evaluation_design`` (a closed schema failure is 422 with its
pointer; a NUL in stored text is 400 ``nul_character``, as ADR-151); the registry's refusals map to
absent 404, conflict 409, forbidden 403, invalid meaning 422, stale 412 and unknown authority 503
(an unanswered appointment or evidence owner). A label is protected: the label read answers its
labeler, or an appointed adjudicator once labeling has closed (``label_readable``); anyone else is
the safe absent 404. A label read by anyone but its labeler is recorded (``read_label``): that
principal never labels the claim afterwards (ADR-227). The corpus and workload reads name a
label's ref and its evidence omissions only to its own labeler, so they serve every other reader
the same shape before and after labeling closes and never a ref whose digest a dictionary over
the small verdict space could invert (ADR-228). An adjudicator is handed a label's head ref only
through ``read_label``: the label read, or the adjudication precondition (``target_head``), which
reads the label as the caller and so records the read; a caller the read rules refuse gets the
safe absent 404 there too. A corpus read of a frame that is not the caller's tenant's is 404.
A frozen frame's corpus (its opportunities, omitted refs, partitions and strata) is served by the
workload reads: ``e201_eval_1`` with ``filter_ref`` the frame's ID lists the frame and its corpus,
``e201_eval_2`` answers one frozen opportunity by its ref ID (``projection``, ADR-226 §2). A
freeze or adjudication takes the E201 ``ReviewInput`` (its ``candidate_ref`` is the typed expected
head; the admission token never substitutes). The actor is the minted ``SecurityContext``'s
principal, so an independent freezer, labeler or adjudicator is an actual distinct principal;
whether that principal holds a current appointment is the ``ReviewerAuthorities`` seam's answer,
never a role label.
``target_head`` gives the shared admission a frame's or label's transport ETag and head, so a
stale preview is 412. A tenantless grant would act platform-wide: 403 ``platform_scope_required``
(D-OPS03-10). An exact decimal is served as the JSON float equal to it, or refused 503
``exact_number_unservable`` (ADR-183 §9). Nothing is connected in the shipped runtime
(``Runtime.evaluation_design`` is ``None``): every route is a typed 503 (ADR-225).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Any, Final

from engine.evaluation_design import (
    AUTHORED_KINDS,
    FRAME_KIND,
    LABEL_KIND,
    METRIC_KIND,
    MILESTONE_KIND,
    MILESTONE_ROLE_NAMES,
    OPPORTUNITY_KIND,
    PARTITION_KIND,
    PROTOCOL_KIND,
    RUBRIC_KIND,
    SPLIT_KIND,
    STRATUM_KIND,
    DesignRefusal,
    EvaluationDesigns,
    RecordState,
    Version,
    cited_evidence,
    same,
)
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
    AuthoredReader,
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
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
from ..resources import E201, history_page, page, query_parameters, servable
from . import projection

if TYPE_CHECKING:
    from .milestone_phases import MilestonePhases

EVALUATION_DESIGN_PURPOSE: Final = "evaluation design"
# The closed authoring kinds this owner installs: the six authored kinds, the prospective
# study protocol (EVAL01B, ADR-230), which passes its own SP-AUTHOR gate in the registry, and the
# first-complete milestone protocol (PROOF03A, ADR-238), which passes MP-AUTHOR there.
OWNED_AUTHORING_KINDS: Final = (*AUTHORED_KINDS, PROTOCOL_KIND, MILESTONE_KIND)
# The duties a milestone protocol leaves to later acts, named on every read of its head (never a
# prerequisite of authoring or a run; BR-PROOF ``author``: "Save draft with explicit pending
# duties").
MILESTONE_DUTIES: Final = (
    *(f"pending_duty:{role}_run" for role in MILESTONE_ROLE_NAMES),
    *(f"pending_duty:{role}_readout" for role in MILESTONE_ROLE_NAMES),
    "pending_duty:descriptive_lock",
    "pending_duty:complete_readiness",
)
# Each command: (record kind, create | freeze | adjudicate).
_COMMANDS: Final = {
    "e201_evaluation_frames_create": (FRAME_KIND, "create"),
    "e201_evaluation_frames_decide": (FRAME_KIND, "freeze"),
    "e201_evaluation_labels_create": (LABEL_KIND, "create"),
    "e201_evaluation_labels_decide": (LABEL_KIND, "adjudicate"),
    "e201_evaluation_metric_policies_post": (METRIC_KIND, "create"),
    "e201_evaluation_split_policies_post": (SPLIT_KIND, "create"),
    "e201_evaluationrubric_propose": (RUBRIC_KIND, "create"),
}
# Each read: (record kind, workloads | workload | history | body | state).
_READS: Final = {
    "e201_eval_1": (FRAME_KIND, "workloads"),
    "e201_eval_2": (FRAME_KIND, "workload"),
    "e201_eval_3": (FRAME_KIND, "history"),
    "e201_evaluation_frames_read": (FRAME_KIND, "body"),
    "e201_evaluation_labels_read": (LABEL_KIND, "body"),
    "e201_evaluation_metric_policies_get": (METRIC_KIND, "state"),
    "e201_evaluation_split_policies_get": (SPLIT_KIND, "state"),
    "e201_evaluationrubric_inspect": (RUBRIC_KIND, "state"),
}
COMMANDS: Final = tuple(_COMMANDS)
READS: Final = tuple(_READS)
_UNIT: Final = {
    FRAME_KIND: "frame version",
    LABEL_KIND: "label",
    METRIC_KIND: "metric policy",
    SPLIT_KIND: "split policy",
    RUBRIC_KIND: "rubric",
}
_ABSENT: Final = {
    FRAME_KIND: "frame",
    LABEL_KIND: "label",
    METRIC_KIND: "metric_policy",
    SPLIT_KIND: "split_policy",
    RUBRIC_KIND: "rubric",
}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256
# A workload page stops before this many bytes of items (as the other owners' pages do).
PAGE_BYTES: Final = 1_048_576


# Refusal codes with their own transport status: stored text never holds a NUL (400, ADR-151).
_SPECIFIC: Final = {"nul_character": ("invalid_request", 400)}


def _refused(refusal: DesignRefusal) -> CommandRefusal:
    code, status = _SPECIFIC.get(refusal.code) or _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        errors = [FieldError(f"/input{refusal.pointer.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(path_parameters: Sequence[PathParameter]) -> str:
    return next((p.value for p in path_parameters if p.name == "id"), "")


def _review(raw: object) -> dict[str, Any]:
    review = decode_review_input(raw)
    return {
        "candidate_ref": review.candidate_ref.wire(),
        "decision": review.decision,
        "rubric_ref": review.rubric_ref.wire(),
        "readout_refs": [r.wire() for r in review.readout_refs],
        "impact_ref": review.impact_ref.wire(),
        "remaining_obligation_refs": [r.wire() for r in review.remaining_obligation_refs],
    }


class EvaluationDesignOwner:
    """The owner of the E201-EVAL design handlers, authored kinds and reads (module docstring)."""

    def __init__(
        self,
        designs: EvaluationDesigns,
        operations: Catalog,
        *,
        pseudonyms: DigestKey | None = None,
        clock: Callable[[], datetime] | None = None,
        milestones: MilestonePhases | None = None,
    ) -> None:
        from .milestone_phases import MilestonePhases

        self.designs = designs
        self.operations = operations
        # The one BR-PROOF guard the authoring read of a milestone protocol asks (MP-READ); a
        # runtime that connects a role-chain owner passes the guard it built (ADR-239).
        self.milestones = milestones or MilestonePhases(designs, operations)
        self.pseudonyms = pseudonyms or DigestKey.generate()
        # The shared service's clock (the runtime that connects this owner passes it): the
        # adjudication precondition judges the caller's label read at this time.
        self.clock = clock or (lambda: datetime.now(UTC))

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with the seven handlers under the evaluation design purpose and the six
        authored kinds. A runtime with several kind owners passes the one ``StoredKinds`` they
        share (default: this owner's own lookup)."""
        for operation_id in COMMANDS:
            handler: CommandHandler = self._handler(operation_id)
            registry = registry.with_handler(
                operation_id, handler, purpose=EVALUATION_DESIGN_PURPOSE
            )
        lookup = stored_kinds or self.stored_kind
        for kind in OWNED_AUTHORING_KINDS:
            owner = KindOwner(author=self._author(kind), read=self._authored_reader(kind))
            registry = registry.with_kind(kind, owner, lookup)
        return registry

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's authored artifact."""
        record = self.designs.record(realm, artifact_id, tenant_id=tenant_id)
        if record is None or record.kind not in OWNED_AUTHORING_KINDS:
            return None
        return record.kind, EVALUATION_DESIGN_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """A frame's or label's current transport head for its freeze or adjudication. A
        label's head (its ref, and the transport ETag cut from its digest) is handed only to a
        caller who may read the label now, through ``read_label``, which records a read by
        anyone but its labeler; anyone else gets ``None`` (the safe absent 404, ADR-228)."""
        kind, act = _COMMANDS.get(operation_id, ("", ""))
        if act not in ("freeze", "adjudicate") or scope.tenant_id is None:
            return None
        identifier = _identifier(path_parameters)
        if kind == LABEL_KIND:
            try:
                state = self.designs.read_label(
                    scope.realm,
                    identifier,
                    tenant_id=scope.tenant_id,
                    reader=scope.principal_id,
                    now=self.clock(),
                )
            except DesignRefusal as refusal:
                raise _refused(refusal) from None
        else:
            state = self.designs.record(scope.realm, identifier, tenant_id=scope.tenant_id)
        if state is None or state.kind != kind:
            return None
        return TargetHead(projection.etag(state), (projection.wire_ref(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def _result(self, invocation: Invocation, state: RecordState) -> OwnerResult:
        target = projection.wire_ref(state.head.ref)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, _UNIT.get(state.kind, "authored version"), None),
            result_refs=(target,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _common(self, invocation: Invocation, operation_id: str) -> dict[str, Any]:
        return {
            "tenant_id": _tenant(invocation.tenant_id),
            "actor": invocation.principal_id,
            "command_id": invocation.command_id,
            "operation_id": operation_id,
            "now": invocation.now,
        }

    def _handler(self, operation_id: str) -> CommandHandler:
        kind, act = _COMMANDS[operation_id]

        def handle(invocation: Invocation) -> OwnerResult:
            common = self._common(invocation, operation_id)
            realm = invocation.realm
            try:
                if act == "create":
                    state = self.designs.create(realm, kind, invocation.input, **common)
                    return self._result(invocation, state)
                review = _review(invocation.input)
                identifier = _identifier(invocation.path_parameters)
                if act == "freeze":
                    state, decision = self.designs.freeze(realm, identifier, review, **common)
                else:
                    state, decision = self.designs.adjudicate(realm, identifier, review, **common)
            except DesignRefusal as refusal:
                raise _refused(refusal) from None
            result = self._result(invocation, state)
            decided = projection.wire_ref(decision["ref"])
            return OwnerResult(
                target_ref=result.target_ref,
                job_id=None,
                producer_state="succeeded",
                progress=result.progress,
                result_refs=(*result.result_refs, decided),
                audit_ref=result.audit_ref,
            )

        return handle

    def _author(self, kind: str) -> CommandHandler:
        def author(invocation: Invocation) -> OwnerResult:
            """The generic authoring create of one closed authored kind."""
            if invocation.purpose != EVALUATION_DESIGN_PURPOSE:
                raise CommandRefusal("forbidden", 403, "purpose_differs")
            if kind == MILESTONE_KIND and invocation.phase != "author":
                # BR-PROOF: the shared protocol selects the author phase from the operation ID;
                # any other phase (or none) is not a trusted milestone authoring.
                raise CommandRefusal("dependency_unavailable", 503, "milestone_phase_untrusted")
            common = self._common(invocation, invocation.operation_id)
            raw = invocation.input
            body = raw.get("body") if type(raw) is dict else None
            try:
                state = self.designs.author(invocation.realm, kind, body, **common)
            except DesignRefusal as refusal:
                refused = _refused(refusal)
                errors = [
                    FieldError(f"/input/body{e.pointer.removeprefix('/input')}", e.code)
                    for e in refused.field_errors
                ]
                raise CommandRefusal(
                    refused.code, refused.status, refused.guard, field_errors=errors
                ) from None
            return self._result(invocation, state)

        return author

    # --- reads ------------------------------------------------------------------------------

    def _authored_reader(self, kind: str) -> AuthoredReader:
        def read(
            scope: GrantScope,
            artifact_id: str,
            version: str | None,
            now: datetime,
            invocation: ReadInvocation,
        ) -> tuple[dict[str, Any], dict[str, Any]] | None:
            """The authoring read of one authored-kind version (``invocation``: the shared
            protocol's trusted read, which a milestone protocol's read hands to the guard)."""
            if scope.tenant_id is None:
                return None
            record = self.designs.record(scope.realm, artifact_id, tenant_id=scope.tenant_id)
            if record is None or record.kind != kind:
                return None
            chosen = record.head if version is None else record.version(version)
            if chosen is None:
                return None
            omissions = projection.authored_omissions(chosen)
            if kind == PROTOCOL_KIND:
                omissions += self._evidence_omissions(chosen, scope, now)
            actions: list[dict[str, Any]] = []
            if kind == MILESTONE_KIND:
                # MP-READ through the one guard, under the read phase the shared protocol
                # selected: the version's current pending state, judged now for the reader.
                admitted = self.milestones.admit(
                    invocation, stored_protocol_ref=chosen.ref, stored_task_kind=None,
                    submitted_role=None,
                )  # fmt: skip
                omissions += admitted.pending
                if same(chosen.ref, record.head.ref):
                    omissions += MILESTONE_DUTIES
                    actions = projection.milestone_actions(self.operations, chosen.ref)
            state = projection.resource_state(
                record,
                scope,
                self.operations,
                now,
                omissions=omissions,
                actions=actions,
                links=[],
            )
            document = projection.authored_document(chosen, scope, self.pseudonyms)
            return servable(state), servable(document)

        return read

    def _evidence_omissions(self, chosen: Version, scope: GrantScope, now: datetime) -> list[str]:
        """Each evidence item a protocol version cites that the reader may not read now, by
        pointer (the body keeps every ref: an inaccessible item is named, never dropped)."""
        omissions = []
        for pointer, item in cited_evidence(chosen.body()):
            access = self.designs.evidence.access(
                scope.realm, _tenant(scope.tenant_id), scope.principal_id, item, now
            )
            if access != "accessible":
                reason = "inaccessible" if access == "inaccessible" else "access_unknown"
                omissions.append(f"evidence_{reason}:{pointer}")
        return omissions

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the eight reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        kind, shape = _READS[operation_id]
        if shape == "workloads":
            cursor, limit, only = query_parameters(query)
            return self._workload_page(cursor, limit, only, grant, now)
        if shape != "history" and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        state = self.designs.record(realm, identifier, tenant_id=tenant)
        if shape == "workload" and state is None:
            found = self.designs.opportunity_by_id(realm, tenant, identifier)
            if found is not None:
                resource, status = self._opportunity(found[0], found[1], grant, now)
                return {"state": resource, "document": status}
        if state is None or state.kind != kind:
            raise CommandRefusal("absent", 404, f"{_ABSENT[kind]}_absent")
        if shape == "history":
            cursor, limit, only = query_parameters(query)
            entries = projection.history(state.events, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        if shape == "workload":
            resource, status = self._workload(state, grant, now)
            return {"state": resource, "document": status}
        if shape == "body":
            if kind == LABEL_KIND:
                try:  # a read by anyone but the labeler is recorded (ADR-227)
                    readable = self.designs.read_label(
                        realm, identifier, tenant_id=tenant, reader=grant.principal_id, now=now
                    )
                except DesignRefusal as refusal:
                    raise _refused(refusal) from None
                if readable is None:
                    raise CommandRefusal("absent", 404, "label_absent")
                state = readable
            body: dict[str, Any] = servable(state.head.body())
            return body
        document = state.derived_document() if kind == SPLIT_KIND else state.head.body()
        omissions = (
            projection.metric_omissions(state)
            if kind == METRIC_KIND
            else projection.split_omissions(state)
            if kind == SPLIT_KIND
            else []
        )
        resource_state = projection.resource_state(
            state,
            grant,
            self.operations,
            now,
            omissions=omissions,
            actions=projection.record_actions(state, grant, self.operations),
            links=[projection.read_link(state)],
        )
        served: dict[str, Any] = servable({"state": resource_state, "document": document})
        return served

    def _workload(
        self, state: RecordState, grant: GrantScope, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        realm = grant.realm
        blockers = self.designs.freeze_blockers(realm, state)
        omissions = projection.frame_omissions(state, blockers)
        if state.frozen is not None:
            for label in self.designs.labels_in(realm, state):
                if label.author_id != grant.principal_id:
                    continue  # another's label: its ID and evidence are never named (ADR-228)
                for code in self.designs.evidence_omissions(realm, label, grant.principal_id, now):
                    reason, pointer = code.split(":", 1)
                    omissions.append(f"{reason}:{label.record_id}:{pointer}")
        resource = projection.resource_state(
            state,
            grant,
            self.operations,
            now,
            omissions=omissions,
            actions=projection.frame_actions(state, grant, self.operations, blockers),
            links=projection.frame_links(state),
        )
        status = projection.status_document(state, resource, self.designs.labeled(realm, state))
        return servable(resource), servable(status)

    def _workload_status(
        self, state: RecordState, grant: GrantScope, now: datetime
    ) -> dict[str, Any]:
        return self._workload(state, grant, now)[1]

    def _opportunity(
        self, frame: RecordState, entry: Mapping[str, Any], grant: GrantScope, now: datetime
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """One frozen opportunity of ``frame`` as the reader may see it (projection)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        frozen = frame.frozen or {}
        labels = self.designs.labels_on(realm, tenant, str(entry["ref"]["id"]))
        current = [s for s in labels if s.lifecycle != "superseded"]
        # Only the reader's own labels: another's ref is never served here, even to an
        # adjudicator who may read it (its digest would reveal the verdict unrecorded, and its
        # appearance that labeling has closed; ADR-228).
        own = [s.head.ref for s in current if s.author_id == grant.principal_id]
        omissions = projection.exclusion_omissions(entry)
        for index, item in enumerate(entry["evidence_refs"]):
            access = self.designs.evidence.access(realm, tenant, grant.principal_id, item, now)
            if access != "accessible":
                reason = "inaccessible" if access == "inaccessible" else "access_unknown"
                omissions.append(f"evidence_{reason}:/evidence_refs/{index}")
        included = entry["disposition"] == "included"
        partition = entry["partition"]
        related = [frozen["partition_refs"][partition]] if included and partition else []
        actions = [projection.label_action(grant, self.operations)] if included else []
        return projection.corpus_status(
            frame,
            OPPORTUNITY_KIND,
            entry["ref"],
            str(entry["disposition"]),
            grant,
            now,
            omissions=omissions,
            actions=actions,
            related=[*related, *entry["source_refs"], *own],
            evidence=entry["evidence_refs"],
            progress=(1 if included and current else 0, 1 if included else 0),
        )

    def _corpus(
        self, frame: RecordState, grant: GrantScope, now: datetime
    ) -> list[tuple[str, Callable[[], dict[str, Any]]]]:
        """The frozen frame's corpus members after the frame itself, each ``(cursor key,
        builder)`` (projection module docstring)."""
        frozen = frame.frozen
        if frozen is None:
            return []

        def member(ref: Mapping[str, Any], kind: str, lifecycle: str, **kw: Any) -> dict[str, Any]:
            return projection.corpus_status(frame, kind, ref, lifecycle, grant, now, **kw)[1]

        def opportunity(entry: Mapping[str, Any]) -> dict[str, Any]:
            return self._opportunity(frame, entry, grant, now)[1]

        members: list[tuple[str, Callable[[], dict[str, Any]]]] = [
            (str(e["ref"]["id"]), partial(opportunity, e)) for e in frozen["opportunities"]
        ]
        members += [
            (
                f"omitted-{index}",
                partial(member, r, OPPORTUNITY_KIND, "omitted",
                        omissions=["opportunity_omitted"], progress=(0, None)),
            )
            for index, r in enumerate(frozen["omitted_opportunity_refs"])
        ]  # fmt: skip
        labeled = self.designs.labeled_ids(grant.realm, frame)
        for name, partition_ref in frozen["partition_refs"].items():
            included = [
                e for e in frozen["opportunities"]
                if e["disposition"] == "included" and e["partition"] == name
            ]  # fmt: skip
            done = sum(1 for e in included if e["ref"]["id"] in labeled)
            members.append(
                (
                    f"partition-{name}",
                    partial(member, partition_ref, PARTITION_KIND, name,
                            related=[frozen["split_policy_ref"]], progress=(done, len(included))),
                )
            )  # fmt: skip
        strata_ref = frame.head.body()["strata_policy_ref"]
        for cell in frozen["strata"]:
            inconclusive = cell["state"] != "sufficient"
            members.append(
                (
                    str(cell["ref"]["id"]),
                    partial(member, cell["ref"], STRATUM_KIND, str(cell["state"]),
                            omissions=[f"stratum_inconclusive:{cell['cell_id']}"] * inconclusive,
                            related=[strata_ref], progress=(cell["count"], cell["minimum_count"]),
                            basis=strata_ref),
                )
            )  # fmt: skip
        return members

    def _workload_page(
        self,
        cursor: str | None,
        limit: int,
        only: str | None,
        grant: GrantScope,
        now: datetime,
    ) -> dict[str, Any]:
        """One page of workloads: at most ``limit`` and, past the first, below ``PAGE_BYTES``;
        ``cursor`` is the last member shown (an unknown one is 410). With ``filter_ref`` naming a
        frame, the page is that frame followed by its frozen corpus, and its completeness is the
        frozen denominator's; a ``filter_ref`` naming no frame of the caller's tenant is the safe
        absent 404 (another tenant's frame and an unknown one alike)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        frames = self.designs.records(realm, FRAME_KIND, tenant_id=tenant)
        kept: list[tuple[str, Callable[[], dict[str, Any]]]] = []
        omissions: list[str] = []
        for frame in frames:
            if only is not None and frame.record_id != only:
                continue
            kept.append((frame.record_id, partial(self._workload_status, frame, grant, now)))
            if only is not None:
                kept += self._corpus(frame, grant, now)
                if frame.frozen is not None and (
                    frame.frozen["denominator"]["completeness"] != "complete_in_frame"
                ):
                    omissions.append("frame_partial")
        if only is not None and not kept:
            raise CommandRefusal("absent", 404, "frame_absent")
        start = 0
        if cursor is not None:
            found = [i for i, (key, _) in enumerate(kept) if key == cursor]
            if not found:
                raise CommandRefusal("expired", 410, "cursor_expired")
            start = found[0] + 1
        shown: list[dict[str, Any]] = []
        size = 0
        last = None
        for index in range(start, len(kept)):
            if len(shown) == limit:
                break
            status = servable(kept[index][1]())
            size += len(json.dumps(status, separators=(",", ":")).encode())
            if shown and size >= PAGE_BYTES:
                break
            shown.append(status)
            last = index
        more = kept[last][0] if last is not None and last + 1 < len(kept) else None
        return page(shown, more, omissions, grant, "EvaluationWorkloadPage")


def read_evaluation_design(
    service: CommandService,
    owner: EvaluationDesignOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one E201-EVAL design read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, EVALUATION_DESIGN_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "evaluation_design_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
