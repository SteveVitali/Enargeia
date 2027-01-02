"""The SEM-C05 compiled-program owner on the shared protocol.

``SemanticProgramsOwner`` installs the handler of ``sem_c05_6`` (compile a mapping proposal) on
the shared command registry (``with_handler``: a catalog mutation with the
``resource_and_admission`` precondition on the proposal, ``If-Match`` required), under the
``semantic programs`` purpose, so it runs after the shared protocol's admission, idempotency,
scope, policy-epoch, control-generation and budget-root checks and the browser and API clients
reach the same handler. ``read_semantic_programs`` serves the list (``sem_c05_1``), the item
(``sem_c05_2``) and the immutable history (``sem_c05_3``) after the same current-scope check.

The compile input is the E201 ``CompileRequest`` at ``/input``; its ``proposal_ref`` must name the
path's proposal. The compiler's refusals map to absent 404, conflict 409, forbidden 403, invalid
meaning 422, stale 412 and unknown authority 503, each with its code at the request member whose
closure holds the problem (``/input/proposal_ref`` for a dependency the proposal reaches, and so
on; a manifest-wide problem names ``/input/dependency_manifest_ref``; a malformed request is 422
``compile_request_shape`` at its own location, ``/input`` for the whole request). A compile
records an immutable program and its compile record, never an activation. Every read judges the
compile again now: a stale program is ``partial`` with ``stale:<code>`` (the item) or omitted
with ``program_not_current`` (the list); a program resting on a use its owner now withholds is
403 with the reason (the item and its history: the program's document holds the proposal's
content) or omitted with ``use_not_current`` (the list); unknown authority is 503 (the item and
its history) or omitted with ``current_authority_unknown`` (the list), never ``available``
(ADR-204 §1); a server-side misconfiguration (``misconfigured``) is answered as the compile
answers it, 503 ``dependency_unavailable`` with its code (the item and its history), or omitted
with ``dependency_unavailable`` (the list; ADR-207 §3). The list pages first and judges only
the page it serves (ADR-204 §5). The compile target's precondition serves the proposal head only
while its use is current (403 otherwise).
A tenantless grant would act platform-wide: 403 ``platform_scope_required`` (D-OPS03-10).
Nothing is connected in the shipped runtime (``Runtime.semantic_programs`` is ``None``): every
route is a typed 503 (ADR-203).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey, SecurityContext
from engine.semantic_programs import (
    Compiled,
    ProgramRefusal,
    ProgramState,
    SemanticPrograms,
)
from engine.semantic_proposals import ProposalRefusal

from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, servable
from . import projection

SEMANTIC_PROGRAMS_PURPOSE: Final = "semantic programs"
READS: Final = ("sem_c05_1", "sem_c05_2", "sem_c05_3")
COMMANDS: Final = ("sem_c05_6",)
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "misconfigured": ("dependency_unavailable", 503),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_REQUEST_MEMBERS: Final = frozenset(
    {"proposal_ref", "compiler_ref", "operator_registry_ref", "dependency_manifest_ref"}
)
_ID_MAX: Final = 256


def _refused(refusal: ProgramRefusal | ProposalRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = []
    if refusal.code == "compile_request_shape" and refusal.pointer is not None:
        at = "" if refusal.pointer == "/" else refusal.pointer
        errors = [FieldError(f"/input{at}", refusal.code)]
    elif refusal.pointer is not None:
        member = refusal.pointer.split("/")[1] if refusal.pointer.startswith("/") else ""
        member = member if member in _REQUEST_MEMBERS else "dependency_manifest_ref"
        errors = [FieldError(f"/input/{member}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(identifier: str) -> str:
    if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
        raise CommandRefusal("invalid_request", 400, "identifier")
    return identifier


class SemanticProgramsOwner:
    """The owner of the SEM-C05 compile handler and program reads (module docstring)."""

    def __init__(self, programs: SemanticPrograms, *, pseudonyms: DigestKey | None = None) -> None:
        self.programs = programs
        self.mappings = programs.compiler.mappings
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with the compile handler under the semantic programs purpose."""
        handler: CommandHandler = self.compile
        return registry.with_handler("sem_c05_6", handler, purpose=SEMANTIC_PROGRAMS_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The path proposal's current head for the compile precondition, while its use is
        current (403 otherwise; unknown control 503)."""
        if operation_id not in COMMANDS or scope.tenant_id is None:
            return None
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        state = self.mappings.proposal(scope.realm, identifier, tenant_id=scope.tenant_id)
        if state is None:
            return None
        try:
            self.mappings.current_use(scope.realm, scope.tenant_id, state, self.mappings.clock())
        except ProposalRefusal as refusal:
            raise _refused(refusal) from None
        return TargetHead(projection.proposal_etag(state), (projection.wire_ref(state.head.ref),))

    def compile(self, invocation: Invocation) -> OwnerResult:
        tenant = _tenant(invocation.tenant_id)
        identifier = {p.name: p.value for p in invocation.path_parameters}.get("id", "")
        body = invocation.input
        named = body.get("proposal_ref") if isinstance(body, Mapping) else None
        if isinstance(named, Mapping) and named.get("id") != identifier:
            raise CommandRefusal(
                "invalid_semantics", 422, "proposal_path_mismatch",
                field_errors=[FieldError("/input/proposal_ref/id", "proposal_path_mismatch")],
            )  # fmt: skip
        try:
            compiled = self.programs.compile(
                invocation.realm,
                body,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except ProgramRefusal as refusal:
            raise _refused(refusal) from None
        target = projection.wire_ref(compiled.program.ref)
        record = projection.wire_ref(compiled.compile_record.ref)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "semantic program", None),
            result_refs=(target, record),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _state(self, grant: GrantScope, compiled: Compiled, now: datetime) -> ProgramState:
        return self.programs.state(grant.realm, compiled, now)

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        if operation_id == "sem_c05_1":
            cursor, limit, only = query_parameters(query)
            listed = [
                (c.program.record_id, c) for c in self.programs.programs(realm, tenant_id=tenant)
            ]
            shown, more = _page_of(listed, cursor, limit, only)
            judged = [self._state(grant, c, now) for c in shown]
            items = [s.compiled.program.document() for s in judged
                     if s.stale is None and not s.unknown]  # fmt: skip
            omitted: list[str] = []
            if any(s.stale is not None and s.withheld is None for s in judged):
                omitted.append("program_not_current")
            if any(s.withheld is not None for s in judged):
                omitted.append("use_not_current")
            if any(s.misconfigured is not None for s in judged):
                omitted.append("dependency_unavailable")
            if any(s.unknown and s.misconfigured is None for s in judged):
                omitted.append("current_authority_unknown")
            served: dict[str, Any] = servable(
                page(items, more, omitted, grant, "SemanticProgramPage")
            )
            return served
        if operation_id == "sem_c05_2" and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        compiled = self.programs.compiled(realm, _identifier(identifier), tenant_id=tenant)
        if compiled is None:
            raise CommandRefusal("absent", 404, "program_absent")
        state = self._state(grant, compiled, now)
        if state.withheld is not None:
            raise CommandRefusal("forbidden", 403, state.withheld)
        if state.misconfigured is not None:  # the compile's own answer (ADR-207 §3)
            raise CommandRefusal("dependency_unavailable", 503, state.misconfigured)
        if state.unknown:
            raise CommandRefusal("current_authority_unknown", 503, "current_authority_unknown")
        if operation_id == "sem_c05_2":
            resource = projection.resource_state(state, grant, now)
            item: dict[str, Any] = servable(
                {"state": resource, "document": compiled.program.document()}
            )
            return item
        cursor, limit, only = query_parameters(query)
        entries = projection.history(state, grant, self.pseudonyms)
        omissions = [] if state.stale is None else ["program_not_current"]
        history: dict[str, Any] = history_page(
            entries, cursor, limit, only, grant, "HistoryPage", omissions
        )
        return history


def _page_of(
    items: Sequence[tuple[str, Compiled]], cursor: str | None, limit: int, only: str | None
) -> tuple[list[Compiled], str | None]:
    """The programs one page serves, before any is judged, and the next cursor."""
    kept = [(k, c) for k, c in items if only is None or k == only]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if shown and start + limit < len(kept) else None
    return [c for _, c in shown], more


def read_semantic_programs(
    service: CommandService,
    owner: SemanticProgramsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C05 program read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_PROGRAMS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_programs_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
