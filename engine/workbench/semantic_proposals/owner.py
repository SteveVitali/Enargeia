"""The SEM-C04 mapping, joinability and SEM-C12 ontology-extension owner on the shared protocol.

``SemanticProposalsOwner`` installs the handlers of ``sem_c04_4``-``7`` (create, revise, propose
a mapping proposal; join diagnostics), ``e201_semantic_join_proposals_post`` and
``sem_c12_4``-``6`` (create, revise, decide an extension draft) on the shared command registry
(``with_handler``), each under the ``semantic proposals`` purpose, so every one runs after the
shared protocol's admission, idempotency, scope, policy-epoch, control-generation and budget-root
checks and the browser and API clients reach the same handler. The closed authoring kind
``OntologyExtensionDraft`` is installed with ``with_kind`` for its immutable authored read only
(its author permission is the owning command's). ``read_semantic_proposals`` serves the eight
reads (``sem_c04_1``-``3``, ``e201_semantic_join_proposals_get``, ``e201_semantic_joins_get``,
``sem_c12_1``-``3``) after the same current-scope check. A mapping or joinability proposal's review
is the shared ``sem_review_decisions_create`` handler: the runtime registers
``MappingReviewTarget`` and ``JoinReviewTarget`` in the one review-decision owner; an extension's
adjudication is ``sem_c12_6`` only.

A create or revision takes the whole body at ``/input`` (the library decodes it: a closed schema
failure or a semantic refusal is 422 with its pointer). A transition takes the E201
``ControlInput`` (``target_ref`` the exact head: wrong kind 422 ``target_wrong_kind``, an older
version 409, another ref 422; ``checkpoint_ref`` null); propose takes no basis, join diagnostics
one or more admitted snapshot refs and is then refused 503 ``join_diagnostics_unavailable`` (no
diagnostic executor; no join is executed, D-SEM01C-3). ``decide`` takes the E201 ``ReviewInput``.
The library's refusals map to absent 404, conflict 409, forbidden 403, invalid meaning 422, stale
412 and unknown authority 503. ``target_head`` gives the shared admission each record's transport
ETag and head, so a stale preview is 412; a revision's or adjudication's precondition serves a
withheld head (it may repair or close it; ADR-192) while propose and join diagnostics refuse it
403. A tenantless grant would act platform-wide: 403
``platform_scope_required`` (D-OPS03-10). Nothing is connected in the shipped runtime
(``Runtime.semantic_proposals`` is ``None``): every route is a typed 503 (ADR-188).

Every read judges current use again, as SEM01B's reads do (ADR-189 §2): an item or its history
whose cited evidence view, profile or rule is no longer current (a join's source profiles and
views, a contract's proposal and own rules, an extension draft's cited evidence) is 403 with the
reason (``use_not_current``, ``profile_superseded``, ``cited_stale``, ...); a list omits such a
record and is ``partial`` with the omission ``use_not_current``; unknown control is 503.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.review_decisions import Locator, ReviewRequest
from engine.security import DigestKey, SecurityContext
from engine.semantic_proposals import (
    CONTRACT_KIND,
    DECIDE_PERMISSION,
    EXTENSION_KIND,
    JOIN_KIND,
    MAPPING_KIND,
    SCHEMA_URI,
    JoinabilityProposals,
    JoinContracts,
    MappingProposals,
    OntologyExtensions,
    ProposalRefusal,
    RecordState,
    unless_withheld,
)

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
    AuthoredReader,
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    ControlInput,
    FieldError,
    Invocation,
    KindOwner,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
    decode_control_input,
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, servable
from ..review_decisions import grant_authority
from . import projection

SEMANTIC_PROPOSALS_PURPOSE: Final = "semantic proposals"
MAPPING_READS: Final = ("sem_c04_1", "sem_c04_2", "sem_c04_3")
JOIN_READS: Final = ("e201_semantic_join_proposals_get", "e201_semantic_joins_get")
EXTENSION_READS: Final = ("sem_c12_1", "sem_c12_2", "sem_c12_3")
READS: Final = (*MAPPING_READS, *JOIN_READS, *EXTENSION_READS)
COMMANDS: Final = (
    "sem_c04_4",
    "sem_c04_5",
    "sem_c04_6",
    "sem_c04_7",
    "e201_semantic_join_proposals_post",
    "sem_c12_4",
    "sem_c12_5",
    "sem_c12_6",
)
_MAPPING_ITEMS: Final = ("sem_c04_5", "sem_c04_6", "sem_c04_7")
_EXTENSION_ITEMS: Final = ("sem_c12_5", "sem_c12_6")
# Item commands that may repair or close a withheld head (ADR-192): a revision, and the decision
# whose kind the precondition cannot see (its library act refuses an approval of a withheld head).
_REPAIR_ITEMS: Final = frozenset({"sem_c04_5", "sem_c12_5", "sem_c12_6"})
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
# Refusals that name an absent dependency rather than unknown authority.
_DEPENDENCY: Final = frozenset(
    {"join_diagnostics_unavailable", "emission_rules_unavailable", "references_unavailable"}
)
_ID_MAX: Final = 256


def _refused(refusal: ProposalRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    if refusal.code in _DEPENDENCY:
        code = "dependency_unavailable"
    errors = []
    if refusal.pointer is not None:
        pointer = refusal.pointer
        here = pointer if pointer.startswith("/input") else f"/input{pointer.rstrip('/')}"
        errors = [FieldError(here or "/input", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _invalid(guard: str, pointer: str, reason: str | None = None) -> CommandRefusal:
    return CommandRefusal("invalid_semantics", 422, guard, field_errors=[
        FieldError(pointer, reason or guard)
    ])  # fmt: skip


def _target(control: ControlInput) -> dict[str, Any]:
    """The control's exact target as a C202 ``ArtifactRef`` comparison value."""
    target = control.target_ref
    expected = (SCHEMA_URI[MAPPING_KIND], MAPPING_KIND)
    if (target.schema_uri, target.kind) != expected or target.version is None:
        raise _invalid("target_wrong_kind", "/input/target_ref")
    if control.checkpoint_ref is not None:
        raise _invalid("checkpoint_not_declared", "/input/checkpoint_ref", "not_null")
    return {
        "kind": target.kind,
        "id": target.id,
        "version": target.version,
        "digest": target.digest,
    }


def _locator(ref: Ref) -> Locator:
    return Locator(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


class SemanticProposalsOwner:
    """The owner of the SEM-C04, join and SEM-C12 handlers and reads (module docstring)."""

    def __init__(
        self,
        mappings: MappingProposals,
        joins: JoinabilityProposals,
        contracts: JoinContracts,
        extensions: OntologyExtensions,
        operations: Catalog,
        *,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.mappings = mappings
        self.joins = joins
        self.contracts = contracts
        self.extensions = extensions
        self.operations = operations
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with this owner's eight handlers under the proposals purpose and the
        extension draft kind's immutable read. A runtime with several kind owners passes the one
        ``StoredKinds`` they share (default: this owner's own lookup)."""
        handlers: dict[str, CommandHandler] = {
            "sem_c04_4": self.create_mapping,
            "sem_c04_5": self.revise_mapping,
            "sem_c04_6": self.propose_mapping,
            "sem_c04_7": self.join_diagnostics,
            "e201_semantic_join_proposals_post": self.create_join,
            "sem_c12_4": self.create_extension,
            "sem_c12_5": self.revise_extension,
            "sem_c12_6": self.decide,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=SEMANTIC_PROPOSALS_PURPOSE
            )
        owner = KindOwner(author=self._author_generic, read=self._authored_reader())
        return registry.with_kind(EXTENSION_KIND, owner, stored_kinds or self.stored_kind)

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's extension draft."""
        if self.extensions.extension(realm, artifact_id, tenant_id=tenant_id) is None:
            return None
        return EXTENSION_KIND, SEMANTIC_PROPOSALS_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The proposal's or draft's current transport head for an item command. An act that
        relies on the head (propose, join diagnostics) is 403 when the record's reads are 403
        (its use not current), as SEM01B's profile precondition is (ADR-190 §2). A revision or
        an adjudication may repair or close a withheld head, so its precondition serves the head
        and its ETag (ADR-192). Unknown control is 503 for every item command."""
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        tenant = scope.tenant_id
        if tenant is None:
            return None
        state: RecordState | None = None
        if operation_id in _MAPPING_ITEMS:
            state = self.mappings.proposal(scope.realm, identifier, tenant_id=tenant)
        elif operation_id in _EXTENSION_ITEMS:
            state = self.extensions.extension(scope.realm, identifier, tenant_id=tenant)
        if state is None:
            return None
        found, acting, now = state, tenant, self.mappings.clock()

        def judge() -> None:
            self._current_use(scope.realm, acting, found, now)

        try:
            if operation_id in _REPAIR_ITEMS:
                unless_withheld(judge)
            else:
                judge()
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return TargetHead(projection.etag(state), (projection.wire_ref(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    @staticmethod
    def _result(
        invocation: Invocation, state: RecordState, unit: str, results: Sequence[Ref] = ()
    ) -> OwnerResult:
        target = projection.wire_ref(state.head.ref)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=(target, *results),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def create_mapping(self, invocation: Invocation) -> OwnerResult:
        """``sem_c04_4``: record a new mapping proposal's first version."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.mappings.create(
                invocation.realm, invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "mapping proposal version")

    def revise_mapping(self, invocation: Invocation) -> OwnerResult:
        """``sem_c04_5``: a new immutable version of the path's mapping proposal."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.mappings.revise(
                invocation.realm, _identifier(invocation), invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "mapping proposal version")

    def propose_mapping(self, invocation: Invocation) -> OwnerResult:
        """``sem_c04_6``: the declared transition ``draft`` -> ``proposed`` of the exact head."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control)
        if control.basis_refs:
            raise _invalid("basis_not_declared", "/input/basis_refs", "max_items")
        try:
            state = self.mappings.propose(
                invocation.realm, _identifier(invocation), target, tenant_id=tenant,
                actor=invocation.principal_id, now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "mapping proposal proposed")

    def join_diagnostics(self, invocation: Invocation) -> OwnerResult:
        """``sem_c04_7``: its guards, then 503 ``join_diagnostics_unavailable`` (no executor)."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control)
        snapshots = [ref.wire() for ref in control.basis_refs]
        try:
            self.mappings.join_diagnostics(
                invocation.realm, _identifier(invocation), target, snapshots, tenant_id=tenant,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        raise CommandRefusal("dependency_unavailable", 503, "join_diagnostics_unavailable")

    def create_join(self, invocation: Invocation) -> OwnerResult:
        """``e201_semantic_join_proposals_post``: record a new joinability proposal."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.joins.create(
                invocation.realm, invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "joinability proposal")

    def create_extension(self, invocation: Invocation) -> OwnerResult:
        """``sem_c12_4``: record a new extension draft."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.extensions.create(
                invocation.realm, invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "extension draft version")

    def revise_extension(self, invocation: Invocation) -> OwnerResult:
        """``sem_c12_5``: a new version over exactly its ``expected_previous``."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.extensions.revise(
                invocation.realm, _identifier(invocation), invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, state, "extension draft version")

    def decide(self, invocation: Invocation) -> OwnerResult:
        """``sem_c12_6``: the ontology owner's adjudication of exactly the head."""
        tenant = _tenant(invocation.tenant_id)
        review = decode_review_input(invocation.input)
        request = ReviewRequest(
            _locator(review.candidate_ref),
            review.decision,
            _locator(review.rubric_ref),
            tuple(_locator(r) for r in review.readout_refs),
            _locator(review.impact_ref),
            tuple(_locator(r) for r in review.remaining_obligation_refs),
        )
        scope = invocation.scope
        try:
            state, record = self.extensions.decide(
                invocation.realm, _identifier(invocation), request, tenant_id=tenant,
                reviewer_id=invocation.principal_id, permissions=scope.permissions,
                authority=grant_authority(scope, DECIDE_PERMISSION),
                command_id=invocation.command_id, now=invocation.now,
            )  # fmt: skip
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        decided = record.locator
        decision = Ref(decided.schema_uri, decided.kind, decided.id, "1", decided.digest)
        unit = f"adjudication {state.adjudication}"
        return self._result(invocation, state, unit, (decision,))

    @staticmethod
    def _author_generic(invocation: Invocation) -> OwnerResult:
        """The generic authoring create never reaches here (its permission is the owning
        command's, which grants nothing by itself); refuse it if it ever does."""
        raise CommandRefusal("forbidden", 403, "owning_command_only")

    # --- reads ------------------------------------------------------------------------------

    def _authored_reader(self) -> AuthoredReader:
        def read(
            scope: GrantScope,
            artifact_id: str,
            version: str | None,
            now: datetime,
            invocation: ReadInvocation,
        ) -> tuple[dict[str, Any], dict[str, Any]] | None:
            """The authoring read of one extension draft version."""
            if scope.tenant_id is None:
                return None
            state = self.extensions.extension(scope.realm, artifact_id, tenant_id=scope.tenant_id)
            if state is None:
                return None
            chosen = state.head if version is None else state.version(version)
            if chosen is None:
                return None
            self._judged(scope.realm, scope.tenant_id, state, now)
            resource = projection.extension_state(state, scope, self.operations, now)
            return resource, projection.authored_document(state, chosen, scope, self.pseudonyms)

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
        cursor, limit, only = query_parameters(query)
        if operation_id in ("sem_c04_1", "sem_c12_1"):
            listed: Sequence[RecordState] = (
                self.mappings.proposals(realm, tenant_id=tenant)
                if operation_id == "sem_c04_1"
                else self.extensions.extensions(realm, tenant_id=tenant)
            )
            items = [
                (s.record_id, s.head.document())
                for s in listed
                if self._use_current(realm, tenant, s, now)
            ]
            omitted = ["use_not_current"] if len(items) < len(listed) else []
            kind = (
                "MappingProposalPage"
                if operation_id == "sem_c04_1"
                else ("OntologyExtensionDraftPage")
            )
            return _paged(items, cursor, limit, only, grant, kind, omitted)
        if operation_id not in ("sem_c04_3", "sem_c12_3") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        if operation_id in MAPPING_READS:
            state = self.mappings.proposal(realm, identifier, tenant_id=tenant)
            if state is None:
                raise CommandRefusal("absent", 404, "proposal_absent")
            self._judged(realm, tenant, state, now)
            if operation_id == "sem_c04_2":
                resource = projection.mapping_state(state, grant, self.operations, now)
                return _item(resource, state)
            entries = projection.history(state, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        if operation_id == "e201_semantic_join_proposals_get":
            state = self.joins.proposal(realm, identifier, tenant_id=tenant)
            if state is None:
                raise CommandRefusal("absent", 404, "proposal_absent")
            self._judged(realm, tenant, state, now)
            return _item(projection.join_state(state, grant, self.operations, now), state)
        if operation_id == "e201_semantic_joins_get":
            state = self.contracts.contract(realm, identifier, tenant_id=tenant)
            if state is None:
                raise CommandRefusal("absent", 404, "contract_absent")
            self._judged(realm, tenant, state, now)
            return _item(projection.contract_state(state, grant, now), state)
        state = self.extensions.extension(realm, identifier, tenant_id=tenant)
        if state is None:
            raise CommandRefusal("absent", 404, "extension_absent")
        self._judged(realm, tenant, state, now)
        if operation_id == "sem_c12_2":
            return _item(projection.extension_state(state, grant, self.operations, now), state)
        entries = projection.history(state, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "HistoryPage")

    def _judged(self, realm: str, tenant: str, state: RecordState, now: datetime) -> None:
        """Judge ``state``'s current use again now (module docstring): 403 with the reason, 503
        for unknown control."""
        try:
            self._current_use(realm, tenant, state, now)
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None

    def _current_use(self, realm: str, tenant: str, state: RecordState, now: datetime) -> None:
        """The owning library's ``current_use`` of ``state`` (its ``ProposalRefusal`` raised)."""
        if state.kind == MAPPING_KIND:
            self.mappings.current_use(realm, tenant, state, now)
        elif state.kind == JOIN_KIND:
            self.joins.current_use(realm, tenant, state.head.document(), now)
        elif state.kind == CONTRACT_KIND:
            self.contracts.current_use(realm, tenant, state, now)
        else:
            self.extensions.current_use(realm, tenant, state)

    def _use_current(self, realm: str, tenant: str, state: RecordState, now: datetime) -> bool:
        """Whether a listed record is served (an unservable one is omitted; unknown control
        refuses the whole list, 503)."""
        try:
            self._judged(realm, tenant, state, now)
        except CommandRefusal as refusal:
            if refusal.status == 403:
                return False
            raise
        return True


def _item(resource: dict[str, Any], state: RecordState) -> dict[str, Any]:
    served: dict[str, Any] = servable({"state": resource, "document": state.head.document()})
    return served


def _paged(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: Sequence[str] = (),
) -> dict[str, Any]:
    kept = [(k, d) for k, d in items if only is None or k == only]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if shown and start + limit < len(kept) else None
    served: dict[str, Any] = servable(
        page([d for _, d in shown], more, list(omissions), grant, kind)
    )
    return served


def read_semantic_proposals(
    service: CommandService,
    owner: SemanticProposalsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C04, join or SEM-C12 read for the signed-in principal under current
    authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_PROPOSALS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_proposals_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
