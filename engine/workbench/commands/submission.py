"""Command submission: one shared admission path for every mutating operation (E201 §3).

``submit`` runs, in order: the body's exact parse (400), the installed owner and its trusted
phase (503 while uninstalled), the owner's declared purpose (403 for another), the current grant
scope for the guard's purpose and the exact
operation (and authoring kind) permission, the ``Idempotency-Key`` namespace (same fingerprint:
the original receipt, after every current check above; different: 409), then for a new command
the admission ``If-Match`` (428/412), the expected policy epoch and control generation (412) and
the budget root (503 until its owner exists; never a placeholder; an exhausted root is 429 unless
the operation's owner declared it accepts one, ADR-128 §1). The original identity is
recorded in the ledger *before* the owner runs; the owner's result becomes the durable receipt
(202 ``Operation``); an owner's typed refusal is made before any effect and releases the
reservation; any other owner failure or an invalid owner result leaves the outcome unknown
(503 ``outcome_unknown``): only an outcome lookup can resolve it, never a fresh key. An
admission admits one key; a replay still needs its concrete ``If-Match``. Whether the key is
known and its creation are decided by the ledger (``reserve(create=False)``, then
``reserve(create=True)`` only after the new-key checks), so no key is ever created unchecked.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from functools import partial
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


def _text(value: object) -> bool:
    return type(value) is str and 1 <= len(value) <= 256


def _ref(value: object) -> bool:
    if type(value) is not Ref:
        return False
    names = (value.schema_uri, value.kind, value.id)
    if not all(_text(n) for n in names):
        return False
    if value.version is None and value.digest is None:
        return True
    digest = value.digest
    return (
        _text(value.version)
        and type(digest) is str
        and len(digest) == 64
        and not (digest.strip("0123456789abcdef"))
    )


def _progress(value: object) -> bool:
    if type(value) is not Progress:
        return False
    return (
        type(value.completed) is int
        and value.completed >= 0
        and (value.total is None or (type(value.total) is int and value.total >= 0))
        and _text(value.unit)
        and (value.basis_ref is None or _ref(value.basis_ref))
    )


def require_owner_result(result: object) -> OwnerResult:
    """The owner's receipt fields, every one checked before anything is settled. An owner whose
    effect is one transaction may run it there too, before it commits."""
    if (
        type(result) is not OwnerResult
        or type(result.producer_state) is not str
        or presentation_state(result.producer_state) is None
        or not _progress(result.progress)
        or not _ref(result.audit_ref)
        or not (result.target_ref is None or _ref(result.target_ref))
        or not (result.job_id is None or _text(result.job_id))
        or type(result.result_refs) is not tuple
        or not all(_ref(ref) for ref in result.result_refs)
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
    # Every command, a replay included, carries one concrete If-Match (428 otherwise).
    precondition = header_text(if_match)
    if precondition is None or precondition.strip() == "*":
        raise CommandRefusal("precondition_required", 428, "admission_missing")
    body = read_body(data)
    command, raw_input = decode_envelope(body.plain, ())
    registry = service.registry
    registry.require_mutation(operation_id)
    declared = registry.catalog.operation(operation_id).http()["operation"]["x-precondition"]
    given = sorted(p.name for p in path_parameters)
    if given != sorted(declared["path_parameter_names"]) or len(set(given)) != len(given):
        raise CommandRefusal("invalid_request", 400, "path_parameters_differ")
    now = service.clock()
    scope_ref = command.guard.scope
    kind = raw_input.get("kind") if type(raw_input) is dict else None
    if operation_id == AUTHORING_CREATE:
        if type(raw_input) is not dict or set(raw_input) != {"kind", "body"}:
            raise CommandRefusal("invalid_request", 400, "authoring_input_shape")
        handler: CommandHandler = registry.kind_owner(kind).author
        subject: Subject | Callable[[], Subject] = Subject(kind=kind)
    else:
        handler = registry.handler(operation_id)

        def subject() -> Subject:
            """The stored subject, read only once the caller's exact permission has passed. An
            owner that raises has not said who made it: unknown authority (ADR-256 §5)."""
            try:
                actor = registry.stored_actor(
                    operation_id, service.realm, context.tenant_id, path_parameters
                )
            except CommandRefusal:
                raise
            except Exception:
                unknown = "stored_subject_unknown"
                raise CommandRefusal("current_authority_unknown", 503, unknown) from None
            return Subject(actor=actor)

    target = CommandTarget(
        operation_id, path_parameters, scope_ref.realm, scope_ref.tenant_id, scope_ref.purpose
    )
    registry.require_purpose(operation_id, target.purpose)
    scope = service.scope_for(context, target.purpose, operation_id, now, subject)
    if (scope_ref.tenant_id, scope_ref.realm) != (context.tenant_id, service.realm):
        raise CommandRefusal("forbidden", 403, "guard_scope_differs")
    provider = service.require_provider()
    # Read once: phase selection checks this object and the handler receives the same one.
    readiness = provider.complete_readiness
    phase = registry.phase(
        operation_id,
        lambda: ask(
            provider.stored_claim_reliance, operation_id, target.sorted_parameters(), scope
        ),
        readiness,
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
        if_match=precondition,
        input_body=body.exact,
    )
    ledger = service.state.ledger
    reserve = partial(
        ledger.reserve,
        namespace,
        fingerprint,
        target.purpose,
        new_identifier("cmd"),
        now,
        kind if operation_id == AUTHORING_CREATE else None,
    )
    # A known key skips admission: the ledger answers it (the original, or 409 for another
    # fingerprint, or 410 after retention) before any precondition is consulted. Known and
    # created are decided by the ledger's one critical section: an unknown key is created only
    # by the second ``reserve``, after every new-key check, so a key whose original was released
    # between the two (its owner refused) is checked like any new key (ADR-105 §1).
    reservation = reserve(create=False)
    if reservation is None:
        binding = service.binding(context, target, scope, now)
        service.state.admissions.verify(precondition, binding, now, key)
        _check_guard(service, context, command, scope.policy_epoch, now)
        require_budget_root(
            service,
            scope,
            command.guard.budget_root_id,
            operation_id != AUTHORING_CREATE and registry.accepts_exhausted_root(operation_id),
        )
        reservation = reserve(create=True)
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
        security=context if registry.reads_security(operation_id) else None,
        # The one readiness owner: the very object phase selection checked (ADR-239, ADR-240).
        complete_readiness=readiness if phase == "complete_claim" else None,
    )
    try:
        result = require_owner_result(handler(invocation))
    except CommandRefusal as refusal:
        if refusal.guard == "owner_result_invalid":
            ledger.mark_unknown(namespace)
            raise
        # The owner's typed refusal (e.g. its own head conflict or semantic rejection) is made
        # before any effect: the reservation is released and the owner's status passes through.
        ledger.release(namespace)
        raise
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


def require_budget_root(
    service: CommandService, scope: Any, root_id: str, accepts_exhausted: bool
) -> None:
    """The command's original root (each bulk member's too, rechecked by the bulk owner):
    ``admitted`` passes; ``exhausted`` is 429 unless the operation's owner declared it accepts a
    recorded but exhausted root (then the owner decides); ``absent`` is 422; anything else
    (current control unknown) is 503 for every operation."""
    state = ask(service.require_provider().budget_root, scope, root_id)
    if state == "admitted":
        return
    if state == "exhausted":
        if accepts_exhausted:
            return
        raise CommandRefusal("budget_exhausted", 429, "budget_exhausted")
    if state == "absent":
        raise CommandRefusal("invalid_semantics", 422, "budget_root_absent")
    raise CommandRefusal("dependency_unavailable", 503, "budget_root_unavailable")
