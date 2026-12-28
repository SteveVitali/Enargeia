"""The E201-EVAL frame, label, metric-policy, split-policy and rubric owner on the shared protocol.

``EvaluationDesignOwner`` installs the handlers of ``e201_evaluation_frames_create``/``_decide``
(a frame draft; its freeze), ``e201_evaluation_labels_create``/``_decide`` (a label; its
adjudication), ``e201_evaluation_metric_policies_post``, ``e201_evaluation_split_policies_post``
and ``e201_evaluationrubric_propose`` on the shared command registry (``with_handler`` only), each
under the ``evaluation design`` purpose, so every one runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. It installs the six closed authored kinds
(``EvaluationOpportunityManifest``, ``StrataPolicy``, ``EvaluationRuleSet``,
``MinimumSamplePolicy``, ``ConfidenceMethod``, ``PromotionPredicate``) with ``with_kind``: the
generic authoring create reaches this owner's author under the kind's own permission, and only
under the evaluation design purpose. ``read_evaluation_design`` serves the eight reads
(``e201_eval_1``-``3``, the frame, label, metric-policy, split-policy and rubric reads) after the
same current-scope check.

A body is decoded by ``engine.evaluation_design`` (a closed schema failure is 422 with its
pointer); the registry's refusals map to absent 404, conflict 409, forbidden 403, invalid meaning
422, stale 412 and unknown authority 503 (an unanswered appointment or evidence owner). A freeze or
adjudication takes the E201 ``ReviewInput`` (its ``candidate_ref`` is the typed expected head; the
admission token never substitutes). The actor is the minted ``SecurityContext``'s principal, so an
independent freezer, labeler or adjudicator is an actual distinct principal; whether that principal
holds a current appointment is the ``ReviewerAuthorities`` seam's answer, never a role label.
``target_head`` gives the shared admission a frame's or label's transport ETag and head, so a
stale preview is 412. A tenantless grant would act platform-wide: 403 ``platform_scope_required``
(D-OPS03-10). An exact decimal is served as the JSON float equal to it, or refused 503
``exact_number_unservable`` (ADR-183 §9). Nothing is connected in the shipped runtime
(``Runtime.evaluation_design`` is ``None``): every route is a typed 503 (ADR-225).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    AUTHORED_KINDS,
    FRAME_KIND,
    LABEL_KIND,
    METRIC_KIND,
    RUBRIC_KIND,
    SPLIT_KIND,
    DesignRefusal,
    EvaluationDesigns,
    RecordState,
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
    Ref,
    TargetHead,
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, servable
from . import projection

EVALUATION_DESIGN_PURPOSE: Final = "evaluation design"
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


def _refused(refusal: DesignRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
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
    ) -> None:
        self.designs = designs
        self.operations = operations
        self.pseudonyms = pseudonyms or DigestKey.generate()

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
        for kind in AUTHORED_KINDS:
            owner = KindOwner(author=self._author(kind), read=self._authored_reader(kind))
            registry = registry.with_kind(kind, owner, lookup)
        return registry

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's authored artifact."""
        record = self.designs.record(realm, artifact_id, tenant_id=tenant_id)
        if record is None or record.kind not in AUTHORED_KINDS:
            return None
        return record.kind, EVALUATION_DESIGN_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """A frame's or label's current transport head for its freeze or adjudication."""
        kind, act = _COMMANDS.get(operation_id, ("", ""))
        if act not in ("freeze", "adjudicate") or scope.tenant_id is None:
            return None
        state = self.designs.record(
            scope.realm, _identifier(path_parameters), tenant_id=scope.tenant_id
        )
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
            scope: GrantScope, artifact_id: str, version: str | None, now: datetime
        ) -> tuple[dict[str, Any], dict[str, Any]] | None:
            """The authoring read of one authored-kind version."""
            if scope.tenant_id is None:
                return None
            record = self.designs.record(scope.realm, artifact_id, tenant_id=scope.tenant_id)
            if record is None or record.kind != kind:
                return None
            chosen = record.head if version is None else record.version(version)
            if chosen is None:
                return None
            state = projection.resource_state(
                record, scope, self.operations, now, omissions=[], actions=[], links=[]
            )
            document = projection.authored_document(chosen, scope, self.pseudonyms)
            return servable(state), servable(document)

        return read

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
            frames = self.designs.records(realm, FRAME_KIND, tenant_id=tenant)
            return self._workload_page(frames, cursor, limit, only, grant, now)
        if shape != "history" and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        state = self.designs.record(realm, identifier, tenant_id=tenant)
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
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        blockers = self.designs.freeze_blockers(realm, state)
        omissions = projection.frame_omissions(state, blockers)
        if state.frozen is not None:
            for label in self.designs.records(realm, LABEL_KIND, tenant_id=tenant):
                found = self.designs.opportunity(
                    realm, tenant, label.head.body()["opportunity_ref"]
                )
                if found is None or found[0].record_id != state.record_id:
                    continue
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

    def _workload_page(
        self,
        frames: Sequence[RecordState],
        cursor: str | None,
        limit: int,
        only: str | None,
        grant: GrantScope,
        now: datetime,
    ) -> dict[str, Any]:
        """One page of workloads: at most ``limit`` and, past the first, below ``PAGE_BYTES``;
        ``cursor`` is the last frame shown (an unknown one is 410)."""
        kept = [f for f in frames if only is None or f.record_id == only]
        start = 0
        if cursor is not None:
            found = [i for i, f in enumerate(kept) if f.record_id == cursor]
            if not found:
                raise CommandRefusal("expired", 410, "cursor_expired")
            start = found[0] + 1
        shown: list[dict[str, Any]] = []
        size = 0
        last = None
        for index in range(start, len(kept)):
            if len(shown) == limit:
                break
            _, status = self._workload(kept[index], grant, now)
            size += len(json.dumps(status, separators=(",", ":")).encode())
            if shown and size >= PAGE_BYTES:
                break
            shown.append(status)
            last = index
        more = kept[last].record_id if last is not None and last + 1 < len(kept) else None
        return page(shown, more, [], grant, "EvaluationWorkloadPage")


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
