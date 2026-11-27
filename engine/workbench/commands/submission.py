"""Command submission: one shared admission path for every mutating operation (E201 §3).

``submit`` runs, in order: the body's exact parse (400), the installed owner and its trusted
phase (503 while uninstalled), the current grant scope for the guard's purpose and the exact
operation (and authoring kind) permission, the ``Idempotency-Key`` namespace (same fingerprint:
the original receipt, after every current check above; different: 409), then for a new command
the admission ``If-Match`` (428/412), the expected policy epoch and control generation (412) and
the budget root (503 until its owner exists; never a placeholder). The original identity is
recorded in the ledger *before* the owner runs; the owner's result becomes the durable receipt
(202 ``Operation``), and an owner failure leaves the outcome unknown (503 ``outcome_unknown``):
only an outcome lookup can resolve it, never a fresh key.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from engine.security import SecurityContext, new_identifier

from ..registration import Subject
from .dispatcher import CommandHandler, Invocation, OwnerResult
from .fingerprint import command_fingerprint
from .ledger import Namespace
from .service import AUTHORING_CREATE, CommandService, ask
from .status import Operation, Progress, presentation_state
from .wire import (
    CommandContext,
    CommandRefusal,
    CommandTarget,
    PathParameter,
    Ref,
    decode_envelope,
    header_text,
    read_body,
)


def _owner_result(result: object) -> OwnerResult:
    if (
        type(result) is not OwnerResult
        or presentation_state(getattr(result, "producer_state", "")) is None
        or type(result.progress) is not Progress
        or type(result.audit_ref) is not Ref
        or not all(type(ref) is Ref for ref in result.result_refs)
    ):
        raise CommandRefusal("outcome_unknown", 503, "owner_result_invalid")
    return result


def _check_guard(
    service: CommandService,
    context: SecurityContext,
    command: CommandContext,
    policy_epoch: str,
    now: datetime,
) -> None:
    guard = command.guard
    if guard.expected_policy_epoch != policy_epoch:
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    if guard.expected_control_generation != service.control_generation(context, now):
        raise CommandRefusal("stale_version", 412, "control_generation_changed")


def submit(
    service: CommandService,
    context: SecurityContext,
    operation_id: str,
    path_parameters: tuple[PathParameter, ...],
    idempotency_key: str | None,
    if_match: str | None,
    data: bytes,
) -> Operation:
    """Admit (or replay) one command and return its durable receipt."""
    key = header_text(idempotency_key)
    if key is None:
        raise CommandRefusal("invalid_request", 400, "idempotency_key_missing")
    body = read_body(data)
    command, raw_input = decode_envelope(body.plain, ())
    registry = service.registry
    registry.require_mutation(operation_id)
    now = service.clock()
    scope_ref = command.guard.scope
    kind = raw_input.get("kind") if type(raw_input) is dict else None
    if operation_id == AUTHORING_CREATE:
        if type(raw_input) is not dict or set(raw_input) != {"kind", "body"}:
            raise CommandRefusal("invalid_request", 400, "authoring_input_shape")
        handler: CommandHandler = registry.kind_owner(kind).author
        subject = Subject(kind=kind)
    else:
        handler = registry.handler(operation_id)
        subject = Subject()
    target = CommandTarget(
        operation_id, path_parameters, scope_ref.realm, scope_ref.tenant_id, scope_ref.purpose
    )
    scope = service.scope_for(context, target.purpose, operation_id, now, subject)
    if (scope_ref.tenant_id, scope_ref.realm) != (context.tenant_id, service.realm):
        raise CommandRefusal("forbidden", 403, "guard_scope_differs")
    provider = service.require_provider()
    phase = registry.phase(
        operation_id,
        lambda: ask(
            provider.stored_claim_reliance, operation_id, target.sorted_parameters(), scope
        ),
        provider.complete_readiness,
    )
    namespace = Namespace(
        context.principal_id,
        target.tenant_id,
        target.realm,
        operation_id,
        target.sorted_parameters(),
        key,
    )
    fingerprint = command_fingerprint(
        principal_id=context.principal_id,
        tenant_id=target.tenant_id,
        realm=target.realm,
        method="POST",
        operation_id=operation_id,
        path_parameters=path_parameters,
        if_match=if_match or "",
        input_body=body.exact,
    )
    ledger = service.state.ledger
    # A known key skips admission: the ledger answers it (the original, or 409 for another
    # fingerprint, or 410 after retention) before any precondition is consulted.
    existing = ledger.outcome(namespace, now)
    if existing is None:
        service.state.admissions.verify(if_match, service.binding(context, target, scope, now), now)
        _check_guard(service, context, command, scope.policy_epoch, now)
        _require_budget_root(service, scope, command.guard.budget_root_id)
    reservation = ledger.reserve(namespace, fingerprint, target.purpose, new_identifier("cmd"), now)
    entry = reservation.entry
    if not reservation.created:
        if entry.state == "settled" and entry.operation is not None:
            return entry.operation
        raise CommandRefusal("outcome_unknown", 503, "original_unsettled")
    invocation = Invocation(
        operation_id=operation_id,
        command_id=entry.command_id,
        phase=phase,
        principal_id=context.principal_id,
        tenant_id=target.tenant_id,
        realm=target.realm,
        purpose=target.purpose,
        path_parameters=target.sorted_parameters(),
        context=command,
        input=raw_input,
        scope=scope,
        now=now,
    )
    try:
        result = _owner_result(handler(invocation))
    except Exception:
        ledger.mark_unknown(namespace)
        raise CommandRefusal("outcome_unknown", 503, "owner_failed") from None
    operation = Operation(
        operation_id=new_identifier("op"),
        command_id=entry.command_id,
        target_ref=result.target_ref,
        job_id=result.job_id,
        producer_state=result.producer_state,
        progress=result.progress,
        budget_root_id=command.guard.budget_root_id,
        result_refs=result.result_refs,
        audit_ref=result.audit_ref,
    )
    ledger.settle(namespace, operation, service.clock())
    return operation


def _require_budget_root(service: CommandService, scope: Any, root_id: str) -> None:
    state = ask(service.require_provider().budget_root, scope, root_id)
    if state == "admitted":
        return
    if state == "exhausted":
        raise CommandRefusal("budget_exhausted", 429, "budget_exhausted")
    if state == "absent":
        raise CommandRefusal("invalid_semantics", 422, "budget_root_absent")
    raise CommandRefusal("dependency_unavailable", 503, "budget_root_unavailable")
