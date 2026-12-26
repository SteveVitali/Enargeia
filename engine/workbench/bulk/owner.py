"""The E201-BULK owner: finite bulk plans, per-member rechecked dispatch and their results.

``BulkOwner`` installs the handlers of ``e201_bulk_1`` (freeze a plan) and ``e201_bulk_2``
(execute it) on the shared command registry (``with_handler`` only) under the ``operations
bulk`` purpose; ``read_bulk`` serves ``e201_bulk_3`` (the plan and its per-member results).

A plan is a frozen, finite membership (ADR-212 §3): at most 100 members, each one of the E201
``BulkPlan`` operations (pause, resume, cancel, retry and their kind; never a merge, an
activation or a grant), its exact target reference, the target's expected transport ETag and its
``ControlInput`` (whose target must be the member's); the command's original budget root; a
finite ``maximum_new_work``; the explicit selection's manifest reference and the membership
digest, which the server recomputes (``membership_digest``) and must equal. "Select all
matching" needs a server manifest: none can be resolved yet, so only an explicit selection's
manifest (``BulkSelection`` ``selection:<digest>``) is accepted (D-ADMIN02-4).

Freezing previews each member independently under the caller's current authority (the member
operation's own purpose and permission, its installed handler, its exact current head and the
original root) and records ``accepted`` or ``blocked``; nothing runs. Executing rechecks every
unresolved member again, in order, immediately before dispatching it to the member operation's
one installed handler (never a second path), under a member command identity that stays the
same on every retry (``<plan>:<index>``), so a retry of the plan runs only the members not yet
resolved and never repeats a success. Each member's outcome is its own: ``succeeded``,
``accepted`` (dispatched, the owner's effect still running), ``blocked`` (refused before any
effect), ``failed``, ``skipped`` or ``outcome_unknown`` (an answer was lost: never retried here;
the member owner reconciles it). This is not a cross-source atomic transaction: prior effects
remain when a later member fails. A lost authority stops the plan: the member that finds its
grant revoked is ``blocked`` and every later unresolved member ``skipped``. Members beyond
``maximum_new_work`` dispatches are ``skipped``. Every unresolved member's target stays in the
result's remaining obligations, so skipped or blocked work stays owed.

In process (D-ADMIN02-3); Django-free. Nothing is connected in the shipped runtime
(``Runtime.bulk`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final

from engine.security import SecurityContext, new_identifier

from ..capability_catalog import Catalog
from ..commands import (
    CommandContext,
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    ControlInput,
    FieldError,
    FieldReader,
    Guard,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    Scope,
    TargetHead,
    decode_control_input,
    presentation_state,
    require_budget_root,
    require_owner_result,
)
from ..messages import COMMAND_DETAIL
from ..registration import GrantScope
from ..resources import E201, action, digest_of, wire_time

BULK_PURPOSE: Final = "operations bulk"
READS: Final = ("e201_bulk_3",)
COMMANDS: Final = ("e201_bulk_1", "e201_bulk_2")
PLAN_KIND: Final = "BulkPlan"
SELECTION_KIND: Final = "BulkSelection"
MEMBERS_MAX: Final = 100
# The E201 ``BulkPlan`` member operations (its enum, which names ``arch_c07_8`` twice).
BULK_OPERATIONS: Final = frozenset(
    {
        "c201_ui05_7", "c201_ui05_8", "c201_ui05_9", "c201_ui08_6", "c201_ui08_7",
        "c201_ui09_8", "c201_ui09_9", "c201_ui09_10", "sem_c06_6", "sem_c13_5", "arch_c07_8",
        "arch_c11_4", "arch_c11_5", "arch_c11_6", "arch_c11_7", "res_c09_5", "res_c09_6",
        "res_c09_7",
    }
)  # fmt: skip
RESOLVED: Final = frozenset({"succeeded", "accepted", "outcome_unknown"})
_BLOCKED_STATUSES: Final = frozenset({401, 403, 404, 409, 412, 422, 428, 429})
_AUTHORITY_LOST: Final = frozenset({"unauthenticated", "forbidden"})
_ID_MAX: Final = 256


@dataclass(frozen=True, slots=True)
class Member:
    operation_id: str
    target_ref: Ref
    expected_etag: str
    input: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Outcome:
    state: str
    operation_id: str | None
    problem: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class PlanVersion:
    plan_id: str
    version: int
    tenant_id: str
    realm: str
    author_id: str
    members: tuple[Member, ...]
    budget_root_id: str
    maximum_new_work: int
    selection_manifest_ref: Ref
    membership_digest: str
    state: str
    outcomes: tuple[Outcome, ...]
    dispatched: int
    recorded_at: datetime
    command_id: str

    def result(self) -> dict[str, Any]:
        """The E201 ``BulkResult`` of this version."""
        return {
            "plan_ref": self.ref().wire(),
            "state": self.state,
            "results": [
                {
                    "target_ref": m.target_ref.wire(),
                    "state": o.state,
                    "operation_id": o.operation_id,
                    "problem": o.problem,
                }
                for m, o in zip(self.members, self.outcomes, strict=True)
            ],
            "remaining_obligation_refs": [
                m.target_ref.wire()
                for m, o in zip(self.members, self.outcomes, strict=True)
                if o.state != "succeeded"
            ],
        }

    @property
    def digest(self) -> str:
        body = {
            "result": self.result_body(),
            "members": [
                [m.operation_id, m.target_ref.wire(), m.expected_etag, dict(m.input)]
                for m in self.members
            ],
            "budget_root_id": self.budget_root_id,
            "maximum_new_work": self.maximum_new_work,
            "selection_manifest_ref": self.selection_manifest_ref.wire(),
            "membership_digest": self.membership_digest,
            "dispatched": self.dispatched,
            "recorded_at": wire_time(self.recorded_at),
            "command_id": self.command_id,
        }
        return digest_of(body)

    def result_body(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "version": self.version,
            "state": self.state,
            "outcomes": [[o.state, o.operation_id, o.problem] for o in self.outcomes],
        }

    def ref(self) -> Ref:
        return Ref(E201, PLAN_KIND, self.plan_id, str(self.version), self.digest)


def membership_digest(members: tuple[Member, ...]) -> str:
    """The SHA-256 of the canonical encoding of ``[[operation_id, target_ref, expected_etag],
    ...]`` in member order (ADR-212 §3)."""
    preimage = [[m.operation_id, m.target_ref.wire(), m.expected_etag] for m in members]
    return digest_of(preimage)


def selection_ref(digest: str) -> Ref:
    """The manifest reference of an explicit (client-frozen) selection."""
    return Ref(E201, SELECTION_KIND, f"selection:{digest}")


def _problem(refusal: CommandRefusal, operation_id: str) -> dict[str, Any]:
    """The closed E201 ``Problem`` of a member refusal (fixed safe copy only)."""
    return {
        "type": "urn:enargeia:engine:error",
        "status": refusal.status,
        "code": refusal.code,
        "detail": refusal.detail or COMMAND_DETAIL[refusal.code],
        "request_id": new_identifier("req"),
        "operation_id": operation_id,
        "retryable": refusal.status in (409, 412, 429, 503),
        "next_operation_ids": list(refusal.next_operation_ids),
        "field_errors": [{"pointer": e.pointer, "code": e.code} for e in refusal.field_errors],
    }


_Decoded = tuple[str, Ref, str, Any, ControlInput | None]


def _decode_plan(
    plain: object, pointer: str = "/input"
) -> tuple[list[_Decoded], str, int, Ref, str]:
    reader = FieldReader()
    names = ("items", "budget_root_id", "maximum_new_work", "selection_manifest_ref",
             "membership_digest")  # fmt: skip
    got = reader.members(plain, pointer, names)
    listed = reader.items(got.get("items", []), f"{pointer}/items", MEMBERS_MAX)
    if "items" in got and not listed:
        reader.fail(f"{pointer}/items", "min_items")
    members: list[_Decoded] = []
    for index, item in enumerate(listed):
        here = f"{pointer}/items/{index}"
        fields = reader.members(
            item, here, ("operation_id", "target_ref", "expected_etag", "input")
        )
        operation_id = fields.get("operation_id")
        if "operation_id" in fields and (
            type(operation_id) is not str or operation_id not in BULK_OPERATIONS
        ):
            reader.fail(f"{here}/operation_id", "enum")
        target = reader.ref(fields.get("target_ref"), f"{here}/target_ref")
        etag = reader.text(fields.get("expected_etag"), f"{here}/expected_etag")
        raw = fields.get("input")
        try:
            control: ControlInput | None = decode_control_input(raw, f"{here}/input")
        except CommandRefusal as refusal:
            for error in refusal.field_errors:
                reader.fail(error.pointer, error.code)
            control = None
        members.append((str(operation_id), target, etag, raw, control))
    root = reader.text(got.get("budget_root_id"), f"{pointer}/budget_root_id")
    work = got.get("maximum_new_work")
    if type(work) is not int or not 0 <= work <= MEMBERS_MAX:
        reader.fail(f"{pointer}/maximum_new_work", "range")
    manifest = reader.ref(got.get("selection_manifest_ref"), f"{pointer}/selection_manifest_ref")
    digest = got.get("membership_digest")
    if type(digest) is not str or len(digest) != 64 or set(digest) - set("0123456789abcdef"):
        reader.fail(f"{pointer}/membership_digest", "pattern")
    reader.done("bulk_plan_shape")
    assert type(work) is int and type(digest) is str
    return members, root, work, manifest, digest


class BulkPlans:
    """The in-process plan store: immutable versions per plan, one lock, one execution at once."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._plans: dict[tuple[str, str, str], tuple[PlanVersion, ...]] = {}
        self._running: set[tuple[str, str, str]] = set()

    def versions(self, realm: str, tenant_id: str, plan_id: str) -> tuple[PlanVersion, ...]:
        with self._lock:
            return self._plans.get((realm, tenant_id, plan_id), ())

    def head(self, realm: str, tenant_id: str, plan_id: str) -> PlanVersion | None:
        found = self.versions(realm, tenant_id, plan_id)
        return found[-1] if found else None

    def append(self, version: PlanVersion) -> None:
        key = (version.realm, version.tenant_id, version.plan_id)
        with self._lock:
            known = self._plans.get(key, ())
            if len(known) + 1 != version.version:
                raise CommandRefusal("stale_version", 412, "plan_head_changed")
            self._plans[key] = (*known, version)

    def claim(self, realm: str, tenant_id: str, plan_id: str) -> bool:
        with self._lock:
            key = (realm, tenant_id, plan_id)
            if key in self._running:
                return False
            self._running.add(key)
            return True

    def release(self, realm: str, tenant_id: str, plan_id: str) -> None:
        with self._lock:
            self._running.discard((realm, tenant_id, plan_id))


def etag(version: PlanVersion) -> str:
    return f'"{version.digest[:32]}-{version.version}"'


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


class BulkOwner:
    """The owner of the E201-BULK handlers and read (module docstring).

    ``service`` is the runtime's shared command service (its registry, provider and current
    scopes); each member runs under the purpose its own owner declared on that registry."""

    def __init__(
        self,
        operations: Catalog,
        service: Callable[[], CommandService],
        plans: BulkPlans | None = None,
    ) -> None:
        self.operations = operations
        self.service = service
        self.plans = plans or BulkPlans()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        handlers: dict[str, CommandHandler] = {
            "e201_bulk_1": self.plan,
            "e201_bulk_2": self.execute,
        }
        for operation_id, handler in handlers.items():
            registry = registry.with_handler(operation_id, handler, purpose=BULK_PURPOSE)
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        if operation_id != "e201_bulk_2" or scope.tenant_id is None:
            return None
        head = self.plans.head(scope.realm, scope.tenant_id, identifier)
        return None if head is None else TargetHead(etag(head), (head.ref(),))

    # --- member checks ----------------------------------------------------------------------

    def _check(
        self,
        service: CommandService,
        context: SecurityContext,
        member: Member,
        root: str,
        now: datetime,
    ) -> tuple[GrantScope, str, CommandHandler]:
        """Recheck one member now (its own purpose, grant, handler, head and the original root);
        a refusal says why it is not dispatched."""
        registry = service.registry
        handler = registry.handler(member.operation_id)  # 503 while its owner is uninstalled
        purpose = registry.declared_purpose(member.operation_id)
        if purpose is None:
            raise CommandRefusal("dependency_unavailable", 503, "member_purpose_undeclared")
        scope = service.scope_for(context, purpose, member.operation_id, now)
        provider = service.require_provider()
        require_budget_root(
            service, scope, root, registry.accepts_exhausted_root(member.operation_id)
        )
        # A milestone-bound member (promotion, activation, publication) is never bulk work.
        if registry.phase(member.operation_id, lambda: False, None) is not None:
            raise CommandRefusal("forbidden", 403, "member_milestone_bound")
        parameters = (PathParameter("id", member.target_ref.id),)
        try:
            head = provider.target_head(member.operation_id, parameters, scope)
        except CommandRefusal:
            raise
        except Exception:
            raise CommandRefusal("current_authority_unknown", 503, "member_target_head") from None
        if head is None:
            raise CommandRefusal("absent", 404, "member_target_absent")
        if type(head) is not TargetHead:
            raise CommandRefusal("current_authority_unknown", 503, "member_target_head")
        if head.etag != member.expected_etag:
            raise CommandRefusal("stale_version", 412, "member_etag_changed")
        return scope, purpose, handler

    # --- command handlers -------------------------------------------------------------------

    def plan(self, invocation: Invocation) -> OwnerResult:
        """``e201_bulk_1``: freeze a finite plan and preview every member (module docstring)."""
        tenant = _tenant(invocation.tenant_id)
        decoded, root, work, manifest, digest = _decode_plan(invocation.input)
        members = []
        seen: set[tuple[str, str]] = set()
        for index, (operation_id, target, etag_, raw, control) in enumerate(decoded):
            here = f"/input/items/{index}"
            if control is None or control.target_ref != target:
                raise _invalid(f"{here}/input/target_ref", "member_input_target_differs")
            if target.version is None:
                raise _invalid(f"{here}/target_ref", "member_target_unversioned")
            if (operation_id, target.id) in seen:
                raise _invalid(f"{here}/target_ref", "member_repeated")
            seen.add((operation_id, target.id))
            members.append(Member(operation_id, target, etag_, dict(raw)))
        frozen = tuple(members)
        if root != invocation.context.guard.budget_root_id:
            raise _invalid("/input/budget_root_id", "budget_root_differs")
        if digest != membership_digest(frozen):
            raise _invalid("/input/membership_digest", "membership_digest_mismatch")
        if manifest != selection_ref(digest):
            raise _invalid("/input/selection_manifest_ref", "selection_manifest_unresolvable")
        context = invocation.security
        if context is None:
            raise CommandRefusal("current_authority_unknown", 503, "member_context_unavailable")
        service = self.service()
        outcomes = []
        for member in frozen:
            try:
                self._check(service, context, member, root, invocation.now)
                outcomes.append(Outcome("accepted", None, None))
            except CommandRefusal as refusal:
                outcomes.append(Outcome("blocked", None, _problem(refusal, member.operation_id)))
        eligible = any(o.state == "accepted" for o in outcomes)
        version = PlanVersion(
            plan_id=new_identifier("bulk"),
            version=1,
            tenant_id=tenant,
            realm=invocation.realm,
            author_id=invocation.principal_id,
            members=frozen,
            budget_root_id=root,
            maximum_new_work=work,
            selection_manifest_ref=manifest,
            membership_digest=digest,
            state="ready" if eligible else "blocked",
            outcomes=tuple(outcomes),
            dispatched=0,
            recorded_at=invocation.now,
            command_id=invocation.command_id,
        )
        self.plans.append(version)
        ref = version.ref()
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(0, len(frozen), "bulk member", None),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def execute(self, invocation: Invocation) -> OwnerResult:
        """``e201_bulk_2``: recheck and dispatch every unresolved member (module docstring)."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        identifier = next(p.value for p in invocation.path_parameters if p.name == "id")
        head = self.plans.head(invocation.realm, tenant, identifier)
        if head is None:
            raise CommandRefusal("absent", 404, "plan_absent")
        target = control.target_ref
        if (target.schema_uri, target.kind, target.id) != (E201, PLAN_KIND, identifier):
            raise _invalid("/input/target_ref", "target_not_the_plan")
        if (target.version, target.digest) != (str(head.version), head.digest):
            raise CommandRefusal("stale_version", 412, "plan_head_changed")
        if invocation.context.guard.budget_root_id != head.budget_root_id:
            raise _invalid("/context/guard/budget_root_id", "budget_root_differs")
        context = invocation.security
        if context is None:
            raise CommandRefusal("current_authority_unknown", 503, "member_context_unavailable")
        if not self.plans.claim(invocation.realm, tenant, identifier):
            raise CommandRefusal("conflict", 409, "plan_executing")
        try:
            version = self._run(invocation, context, head)
            self.plans.append(version)
        finally:
            self.plans.release(invocation.realm, tenant, identifier)
        ref = version.ref()
        done = sum(o.state == "succeeded" for o in version.outcomes)
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state=_PLAN_OPERATION_STATE[version.state],
            progress=Progress(done, len(version.members), "bulk member", None),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _run(
        self, invocation: Invocation, context: SecurityContext, head: PlanVersion
    ) -> PlanVersion:
        service = self.service()
        outcomes = list(head.outcomes)
        dispatched = head.dispatched
        stopped = False
        for index, member in enumerate(head.members):
            if outcomes[index].state in RESOLVED and outcomes[index].operation_id is not None:
                continue  # resolved earlier, or an unknown outcome its owner must reconcile
            op = member.operation_id
            if stopped:
                outcomes[index] = Outcome(
                    "skipped", None, _skip(op, "stopped_after_authority_loss")
                )
                continue
            now = service.clock()
            try:
                scope, purpose, handler = self._check(
                    service, context, member, head.budget_root_id, now
                )
            except CommandRefusal as refusal:
                outcomes[index] = Outcome("blocked", None, _problem(refusal, op))
                stopped = refusal.code in _AUTHORITY_LOST
                continue
            if dispatched >= head.maximum_new_work:  # eligible, but past the plan's work bound
                outcomes[index] = Outcome("skipped", None, _skip(op, "maximum_new_work_reached"))
                continue
            identity = f"{head.plan_id}:{index}"
            member_invocation = Invocation(
                operation_id=op,
                command_id=identity,
                phase=None,
                principal_id=invocation.principal_id,
                tenant_id=invocation.tenant_id,
                realm=invocation.realm,
                purpose=purpose,
                path_parameters=(PathParameter("id", member.target_ref.id),),
                context=CommandContext(
                    invocation.context.reason,
                    Guard(
                        scope.policy_epoch,
                        service.control_generation(context, now),
                        Scope(invocation.tenant_id, invocation.realm, purpose, (), ()),
                        head.budget_root_id,
                        (),
                    ),
                    (head.ref(),),
                ),
                input=dict(member.input),
                scope=scope,
                now=now,
                security=context,
            )
            dispatched += 1
            try:
                result = require_owner_result(handler(member_invocation))
            except CommandRefusal as refusal:
                if refusal.code == "outcome_unknown" or refusal.guard == "owner_result_invalid":
                    outcomes[index] = Outcome("outcome_unknown", identity, _problem(refusal, op))
                elif refusal.status in _BLOCKED_STATUSES:
                    dispatched -= 1  # refused before any effect: no work was added
                    outcomes[index] = Outcome("blocked", None, _problem(refusal, op))
                else:
                    outcomes[index] = Outcome("failed", identity, _problem(refusal, op))
                continue
            except Exception:
                lost = CommandRefusal("outcome_unknown", 503, "member_owner_failed")
                outcomes[index] = Outcome("outcome_unknown", identity, _problem(lost, op))
                continue
            shown = presentation_state(result.producer_state)
            state = _MEMBER_STATE.get(shown or "", "accepted")
            if state == "blocked":
                outcomes[index] = Outcome("blocked", None, _reported(op, "member_reported_blocked"))
            elif state == "failed":
                outcomes[index] = Outcome(
                    "failed", identity, _reported(op, "member_reported_failed")
                )
            else:
                outcomes[index] = Outcome(state, identity, None)
        states = {o.state for o in outcomes}
        if states == {"succeeded"}:
            plan_state = "complete"
        elif states & {"succeeded", "accepted", "outcome_unknown"}:
            plan_state = "partial"
        else:
            plan_state = "blocked"
        return replace(
            head,
            version=head.version + 1,
            state=plan_state,
            outcomes=tuple(outcomes),
            dispatched=dispatched,
            recorded_at=invocation.now,
            command_id=invocation.command_id,
        )

    # --- read -------------------------------------------------------------------------------

    def read(
        self, grant: GrantScope, identifier: str, query: Mapping[str, str], now: datetime
    ) -> dict[str, Any]:
        tenant = _tenant(grant.tenant_id)
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        head = self.plans.head(grant.realm, tenant, identifier)
        if head is None:
            raise CommandRefusal("absent", 404, "plan_absent")
        unresolved = [
            o for o in head.outcomes if not (o.state in RESOLVED and o.operation_id is not None)
        ]
        blocked = None if unresolved else "plan_resolved"
        resource = {
            "ref": head.ref().wire(),
            "etag": etag(head),
            "lifecycle": head.state,
            "observed_at": wire_time(now),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": [],
            "actions": [action(self.operations, grant, "e201_bulk_2", blocked, "operations owner")],
            "links": [],
        }
        return {"state": resource, "document": head.result()}


def _invalid(pointer: str, code: str) -> CommandRefusal:
    return CommandRefusal("invalid_semantics", 422, code, field_errors=[FieldError(pointer, code)])


# A member owner's reported Operation state -> the member's BulkResult state (anything still in
# progress, paused or requested is ``accepted``: dispatched, its effect the owner's to finish).
_MEMBER_STATE: Final = {
    "succeeded": "succeeded",
    "failed": "failed",
    "blocked": "blocked",
    "outcome_unknown": "outcome_unknown",
}
# A plan state -> the e201_bulk_2 receipt's producer state (a closed Operation state).
_PLAN_OPERATION_STATE: Final = {"complete": "succeeded", "partial": "partial", "blocked": "blocked"}


def _reported(operation_id: str, guard: str) -> dict[str, Any]:
    detail = "The member's owner reported this outcome."
    code = "invalid_semantics" if guard == "member_reported_blocked" else "conflict"
    return _problem(CommandRefusal(code, 409, guard, detail=detail), operation_id)


_SKIPPED: Final = {
    "stopped_after_authority_loss": (
        "forbidden",
        403,
        "Not run: an earlier member found the plan's authority withdrawn.",
    ),
    "maximum_new_work_reached": (
        "budget_exhausted",
        429,
        "Not run: the plan's maximum new work is reached.",
    ),
}


def _skip(operation_id: str, guard: str) -> dict[str, Any]:
    code, status, detail = _SKIPPED[guard]
    return _problem(CommandRefusal(code, status, guard, detail=detail), operation_id)


def read_bulk(
    service: CommandService,
    owner: BulkOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve ``e201_bulk_3`` for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, BULK_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "bulk_unavailable")
    return owner.read(grant, identifier, query, now)
