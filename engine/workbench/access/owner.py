"""The E201-ACCESS owner: scoped authority grants and the inherited duty register (ADR-212).

``AccessOwner`` installs the handlers of ``e201_access_4`` (issue a scoped grant) and
``e201_access_5`` (revoke one) on the shared command registry (``with_handler`` only) under the
``access administration`` purpose, so both run after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks, and the browser
and API clients reach the same handler. ``read_access`` serves ``e201_access_1`` (the tenant's
grants), ``_2`` (one grant), ``_3`` (its history) and ``_6`` (the inherited duty register) after
the same current-scope check.

Grants are the root security owner's (``engine.security.AuthorityGrants``); this owner only
resolves what the book needs from current state: the subject's current membership generation
(the identity authority), each approval reference's recorded approval and exactly what it
approves (the ``Approvals`` seam; none is connected in production, so an issue is 503
``approvals_unavailable``), the operations the issuer itself holds now under the grant's purpose
(its current scope, through the shared command service: an operation it does not hold is 403
``issuer_lacks_operation``) and the issuer's own recent step-up (its minted context, the only
handler of this owner installed with ``reads_security``: a reauthentication older than
``LIMITS.reauthentication_seconds`` is 403 ``reauthentication_required``). An identity store that
cannot answer is a typed 503 before any change, so the command key is not burned (ADR-216 §R6).
The client's
``recent_auth_proof_ref`` is never evidence: the recorded proof is the server's reference to the
issuer's own current step-up. No secret is read back and nobody is impersonated: a grant shows
its subject, scope, permissions, expiry, generations and reviews, never a credential.

The duty register lists all 28 inherited H5 duties on every read, each with its trigger, owner,
handlers and the caller's current work items exactly as the work projection shows them
(``JobsOwner.duty_work``, re-resolved at their actual owners); an empty work list never removes a
duty, and without a connected work source every duty is ``unknown`` (``work_register_unavailable``).
The later customer-service duties (M07, M13-M16, M20, M26) stay visible and ``restricted``
(``later_customer_service_gated:<id>``): their handlers are retained, their prerequisites are
missing and nothing commercial runs. Closing coordination never settles an effect: a work row's
``close_allowed`` and unresolved effects are the work projection's, from the actual owners.

A tenantless grant would act platform-wide: 403 ``platform_scope_required`` (D-OPS03-10).
Nothing is connected in the shipped runtime (``Runtime.access`` is ``None``): every route is a
typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Final, Protocol

from engine.security import (
    Approval,
    AuthorityGrants,
    DigestKey,
    GrantRefusal,
    GrantRequest,
    GrantState,
    GrantVersion,
    SafeFailure,
    SecurityContext,
    recent_reauthentication,
)

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..registration import GrantScope
from ..resources import (
    E201,
    action,
    actor_display,
    digest_of,
    history_page,
    page,
    query_parameters,
    wire_time,
)
from .duties import DUTIES, Duty

if TYPE_CHECKING:  # identity loads the Django password hasher; the owner only calls it
    from engine.security import IdentityAuthority

ACCESS_PURPOSE: Final = "access administration"
READS: Final = ("e201_access_1", "e201_access_2", "e201_access_3", "e201_access_6")
COMMANDS: Final = ("e201_access_4", "e201_access_5")
GRANT_KIND: Final = "AuthorityGrant"
PROOF_KIND: Final = "RecentAuthentication"
# The most work items one duty row shows (InheritedDutyInspection ``work_items`` maxItems).
WORK_PER_DUTY: Final = 1000
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
}
_ID_MAX: Final = 256


class Approvals(Protocol):
    """The recorded approval an approval reference names in the tenant and realm, with exactly
    what it approves (``None``: no such recorded approval). Its owner is the access-review
    workflow; none is connected yet."""

    def approval(self, realm: str, tenant_id: str, ref: Ref) -> Approval | None: ...


class DutyWork(Protocol):
    """The caller's current work inspections by manual duty (``JobsOwner.duty_work``)."""

    def duty_work(
        self, grant: GrantScope, duty_ids: Sequence[str], per_duty: int
    ) -> dict[str, tuple[list[dict[str, Any]], frozenset[str]]]: ...


def _refused(refusal: GrantRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = [] if refusal.pointer is None else [FieldError(refusal.pointer, refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _instant(value: object, pointer: str, reader: FieldReader) -> datetime | None:
    """A strict RFC 3339 UTC instant ending in ``Z``."""
    if type(value) is not str or not value.endswith("Z") or "\x00" in value:
        reader.fail(pointer, "format")
        return None
    try:
        moment = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        reader.fail(pointer, "format")
        return None
    if "T" not in value or moment.utcoffset() != timedelta(0):
        reader.fail(pointer, "format")
        return None
    return moment


def _has_nul(value: object) -> bool:
    if type(value) is str:
        return "\x00" in value
    if type(value) is dict:
        return any(_has_nul(k) or _has_nul(v) for k, v in value.items())
    if type(value) is list:
        return any(_has_nul(item) for item in value)
    return False


def decode_grant_request(plain: object, pointer: str = "/input") -> GrantRequest:
    """The closed E201 ``PolicyGrantRequest`` at ``pointer`` (400 with every field error; a NUL
    anywhere is ``nul_character``: stored text never holds one)."""
    reader = FieldReader()
    if _has_nul(plain):
        reader.fail(pointer, "nul_character")
    names = ("principal_id", "role_ids", "operation_ids", "scope", "expires_at",
             "independent_approval_refs", "recent_auth_proof_ref",
             "expected_membership_generation")  # fmt: skip
    got = reader.members(plain, pointer, names)
    principal = reader.text(got.get("principal_id"), f"{pointer}/principal_id")
    roles = [
        reader.text(item, f"{pointer}/role_ids/{i}")
        for i, item in enumerate(reader.items(got.get("role_ids", []), f"{pointer}/role_ids"))
    ]
    operations = [
        reader.text(item, f"{pointer}/operation_ids/{i}")
        for i, item in enumerate(
            reader.items(got.get("operation_ids", []), f"{pointer}/operation_ids")
        )
    ]
    scope = reader.scope(got.get("scope"), f"{pointer}/scope")
    expires = _instant(got.get("expires_at"), f"{pointer}/expires_at", reader)
    approvals = reader.refs(
        got.get("independent_approval_refs"), f"{pointer}/independent_approval_refs"
    )
    proof = reader.ref(got.get("recent_auth_proof_ref"), f"{pointer}/recent_auth_proof_ref")
    generation = got.get("expected_membership_generation")
    if type(generation) is not int or generation < 0:
        reader.fail(f"{pointer}/expected_membership_generation", "type")
    if "recent_auth_proof_ref" in got and proof.kind != PROOF_KIND:
        reader.fail(f"{pointer}/recent_auth_proof_ref/kind", "enum")
    reader.done("grant_request_shape")
    assert expires is not None and type(generation) is int
    return GrantRequest(
        principal_id=principal,
        role_ids=tuple(roles),
        operation_ids=tuple(operations),
        tenant_id=scope.tenant_id,
        realm=scope.realm,
        purpose=scope.purpose,
        scope_refs=tuple(r.wire() for r in (*scope.source_refs, *scope.module_refs)),
        expires_at=expires,
        approval_refs=tuple(r.wire() for r in approvals),
        expected_membership_generation=generation,
    )


def grant_ref(version: GrantVersion) -> Ref:
    return Ref(E201, GRANT_KIND, version.grant_id, str(version.version), version.digest)


def _wire_ref(plain: Mapping[str, str]) -> dict[str, str]:
    return dict(plain)


def etag(state: GrantState) -> str:
    return f'"{state.head.digest[:32]}-{state.head.version}"'


def proof_ref(context: SecurityContext) -> Ref:
    """The server's reference to the issuer's own current step-up (never the client's)."""
    assert context.reauthenticated_at is not None
    binding = [context.principal_id, context.credential_id, wire_time(context.reauthenticated_at)]
    digest = digest_of(binding)
    return Ref(E201, PROOF_KIND, f"reauthentication:{digest[:32]}", "1", digest)


def inspection(version: GrantVersion, in_force: bool) -> dict[str, Any]:
    """The E201 ``AuthorityGrantInspection`` of a grant version: no credential, no secret.
    ``in_force`` is the grant book's answer at the read (``AuthorityGrants.in_force``)."""
    return {
        "grant_ref": grant_ref(version).wire(),
        "principal_id": version.principal_id,
        "realm": version.realm,
        "tenant_id": version.tenant_id,
        "permissions": list(version.permissions),
        "scope_refs": [_wire_ref(r) for r in version.scope_refs],
        "purpose": version.purpose,
        "expires_at": wire_time(version.expires_at),
        "control_generation": version.control_generation,
        "active": in_force,
        "review_refs": [_wire_ref(r) for r in version.review_refs],
    }


class AccessOwner:
    """The owner of the E201-ACCESS handlers and reads (module docstring)."""

    def __init__(
        self,
        grants: AuthorityGrants,
        identity: IdentityAuthority,
        operations: Catalog,
        *,
        service: Callable[[], CommandService],
        approvals: Approvals | None = None,
        work: DutyWork | None = None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.grants = grants
        self.identity = identity
        self.operations = operations
        self.service = service
        self.approvals = approvals
        self.work = work
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with the issue and revoke handlers under the access purpose."""
        handlers: dict[str, CommandHandler] = {
            "e201_access_4": self.issue,
            "e201_access_5": self.revoke,
        }
        for operation_id, handler in handlers.items():
            registry = registry.with_handler(
                operation_id,
                handler,
                purpose=ACCESS_PURPOSE,
                reads_security=operation_id == "e201_access_4",  # the issuer's own step-up
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """A grant's current transport head for its revocation."""
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        if operation_id != "e201_access_5" or scope.tenant_id is None:
            return None
        state = self.grants.grant(scope.realm, scope.tenant_id, identifier)
        if state is None:
            return None
        return TargetHead(etag(state), (grant_ref(state.head),))

    # --- command handlers -------------------------------------------------------------------

    def issue(self, invocation: Invocation) -> OwnerResult:
        """``e201_access_4``: one independently approved, step-up-proven scoped grant."""
        tenant = _tenant(invocation.tenant_id)
        request = decode_grant_request(invocation.input)
        context = invocation.security
        now = invocation.now
        if context is None or not recent_reauthentication(context, now):
            raise CommandRefusal("forbidden", 403, "reauthentication_required")
        approvals = self.approvals
        if approvals is None:
            raise CommandRefusal("dependency_unavailable", 503, "approvals_unavailable")
        found = [
            approvals.approval(invocation.realm, tenant, Ref(**dict(ref)))
            for ref in request.approval_refs
        ]
        held = self._held(context, request, now)
        try:
            generation = self.identity.membership_generation(request.principal_id, tenant)
            state = self.grants.issue(
                request,
                tenant_id=tenant,
                realm=invocation.realm,
                issuer_id=invocation.principal_id,
                issuer_operations=held,
                approvals=found,
                membership_generation=generation,
                control_generation=invocation.context.guard.expected_control_generation,
                proof_ref=proof_ref(context).wire(),
                command_id=invocation.command_id,
                now=now,
            )
        except GrantRefusal as refusal:
            raise _refused(refusal) from None
        except SafeFailure:  # the identity store could not answer: nothing was recorded
            raise CommandRefusal(
                "current_authority_unknown", 503, "identity_store_unavailable"
            ) from None
        target = grant_ref(state.head)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "authority grant version", None),
            result_refs=(target,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _held(
        self, context: SecurityContext, request: GrantRequest, now: datetime
    ) -> frozenset[str]:
        """The requested operations the issuer holds now under the grant's purpose (its own
        current scope; a 403 means not held, any other refusal is passed on typed)."""
        service = self.service()
        held = set()
        for operation_id in dict.fromkeys(request.operation_ids):
            if operation_id not in self.operations.operation_ids:
                continue  # the grant book refuses it as unregistered
            try:
                service.scope_for(context, request.purpose, operation_id, now)
            except CommandRefusal as refusal:
                if refusal.status != 403:
                    raise
                continue
            held.add(operation_id)
        return frozenset(held)

    def revoke(self, invocation: Invocation) -> OwnerResult:
        """``e201_access_5``: the inactive version of the exact current grant head."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        identifier = next(p.value for p in invocation.path_parameters if p.name == "id")
        target = control.target_ref
        if (target.schema_uri, target.kind, target.id) != (E201, GRANT_KIND, identifier) or (
            target.version is None or target.digest is None
        ):
            raise CommandRefusal(
                "invalid_semantics", 422, "target_not_the_grant",
                field_errors=[FieldError("/input/target_ref", "target_not_the_grant")],
            )  # fmt: skip
        try:
            state = self.grants.revoke(
                invocation.realm,
                tenant,
                identifier,
                expected_version=target.version,
                expected_digest=target.digest,
                actor_id=invocation.principal_id,
                control_generation=invocation.context.guard.expected_control_generation,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except GrantRefusal as refusal:
            raise _refused(refusal) from None
        result = grant_ref(state.head)
        return OwnerResult(
            target_ref=result,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "authority grant version", None),
            result_refs=(result,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the four reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in value for value in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "text_unrepresentable")
        if operation_id == "e201_access_2" and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        cursor, limit, only = query_parameters(query)
        if operation_id == "e201_access_1":
            states = self.grants.grants(grant.realm, tenant)
            items = [
                (s.grant_id, inspection(s.head, self.grants.in_force(s.head, now))) for s in states
            ]
            return _paged(items, cursor, limit, only, grant, "AuthorityGrantPage", [])
        if operation_id == "e201_access_6":
            return self._duties(grant, cursor, limit, only)
        if not identifier or len(identifier) > _ID_MAX:
            raise CommandRefusal("invalid_request", 400, "identifier")
        state = self.grants.grant(grant.realm, tenant, identifier)
        if state is None:
            raise CommandRefusal("absent", 404, "grant_absent")
        if operation_id == "e201_access_3":
            return history_page(
                self._history(state, grant), cursor, limit, only, grant, "HistoryPage"
            )
        head = state.head
        in_force = self.grants.in_force(head, now)
        if in_force:
            lifecycle = "active"
        elif not head.active:
            lifecycle = "revoked"
        elif head.current(now):
            lifecycle = "membership_changed"  # D-ADMIN02-8: the subject's generation moved
        else:
            lifecycle = "expired"
        blocked = None if head.active else "grant_revoked"
        resource = {
            "ref": grant_ref(head).wire(),
            "etag": etag(state),
            "lifecycle": lifecycle,
            "observed_at": wire_time(now),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": [],
            "actions": [action(self.operations, grant, "e201_access_5", blocked, "access owner")],
            "links": [
                {"rel": "history", "operation_id": "e201_access_3", "resource_id": state.grant_id}
            ],
        }
        return {"state": resource, "document": inspection(head, in_force)}

    def _history(self, state: GrantState, grant: GrantScope) -> list[dict[str, Any]]:
        entries = []
        before: dict[str, str] | None = None
        for version in state.versions:
            after = grant_ref(version).wire()
            entries.append(
                {
                    "sequence": version.version,
                    "at": wire_time(version.recorded_at),
                    "actor_display": actor_display(version.actor_id, grant, self.pseudonyms),
                    "action": version.action,
                    "before_ref": before,
                    "after_ref": after,
                    "operation_id": (
                        "e201_access_4" if version.action == "issued" else "e201_access_5"
                    ),
                    "evidence_refs": [
                        *(_wire_ref(r) for r in version.review_refs),
                        _wire_ref(version.proof_ref),
                    ],
                    "outstanding_obligation_refs": [],
                }
            )
            before = after
        return entries

    def _duties(
        self, grant: GrantScope, cursor: str | None, limit: int, only: str | None
    ) -> dict[str, Any]:
        duties = [d for d in DUTIES if only is None or d.duty_id == only]
        if cursor is not None:
            ids = [d.duty_id for d in duties]
            if cursor not in ids:
                raise CommandRefusal("expired", 410, "cursor_expired")
            duties = duties[ids.index(cursor) + 1 :]
        shown = duties[:limit]
        more = shown[-1].duty_id if len(duties) > limit else None
        work = (
            None
            if self.work is None
            else self.work.duty_work(grant, [d.duty_id for d in shown], WORK_PER_DUTY)
        )
        omissions: list[str] = []
        items = []
        for duty in shown:
            rows, omitted = ([], frozenset()) if work is None else work[duty.duty_id]
            items.append(_duty_row(duty, rows, omitted, work is not None))
            omissions += [f"{code}:{duty.duty_id}" for code in sorted(omitted)]
            if duty.later_customer_service:
                omissions.append(f"later_customer_service_gated:{duty.duty_id}")
        if work is None:
            omissions.append("work_register_unavailable")
        body = page(items, more, omissions, grant, "InheritedDutyPage")
        if work is None:
            body["completeness"] = "unknown"
        return body


def _duty_row(
    duty: Duty, rows: list[dict[str, Any]], omitted: frozenset[str], connected: bool
) -> dict[str, Any]:
    """One E201 ``InheritedDutyInspection``: the duty always; its work as the projection shows."""
    handlers = sorted({row["handler_operation_id"] for row in rows})
    due = sorted(row["work"]["next_readout_at"] for row in rows if row["work"]["next_readout_at"])
    if not connected:
        availability = "unknown"
    elif duty.later_customer_service or omitted - {"work_items_truncated"}:
        availability = "restricted"
    else:
        availability = "available"
    return {
        "manual_duty_id": duty.duty_id,
        "trigger_description": duty.trigger,
        "owner_role": duty.owner_role,
        "required_handler_operation_ids": handlers,
        "work_items": rows,
        "next_readout_at": due[0] if due else None,
        "availability": availability,
    }


def _paged(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: list[str],
) -> dict[str, Any]:
    kept = [(k, d) for k, d in items if only is None or k == only]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if start + limit < len(kept) else None
    return page([d for _, d in shown], more, omissions, grant, kind)


def read_access(
    service: CommandService,
    owner: AccessOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one E201-ACCESS read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, ACCESS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "access_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
