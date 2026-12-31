"""The shared command handlers every client uses: precondition, outcome lookup, status and the
authored-artifact read (E201 ``e201_precondition_read``, ``e201_ops_2``, ``e201_ops_1``,
``e201_authoring_read``). Command submission is ``submission``.

The browser workbench and every engineering API client enter these same functions with the
minted ``SecurityContext``; actor, principal and tenant come only from it, never from a request
field. Each call rechecks current authority in order (the identity's current state, the
current-control witness, a connected provider, the grant scope for the request's purpose and the
exact operation permission) and refuses with a ``CommandRefusal`` (the view's closed Problem).
The two read-only POSTs create no operation, job, budget root, ledger entry or effect.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Any, Final

from engine.security import SecurityContext

from ..registration import GrantScope, ReadFailure, Subject, current_scope, require_operation
from .admission import AdmissionBinding
from .dispatcher import CommandRegistry
from .fingerprint import schema_digest
from .ledger import Entry, Namespace, Tombstone
from .provider import Absence, CommandProvider, CommandState, TargetHead
from .wire import CommandRefusal, CommandTarget, decode_lookup, decode_target, read_body

if TYPE_CHECKING:  # the identity names resolve lazily at run time (engine.security)
    from engine.security import IdentityAuthority

_DEPENDENCY_ERRORS: Final = (TimeoutError, ConnectionError)
AUTHORING_CREATE: Final = "e201_authoring_create"
# A scope lookup that answers nothing: ``require_control`` runs the identity and control checks
# of ``current_scope`` and stops at its scope check (guard ``scope``).
_NO_SCOPE: Final = lambda: None  # noqa: E731
NEXT_ACTIONS: Final = (
    "wait_and_repeat_lookup",
    "owner_reconciliation_required",
    "obtain_current_authority",
    "resolve_key_conflict",
)


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def ask[T](lookup: Callable[..., T], *args: object) -> T:
    """Call an owner provider; a timeout or lost connection is unknown current state (503)."""
    try:
        return lookup(*args)
    except _DEPENDENCY_ERRORS:
        raise CommandRefusal("current_authority_unknown", 503, "provider_dependency") from None


@dataclass(frozen=True, slots=True)
class LookupOutcome:
    status: int
    body: dict[str, Any]


@dataclass(frozen=True, slots=True)
class CommandService:
    """The shared command handlers over one runtime's authorities, providers and state."""

    identity: IdentityAuthority
    provider: CommandProvider | None
    registry: CommandRegistry
    state: CommandState
    clock: Callable[[], datetime]

    @property
    def realm(self) -> str:
        return self.provider.realm if self.provider is not None else ""

    def scope_for(
        self,
        context: SecurityContext,
        purpose: str,
        operation_id: str,
        now: datetime,
        subject: Subject | Callable[[], Subject] | None = None,
    ) -> GrantScope:
        """The current checked grant scope for ``purpose`` with ``operation_id``'s permission."""
        provider = self.provider
        lookup = (
            None
            if provider is None
            else partial(provider.current, context, provider.realm, purpose, now)
        )
        try:
            return current_scope(
                self.identity, context, self.realm, now, lookup, purpose, operation_id, subject
            )
        except ReadFailure as failure:
            raise CommandRefusal(failure.code, failure.status, failure.guard) from None

    def require_control(self, context: SecurityContext, now: datetime) -> None:
        """The identity's current authority, the current-control witness and a connected
        provider, before any storage is consulted (401/503)."""
        try:
            current_scope(self.identity, context, self.realm, now, _NO_SCOPE)
        except ReadFailure as failure:
            if failure.guard != "scope":
                raise CommandRefusal(failure.code, failure.status, failure.guard) from None
        if self.provider is None:
            raise CommandRefusal("current_authority_unknown", 503, "provider_missing")

    def require_provider(self) -> CommandProvider:
        if self.provider is None:
            raise CommandRefusal("current_authority_unknown", 503, "provider_missing")
        return self.provider

    def control_generation(self, context: SecurityContext, now: datetime) -> int:
        generation = ask(self.require_provider().control_generation, context.tenant_id, now)
        if type(generation) is not int or generation < 0:
            raise CommandRefusal("current_authority_unknown", 503, "control_generation")
        return generation

    def binding(
        self,
        context: SecurityContext,
        target: CommandTarget,
        scope: GrantScope,
        now: datetime,
    ) -> AdmissionBinding:
        """The admission binding of ``target`` recomputed from current state."""
        operation = self.registry.catalog.operation(target.operation_id)
        rule = operation.http()["operation"]["x-precondition"]
        names = rule["path_parameter_names"]
        given = [p.name for p in target.path_parameters]
        if sorted(given) != sorted(names) or len(set(given)) != len(given):
            raise CommandRefusal("invalid_request", 400, "path_parameters_differ")
        head: TargetHead | None = None
        if rule["rule"] == "resource_and_admission":
            head = ask(
                self.require_provider().target_head,
                target.operation_id,
                target.sorted_parameters(),
                scope,
            )
            if head is None:
                raise CommandRefusal("absent", 404, "target_absent")
            if type(head) is not TargetHead:
                raise CommandRefusal("current_authority_unknown", 503, "target_head")
        return AdmissionBinding(
            principal_id=context.principal_id,
            tenant_id=target.tenant_id,
            realm=target.realm,
            purpose=target.purpose,
            operation_id=target.operation_id,
            path_parameters=target.sorted_parameters(),
            schema_digest=schema_digest(operation.http()),
            policy_epoch=scope.policy_epoch,
            control_generation=self.control_generation(context, now),
            target_etag=None if head is None else head.etag,
            owner_head_refs=() if head is None else head.owner_head_refs,
        )

    def _target_subject(self, context: SecurityContext, target: CommandTarget) -> Subject:
        selected = (context.principal_id, target.tenant_id, target.realm, target.purpose)
        return Subject(selected_operation=target.operation_id, selected_scope=selected)  # type: ignore[arg-type]

    def precondition(self, context: SecurityContext, data: bytes) -> dict[str, Any]:
        """``POST /v1/engine/command-preconditions``: the current admission of one command."""
        target = decode_target(read_body(data).plain)
        self.registry.require_mutation(target.operation_id)
        self.registry.require_purpose(target.operation_id, target.purpose)
        now = self.clock()
        scope = self.scope_for(
            context,
            target.purpose,
            "e201_precondition_read",
            now,
            self._target_subject(context, target),
        )
        if target.operation_id != AUTHORING_CREATE:
            self.registry.handler(target.operation_id)
        binding = self.binding(context, target, scope, now)
        admission = self.state.admissions.issue(binding, now)
        operation = self.registry.catalog.operation(target.operation_id)
        return {
            "target": target.wire(),
            "principal_id": context.principal_id,
            "admission_etag": admission.etag,
            "target_etag": binding.target_etag,
            "target_exists": binding.target_etag is not None,
            "policy_epoch": binding.policy_epoch,
            "control_generation": binding.control_generation,
            "capability_schema_digest": binding.schema_digest,
            "issued_at": wire_time(admission.issued_at),
            "expires_at": wire_time(admission.expires_at),
            "required_permission": operation.permission,
            "owner_head_refs": [ref.wire() for ref in binding.owner_head_refs],
            "rule": operation.http()["operation"]["x-precondition"]["rule"],
            "current_checks_still_required": True,
        }

    def lookup(self, context: SecurityContext, data: bytes) -> LookupOutcome:
        """``POST /v1/engine/operations/lookup``: the closed original-command outcome."""
        query = decode_lookup(read_body(data).plain)
        target = query.target
        self.registry.require_mutation(target.operation_id)
        identity = {
            "principal_id": context.principal_id,
            "target": target.wire(),
            "idempotency_key": query.idempotency_key,
            "request_fingerprint": query.request_fingerprint,
        }
        now = self.clock()

        def result(status: int, state: str, reason: str, **rest: Any) -> LookupOutcome:
            body = {
                "state": state,
                "identity": identity,
                "checked_at": wire_time(now),
                "safe_to_retry_same_key": state == "authoritative_absent",
                "reason_code": reason,
                **rest,
            }
            return LookupOutcome(status, body)

        try:
            self.registry.require_purpose(target.operation_id, target.purpose)
            scope = self.scope_for(
                context, target.purpose, "e201_ops_2", now, self._target_subject(context, target)
            )
        except CommandRefusal as refusal:
            if refusal.status != 403:
                raise
            return result(403, "denied", "DENIED", next_action="obtain_current_authority")
        namespace = Namespace(
            context.principal_id,
            target.tenant_id,
            target.realm,
            target.operation_id,
            target.sorted_parameters(),
            query.idempotency_key,
        )
        ledger = self.state.ledger
        found = ledger.outcome(namespace, now)
        if found is not None and found.fingerprint != query.request_fingerprint:
            return result(409, "conflict", "CONFLICT", next_action="resolve_key_conflict")
        if type(found) is Tombstone:
            return result(410, "expired", "EXPIRED", next_action="owner_reconciliation_required")
        if type(found) is Entry:
            return self._entry_outcome(found, scope, result)
        provider = self.require_provider()
        absence = ask(provider.reconcile_absence, namespace, query.request_fingerprint, now)
        if type(absence) is not Absence or absence.valid_until <= now:
            return result(200, "unknown", "UNKNOWN", next_action="wait_and_repeat_lookup")
        return result(
            200,
            "authoritative_absent",
            "COMPLETE_RETAINED_NAMESPACE_ABSENT",
            absence={
                "ledger_scope_id": f"{target.tenant_id}:{target.realm}",
                "linearizable_read_revision": ledger.revision,
                "retention_covers_since": wire_time(ledger.retained_since),
                "owner_effect_reconciliation": "no_admitted_command_or_unsettled_effect",
                "valid_until": wire_time(absence.valid_until),
            },
        )

    def _entry_outcome(
        self,
        entry: Entry,
        scope: GrantScope,
        result: Callable[..., LookupOutcome],
    ) -> LookupOutcome:
        if entry.kind is not None:
            # An authoring command's outcome also needs that kind's current author permission.
            try:
                require_operation(
                    scope,
                    self.registry.catalog.operation(AUTHORING_CREATE),
                    Subject(kind=entry.kind),
                )
            except ReadFailure:
                return result(403, "denied", "DENIED", next_action="obtain_current_authority")
        if entry.state == "reserved":
            return result(200, "unknown", "UNSETTLED", next_action="wait_and_repeat_lookup")
        if entry.state == "unknown" or entry.operation is None:
            return result(
                200, "unknown", "OWNER_OUTCOME_UNKNOWN", next_action="owner_reconciliation_required"
            )
        about, named = entry.operation.target_ref, entry.operation.result_refs
        visibility = ask(
            self.require_provider().result_visibility,
            scope,
            entry.namespace.operation_id,
            named if about is None else (about, *named),
        )
        if visibility not in ("available", "restricted", "unavailable"):
            visibility = "unavailable"
        return result(
            200,
            "found",
            "ORIGINAL_COMMAND_FOUND",
            operation=entry.operation.wire(),
            result_visibility=visibility,
        )

    def operation(self, context: SecurityContext, operation_id: str) -> dict[str, Any]:
        """``GET /v1/engine/operations/{id}``: the caller's own receipt under current authority;
        another principal's or tenant's receipt is the same 404 as an absent one.

        Current authority (identity, control witness, provider) is checked before the ledger is
        read, so absent and present receipts answer alike while it is not current; the receipt
        then needs the status permission for its purpose and, for an authoring command, its
        kind's current author permission, exactly as the outcome lookup does (ADR-105 §3)."""
        now = self.clock()
        self.require_control(context, now)
        entry = self.state.ledger.by_operation(operation_id, now)
        if (
            entry is None
            or entry.operation is None
            or entry.namespace.principal_id != context.principal_id
            or entry.namespace.tenant_id != context.tenant_id
        ):
            raise CommandRefusal("absent", 404, "operation_absent")
        scope = self.scope_for(context, entry.purpose, "e201_ops_1", now)
        if entry.kind is not None:
            try:
                require_operation(
                    scope,
                    self.registry.catalog.operation(AUTHORING_CREATE),
                    Subject(kind=entry.kind),
                )
            except ReadFailure as failure:
                raise CommandRefusal(failure.code, failure.status, failure.guard) from None
        return entry.operation.wire()

    def authored(
        self, context: SecurityContext, artifact_id: str, version: str | None
    ) -> dict[str, Any]:
        """``GET /v1/engine/authoring-artifacts/{id}``: the stored kind's owner read, with the
        artifact-read and the stored kind's read permission (503 until a kind owner exists)."""
        now = self.clock()
        # Current authority before storage: an unavailable control is 503 for every artifact.
        self.require_control(context, now)
        stored = self.registry.stored_kind(context.tenant_id, self.realm, artifact_id)
        if stored is None:
            raise CommandRefusal("absent", 404, "artifact_absent")
        kind, purpose = stored
        try:
            scope = self.scope_for(context, purpose, "e201_authoring_read", now, Subject(kind=kind))
        except CommandRefusal as refusal:
            # Denied and absent are the same safe 404: existence is never disclosed.
            if refusal.status in (403, 404):
                raise CommandRefusal("absent", 404, "artifact_absent") from None
            raise
        # The read's trusted BR-PROOF phase is the shared protocol's, never the owner's (ADR-239).
        invocation = self.registry.read_invocation(
            "e201_authoring_read", principal_id=context.principal_id, tenant_id=scope.tenant_id,
            realm=self.realm, purpose=purpose, scope=scope, now=now,
        )  # fmt: skip
        read = self.registry.kind_owner(kind).read(scope, artifact_id, version, now, invocation)
        if read is None:
            raise CommandRefusal("absent", 404, "artifact_absent")
        state, document = read
        return {"state": state, "document": document}
