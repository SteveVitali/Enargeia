"""The SEM-C06 task policy, model program, prompt and model owner on the shared protocol.

``TaskConfigurationOwner`` installs the handlers of ``sem_c06_10``/``11`` (create, revise a task
policy), ``sem_c06_15``/``16`` (a model program) and ``sem_c06_20``/``21`` (a prompt) on the
shared command registry (``with_handler`` only), each under the ``task configuration`` purpose,
so every one runs after the shared protocol's admission, idempotency, scope, policy-epoch,
control-generation and budget-root checks and the browser and API clients reach the same
handler. ``read_task_configuration`` serves the twelve reads (``sem_c06_7``-``9``, ``12``-``14``,
``17``-``19``, ``22``-``24``) after the same current-scope check. Task execution
(``sem_c06_1``-``6``) is SEM03B's.

A create or revision takes the whole C202 or E201 body at ``/input`` (the library decodes it: a
closed schema failure is 422 with its pointer; a client's ``artifact`` is replaced by the
server's identity). The library's refusals map to absent 404, conflict 409, forbidden 403,
invalid meaning 422, stale 412 and unknown authority 503. ``target_head`` gives the shared
admission each record's transport ETag and head reference, so a stale preview is 412. A read of
a task policy judges its expiry, budget and model programs again now; a model read judges its
processor permission again now (unknown control: ``unknown`` availability, never ``available``).
A tenantless grant would act platform-wide: 403 ``platform_scope_required`` (D-OPS03-10).
Nothing is connected in the shipped runtime (``Runtime.task_configuration`` is ``None``): every
route is a typed 503 (ADR-182).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey, SecurityContext
from engine.task_configuration import (
    POLICY_KIND,
    PROGRAM_KIND,
    PROMPT_KIND,
    ConfigurationRefusal,
    RecordState,
    TaskConfigurations,
)

from ..capability_catalog import Catalog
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
from ..resources import E201, history_page, page, query_parameters
from . import projection

TASK_CONFIGURATION_PURPOSE: Final = "task configuration"
# Each read: (record kind, list | item | history | model | model history).
_READS: Final = {
    "sem_c06_7": (POLICY_KIND, "list"),
    "sem_c06_8": (POLICY_KIND, "item"),
    "sem_c06_9": (POLICY_KIND, "history"),
    "sem_c06_12": (PROGRAM_KIND, "list"),
    "sem_c06_13": (PROGRAM_KIND, "item"),
    "sem_c06_14": (PROGRAM_KIND, "history"),
    "sem_c06_17": (PROMPT_KIND, "list"),
    "sem_c06_18": (PROMPT_KIND, "item"),
    "sem_c06_19": (PROMPT_KIND, "history"),
    "sem_c06_22": (PROGRAM_KIND, "models"),
    "sem_c06_23": (PROGRAM_KIND, "model"),
    "sem_c06_24": (PROGRAM_KIND, "model_history"),
}
# Each command: (record kind, create | revise).
_COMMANDS: Final = {
    "sem_c06_10": (POLICY_KIND, "create"),
    "sem_c06_11": (POLICY_KIND, "revise"),
    "sem_c06_15": (PROGRAM_KIND, "create"),
    "sem_c06_16": (PROGRAM_KIND, "revise"),
    "sem_c06_20": (PROMPT_KIND, "create"),
    "sem_c06_21": (PROMPT_KIND, "revise"),
}
READS: Final = tuple(_READS)
COMMANDS: Final = tuple(_COMMANDS)
_PAGE_KIND: Final = {
    POLICY_KIND: "TaskPolicyPage",
    PROGRAM_KIND: "ModelProgramPage",
    PROMPT_KIND: "PromptPage",
}
_UNIT: Final = {POLICY_KIND: "task policy", PROGRAM_KIND: "model program", PROMPT_KIND: "prompt"}
_ABSENT: Final = {POLICY_KIND: "policy", PROGRAM_KIND: "program", PROMPT_KIND: "prompt"}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256


def _refused(refusal: ConfigurationRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    pointer = refusal.pointer
    errors = []
    if pointer is not None:
        here = pointer if pointer.startswith("/input") else f"/input{pointer.rstrip('/')}"
        errors = [FieldError(here or "/input", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


class TaskConfigurationOwner:
    """The owner of the SEM-C06 configuration handlers and reads (module docstring)."""

    def __init__(
        self,
        configurations: TaskConfigurations,
        operations: Catalog,
        *,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.configurations = configurations
        self.operations = operations
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's six handlers under the task configuration purpose."""
        for operation_id in COMMANDS:
            handler: CommandHandler = self._handler(operation_id)
            registry = registry.with_handler(
                operation_id, handler, purpose=TASK_CONFIGURATION_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The record's current transport head for a revision."""
        kind, act = _COMMANDS.get(operation_id, ("", ""))
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        if act != "revise" or scope.tenant_id is None:
            return None
        state = self.configurations.record(scope.realm, kind, identifier, tenant_id=scope.tenant_id)
        if state is None:
            return None
        return TargetHead(projection.etag(state), (projection.wire_ref(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def _handler(self, operation_id: str) -> CommandHandler:
        kind, act = _COMMANDS[operation_id]

        def handle(invocation: Invocation) -> OwnerResult:
            tenant = _tenant(invocation.tenant_id)
            common: dict[str, Any] = {
                "tenant_id": tenant,
                "actor": invocation.principal_id,
                "command_id": invocation.command_id,
                "operation_id": operation_id,
                "now": invocation.now,
            }
            try:
                if act == "create":
                    state = self.configurations.create(
                        invocation.realm, kind, invocation.input, **common
                    )
                else:
                    identifier = next(p.value for p in invocation.path_parameters if p.name == "id")
                    state = self.configurations.revise(
                        invocation.realm, kind, identifier, invocation.input, **common
                    )
            except ConfigurationRefusal as refusal:
                raise _refused(refusal) from None
            target = projection.wire_ref(state.head.ref)
            return OwnerResult(
                target_ref=target,
                job_id=None,
                producer_state="succeeded",
                progress=Progress(1, 1, f"{_UNIT[kind]} version", None),
                result_refs=(target,),
                audit_ref=_audit(invocation),
            )

        return handle

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the twelve reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        kind, shape = _READS[operation_id]
        try:
            return self._read(realm, tenant, kind, shape, grant, identifier, query, now)
        except ConfigurationRefusal as refusal:
            raise _refused(refusal) from None

    def _read(
        self,
        realm: str,
        tenant: str,
        kind: str,
        shape: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        if shape in ("item", "model") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        cursor, limit, only = query_parameters(query)
        if shape in ("list", "models"):
            listed = self.configurations.records(realm, kind, tenant_id=tenant)
            if shape == "models":
                found = [(s.record_id, self._inspection(realm, s, now)[0]) for s in listed]
                return _paged(found, cursor, limit, only, grant, "ModelInspectionPage")
            items = [(s.record_id, s.head.document()) for s in listed]
            return _paged(items, cursor, limit, only, grant, _PAGE_KIND[kind])
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        state = self.configurations.record(realm, kind, identifier, tenant_id=tenant)
        if state is None:
            raise CommandRefusal("absent", 404, f"{_ABSENT[kind]}_absent")
        if shape in ("history", "model_history"):
            events = state.events
            if shape == "history":
                events = tuple(e for e in events if not e.action.startswith("observed:"))
            entries = projection.history(events, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        if shape == "model":
            document, omitted = self._inspection(realm, state, now)
            _, reasons = self.configurations.availability(realm, state, now)
            omissions = [*projection.program_omissions(state, reasons), *omitted]
            links = [_link_program(state)]
            resource = projection.resource_state(
                state,
                grant,
                self.operations,
                now,
                lifecycle=document["availability"],
                omissions=omissions,
                links=links,
            )
            return {"state": resource, "document": document}
        return {"state": self._state(realm, state, grant, now), "document": state.head.document()}

    def _inspection(
        self, realm: str, state: RecordState, now: datetime
    ) -> tuple[dict[str, Any], list[str]]:
        availability, _ = self.configurations.availability(realm, state, now)
        return projection.inspection(state, availability)

    def _state(
        self, realm: str, state: RecordState, grant: GrantScope, now: datetime
    ) -> dict[str, Any]:
        if state.kind == POLICY_KIND:
            omissions = [
                *self.configurations.policy_omissions(realm, state, now),
                *projection.challenger(state),
            ]
            lifecycle = "candidate"
            links: list[dict[str, str]] = []
        elif state.kind == PROGRAM_KIND:
            _, reasons = self.configurations.availability(realm, state, now)
            omissions = projection.program_omissions(state, reasons)
            lifecycle = (
                "revalidation_required" if state.head.version in state.revalidation else "candidate"
            )
            links = [{"rel": "model", "operation_id": "sem_c06_23", "resource_id": state.record_id}]
        else:
            omissions, lifecycle, links = [], "recorded", []
        return projection.resource_state(
            state,
            grant,
            self.operations,
            now,
            lifecycle=lifecycle,
            omissions=omissions,
            links=links,
        )


def _link_program(state: RecordState) -> dict[str, str]:
    return {"rel": "program", "operation_id": "sem_c06_13", "resource_id": state.record_id}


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
    return page([d for _, d in shown], more, list(omissions), grant, kind)


def read_task_configuration(
    service: CommandService,
    owner: TaskConfigurationOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C06 configuration read for the signed-in principal under current
    authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, TASK_CONFIGURATION_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "task_configuration_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
