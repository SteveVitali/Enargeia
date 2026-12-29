"""The SEM-C06/SEM-C13 task execution owner on the shared protocol.

``SemanticTasksOwner`` installs the handlers of ``sem_c06_4`` (invoke a task), ``sem_c06_6``
(cancel it) and ``sem_c13_5`` (retry its operation) on the shared command registry
(``with_handler`` only) under the ``semantic tasks`` purpose, so every one runs after the shared
protocol's admission, idempotency, scope, policy-epoch, control-generation and budget-root checks
and the browser and API clients reach the same handler. ``read_semantic_tasks`` serves the eight
reads after the same current-scope check (MP-READ: current permission on every read, page and
history).

``sem_c06_4`` takes the whole C202 ``TaskInvocation`` at ``/input``; the library decodes it (a
closed schema failure is 422 with its pointer; the client's ``task_id``, generation and effect
fingerprint are replaced by the server's) and admits the first attempt as a kernel child job of
``budget_root_id``. Before that, BR-PROOF: ``MilestonePhases.admit`` judges the trusted ``run``
phase with each stored task kind of the exact policy the input names: its own ``task_kind`` and
its scope's (ADR-243 §6). A C202 task policy stores no
milestone protocol association and a task invocation no role (ADR-242 §7, D-SEM03B-3), so the
association passed is ``None``: a milestone role task kind is refused 409
``milestone_protocol_required``, never run as ordinary. ``sem_c06_2`` runs the same guard in the
``read`` phase and names what it reports as omissions (never a pass). A cancel or retry takes an
E201 ``ControlInput`` whose ``target_ref`` must be the task's current head (else 412) and whose
``checkpoint_ref`` is null (a task attempt has no checkpoint). Cancel accepts the task's own
exhausted root (a stop is never refused for spent budget; ADR-128 §1, ADR-242 §8).

The library's refusals map to absent 404, conflict 409, forbidden 403, invalid meaning 422, stale
412, exhausted 429 and unknown authority 503. ``sem_c06_2`` serves the task, its result status and
the trusted O207 ``DraftProductionV1`` once the worker recorded one; ``sem_c13_2``/``sem_c13_7``
serve the ``TaskResult`` (404 ``result_absent`` before one exists); ``sem_c13_6`` serves the
latest server-judged ``ModelCallReceipt`` of the operation (``filter_ref``: an exact receipt ID)
and names the earlier ones. Nothing here writes a production record: there is no route for a
client-authored draft. A tenantless grant would act platform-wide: 403
``platform_scope_required`` (D-OPS03-10). Nothing is connected in the shipped runtime
(``Runtime.semantic_tasks`` is ``None``): every route is a typed 503 (ADR-242).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey, SecurityContext
from engine.semantic_tasks import SemanticTasks, TaskRefusal, TaskState
from engine.task_configuration import POLICY_KIND, PROGRAM_KIND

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
    ReadInvocation,
    Ref,
    TargetHead,
)
from ..evaluation_design import MilestonePhases
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, servable
from . import projection

SEMANTIC_TASKS_PURPOSE: Final = "semantic tasks"
INVOKE, CANCEL, RETRY = "sem_c06_4", "sem_c06_6", "sem_c13_5"
COMMANDS: Final = (INVOKE, CANCEL, RETRY)
# Each read: list | item | history | result | attempts | trace.
_READS: Final = {
    "sem_c06_1": "list",
    "sem_c06_2": "item",
    "sem_c06_3": "history",
    "sem_c13_1": "results",
    "sem_c13_2": "result",
    "sem_c13_3": "history",
    "sem_c13_6": "attempts",
    "sem_c13_7": "trace",
}
READS: Final = tuple(_READS)
EXHAUSTED_ROOT_COMMANDS: Final = (CANCEL,)
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "exhausted": ("budget_exhausted", 429),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256
_CONTROL_MEMBERS: Final = frozenset({"target_ref", "checkpoint_ref", "basis_refs"})
_REF_MEMBERS: Final = frozenset({"schema_uri", "kind", "id", "version", "digest"})
BASIS_MAX: Final = 100


def _refused(refusal: TaskRefusal) -> CommandRefusal:
    """The typed Problem of a library refusal; its exact code is a field error at its pointer
    (``/input`` when it names none), so a client sees why without a second read."""
    code, status = _STATUS[refusal.kind]
    pointer = (refusal.pointer or "").rstrip("/")
    here = pointer if pointer.startswith("/input") else f"/input{pointer}"
    return CommandRefusal(code, status, refusal.code, field_errors=[FieldError(here, refusal.code)])


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _invalid(code: str, pointer: str) -> CommandRefusal:
    return CommandRefusal("invalid_request", 400, code, field_errors=[FieldError(pointer, code)])


def _control(raw: Any) -> dict[str, Any]:
    """The closed E201 ``ControlInput`` (``checkpoint_ref`` null; at most ``BASIS_MAX`` basis
    refs, each a closed E201 ``Ref``)."""
    if type(raw) is not dict or set(raw) != _CONTROL_MEMBERS:
        raise _invalid("control_input_invalid", "/input")
    target = raw["target_ref"]
    if (
        type(target) is not dict
        or set(target) != _REF_MEMBERS
        or any(
            type(v) is not str or not v or len(v) > _ID_MAX or "\x00" in v for v in target.values()
        )
    ):
        raise _invalid("target_ref_invalid", "/input/target_ref")
    if raw["checkpoint_ref"] is not None:
        raise CommandRefusal("invalid_semantics", 422, "checkpoint_not_applicable",
                             field_errors=[FieldError("/input/checkpoint_ref",
                                                      "checkpoint_not_applicable")])  # fmt: skip
    basis = raw["basis_refs"]
    if (
        type(basis) is not list
        or len(basis) > BASIS_MAX
        or any(type(b) is not dict or not (set(b) <= _REF_MEMBERS) for b in basis)
    ):
        raise _invalid("basis_refs_invalid", "/input/basis_refs")
    return raw


class SemanticTasksOwner:
    """The owner of the SEM-C06/SEM-C13 execution handlers and reads (module docstring)."""

    def __init__(
        self,
        tasks: SemanticTasks,
        operations: Catalog,
        milestones: MilestonePhases,
        *,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.tasks = tasks
        self.operations = operations
        self.milestones = milestones
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's three handlers under the semantic tasks purpose."""
        for operation_id in COMMANDS:
            handler: CommandHandler = self._handler(operation_id)
            registry = registry.with_handler(
                operation_id,
                handler,
                purpose=SEMANTIC_TASKS_PURPOSE,
                accepts_exhausted_root=operation_id in EXHAUSTED_ROOT_COMMANDS,
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The task's current transport head for a cancel or retry."""
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        if operation_id not in (CANCEL, RETRY) or scope.tenant_id is None:
            return None
        task = self.tasks.task(scope.realm, identifier, tenant_id=scope.tenant_id)
        if task is None:
            return None
        return TargetHead(projection.etag(task), (projection.wire_ref(task.ref),))

    # --- the guard ------------------------------------------------------------------------------

    def _task_kinds(self, realm: str, tenant: str, raw: Any) -> tuple[object, ...]:
        """The stored task kinds of the exact policy ``raw`` names: its own ``task_kind`` and
        its scope's (the invocation's scope must equal it), each judged by the guard, so a
        milestone kind in either is refused (``(None,)``: none resolves; the library then
        refuses the invocation itself)."""
        ref = raw.get("task_policy_ref") if type(raw) is dict else None
        if type(ref) is not dict:
            return (None,)
        found = self.tasks.configurations.resolve(realm, POLICY_KIND, ref, tenant_id=tenant)
        if found is None:
            return (None,)
        policy = found[1].document()
        kinds = [policy["task_kind"], policy["scope"]["task_kind"]]
        scope = raw.get("scope")
        if type(scope) is dict and "task_kind" in scope:
            kinds.append(scope["task_kind"])
        return tuple(dict.fromkeys(k if type(k) is str else repr(k) for k in kinds))

    def _admit(
        self, invocation: Invocation | ReadInvocation, task_kinds: tuple[object, ...]
    ) -> tuple[str, ...]:
        pending: list[str] = []
        for task_kind in task_kinds:
            admission = self.milestones.admit(
                invocation,
                stored_protocol_ref=None,
                stored_task_kind=task_kind,
                submitted_role=None,
            )
            pending += [p for p in admission.pending if p not in pending]
        return tuple(pending)

    # --- command handlers -----------------------------------------------------------------------

    def _handler(self, operation_id: str) -> CommandHandler:
        def handle(invocation: Invocation) -> OwnerResult:
            tenant = _tenant(invocation.tenant_id)
            realm = invocation.realm
            try:
                root = invocation.context.guard.budget_root_id
                if operation_id == INVOKE:
                    raw = invocation.input
                    if type(raw) is dict and raw.get("budget_root_id") != root:
                        # One root: the task's root is the one the shared protocol admitted.
                        raise TaskRefusal("invalid", "budget_root_not_admitted", "/budget_root_id")
                    self._admit(invocation, self._task_kinds(realm, tenant, raw))
                    task = self.tasks.invoke(
                        realm,
                        invocation.input,
                        tenant_id=tenant,
                        actor=invocation.principal_id,
                        command_id=invocation.command_id,
                        operation_id=operation_id,
                        now=invocation.now,
                    )
                else:
                    task = self._control_act(invocation, operation_id, tenant, root)
            except TaskRefusal as refusal:
                raise _refused(refusal) from None
            target = projection.wire_ref(task.ref)
            attempt = task.attempts[-1] if task.attempts else None
            done = 1 if task.state in projection.TERMINAL else 0
            return OwnerResult(
                target_ref=target,
                job_id=None if attempt is None else attempt.job_id,
                producer_state=task.state,
                progress=Progress(done, 1, "task attempt", None),
                result_refs=(target,),
                audit_ref=_audit(invocation),
            )

        return handle

    def _control_act(
        self, invocation: Invocation, operation_id: str, tenant: str, root: str
    ) -> TaskState:
        control = _control(invocation.input)
        identifier = next(p.value for p in invocation.path_parameters if p.name == "id")
        found = self.tasks.task(invocation.realm, identifier, tenant_id=tenant)
        if found is not None and found.document()["budget_root_id"] != root:
            # A retry or cancel acts under the task's original root only.
            raise CommandRefusal("invalid_semantics", 422, "budget_root_not_task")
        target = control["target_ref"]
        if target["id"] != identifier or target["kind"] != "TaskInvocation":
            raise CommandRefusal("invalid_semantics", 422, "target_not_this_task",
                                 field_errors=[FieldError("/input/target_ref",
                                                          "target_not_this_task")])  # fmt: skip
        act = self.tasks.cancel if operation_id == CANCEL else self.tasks.retry
        return act(
            invocation.realm,
            identifier,
            tenant_id=tenant,
            actor=invocation.principal_id,
            expected=target,
            operation_id=operation_id,
            now=invocation.now,
        )

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
        invocation: ReadInvocation | None,
    ) -> dict[str, Any]:
        """One of the eight reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        shape = _READS[operation_id]
        try:
            body = self._read(realm, tenant, shape, grant, identifier, query, now, invocation)
        except TaskRefusal as refusal:
            raise _refused(refusal) from None
        served: dict[str, Any] = servable(body)
        return served

    def _read(
        self,
        realm: str,
        tenant: str,
        shape: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
        invocation: ReadInvocation | None,
    ) -> dict[str, Any]:
        if shape in ("item", "result", "trace") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        cursor, limit, only = query_parameters(query)
        if shape in ("list", "results"):
            listed = self.tasks.tasks(realm, tenant_id=tenant)
            if shape == "results":
                items = [(t.task_id, t.result()) for t in listed]
                kept = [(k, d) for k, d in items if d is not None]
                return _paged(kept, cursor, limit, only, grant, "TaskResultPage")
            return _paged([(t.task_id, t.document()) for t in listed], cursor, limit, only, grant,
                          "TaskInvocationPage")  # fmt: skip
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        task = self.tasks.task(realm, identifier, tenant_id=tenant)
        if task is None:
            raise CommandRefusal("absent", 404, "task_absent")
        if shape == "history":
            entries = projection.history(task.events, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        if shape == "item":
            assert invocation is not None
            document = task.document()
            cited = {"task_policy_ref": document["task_policy_ref"], "scope": document["scope"]}
            kinds = self._task_kinds(realm, tenant, cited)
            pending = self._admit(invocation, kinds)
            state = projection.resource_state(task, grant, self.operations, now, pending=pending)
            body: dict[str, Any] = {"state": state, "document": task.document()}
            draft = task.draft()
            if draft is not None:
                body["draft_production"] = draft
            return body
        state = projection.resource_state(task, grant, self.operations, now, operation=True)
        if shape == "attempts":
            return self._attempt(realm, tenant, task, state, only)
        result = task.result()
        if result is None:
            raise CommandRefusal("absent", 404, "result_absent")
        return {"state": state, "document": result}

    def _attempt(self, realm: str, tenant: str, task: TaskState, state: dict[str, Any],
                 only: str | None) -> dict[str, Any]:  # fmt: skip
        """The operation's latest (or the named) server-judged ``ModelCallReceipt``."""
        refs = [dict(r) for r in task.receipts]
        chosen = refs if only is None else [r for r in refs if r["id"] == only]
        if not chosen:
            raise CommandRefusal("absent", 404, "model_call_absent")
        ref = chosen[-1]
        program = task.document()["model_program_ref"]
        found = None if program is None else self.tasks.configurations.resolve(
            realm, PROGRAM_KIND, program, tenant_id=tenant
        )  # fmt: skip
        receipt = None if found is None else next(
            (r for r in found[0].receipts if r.ref["id"] == ref["id"]), None
        )  # fmt: skip
        if receipt is None:
            raise CommandRefusal("current_authority_unknown", 503, "receipt_unavailable")
        earlier = len(refs) - 1 - refs.index(ref)
        if refs.index(ref) > 0:
            state["omissions"] = [*state["omissions"], f"earlier_model_calls:{refs.index(ref)}"]
        if earlier:
            state["omissions"] = [*state["omissions"], f"later_model_calls:{earlier}"]
        return {"state": state, "document": receipt.document()}


def _paged(
    items: list[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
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
    return page([d for _, d in shown], more, [], grant, kind)


def read_semantic_tasks(
    service: CommandService,
    owner: SemanticTasksOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C06/SEM-C13 task read for the signed-in principal under current
    authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_TASKS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_tasks_unavailable")
    invocation = None
    if _READS[operation_id] == "item":
        invocation = service.registry.read_invocation(
            operation_id,
            principal_id=context.principal_id,
            tenant_id=grant.tenant_id,
            realm=grant.realm,
            purpose=SEMANTIC_TASKS_PURPOSE,
            scope=grant,
            now=now,
        )
    return owner.read(operation_id, grant, identifier, query, now, invocation)
