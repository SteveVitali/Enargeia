"""The ARCH-C15 recovery and ARCH-C16 barrier owner: its command handlers and its reads.

``OperationsOwner`` installs the handlers of ``arch_c15_4`` (validate), ``arch_c15_5`` (cutover),
``arch_c15_6`` (plan) and ``arch_c16_5`` (control) on the shared command registry
(``install``: ``CommandRegistry.with_handler`` only), so each runs after the shared protocol's
admission, idempotency, scope, policy-epoch, control-generation and budget-root checks, and the
browser and API clients reach the same handler. ``read_operations`` serves the six reads
(``arch_c15_1`` to ``3``, ``arch_c16_1`` to ``3``) after the same current-scope check (identity,
current-control witness, provider, grant scope and the exact operation permission).

* ``arch_c16_5`` drives one control mutation through the whole G5 protocol on the scope's own
  session (``ControlState.control``). A refusal before the durable denial is a typed Problem; once
  the scope is denied the receipt says ``blocked`` or ``outcome_unknown``, never success.
* ``arch_c16_5`` naming a live cross-scope request runs it on the deployment-exclusive session
  (the global deny first; the deployment reopens only when every scope matches one coverage
  manifest); an RB7 readmission request is refused there (it runs only under a reviewed plan).
* ``arch_c15_6`` appends an immutable rehearsal proposal; ``arch_c15_4`` reads the recovery
  decision over the original's intent frontier and records it; ``arch_c15_5`` (cutover) under a
  ``reset_only`` decision of the plan's current version is RB7 reset and readmission
  (``ControlState.readmit``: the plan's scopes retired for good, new scopes and a new baseline
  readmitted into the plan's new incarnation from current authority, the old history and replay
  lost; only from exactly the recovery fence the decision read; ADR-114 to ADR-116; the new
  scopes' definitions travel in the live readmission request), and
  otherwise refuses with a typed 503 until restore readiness and the candidate cutover exist
  (D-OPS01-3).
* ``arch_c16_4`` (barrier impact) asks the semantic owner given as ``impact`` what a containment of
  the whole scope holds; without one it is a typed 503. It changes nothing and is never complete:
  the receipt is ``partial`` and names no record, for the answer is the scope itself (ADR-297).

Nothing is connected in the shipped runtime (``Runtime.operations`` is ``None``): every read and
command refuses with a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.causal_lineage import ContainmentPlan
from engine.current_control import DEPLOYMENT_SCOPE, evidence_id
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
    decode_graph_input,
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import history_page, page, query_parameters
from . import projection
from .control_state import ControlOutcome, ControlState, ScopeControl
from .rehearsals import E201, RehearsalBook, decode_rehearsal

OPERATIONS_PURPOSE: Final = "operations control"
READS: Final = ("arch_c15_1", "arch_c15_2", "arch_c15_3", "arch_c16_1", "arch_c16_2", "arch_c16_3")
IMPACT: Final = "arch_c16_4"
COMMANDS: Final = ("arch_c15_4", "arch_c15_5", "arch_c15_6", IMPACT, "arch_c16_5")
# What a containment of one whole control scope holds: the semantic owner's answer.
ScopeImpact = Callable[[str], ContainmentPlan]
# The omission code of a retired scope's history page: the control audit only (ADR-117 §7).
RETIRED_HISTORY_LOST: Final = "scope_retired_history_and_replay_lost"
_DEPENDENCY_ERRORS: Final = (TimeoutError, ConnectionError)
# The G5 step each controller phase has reached (T1, pending write, T2, ready write, T3).
_STEP: Final = {
    "DB_prepare_denied": 1,
    "pending_unknown": 1,
    "witness_pending": 2,
    "DB_apply_unknown": 2,
    "DB_applied_denied": 3,
    "ready_unknown": 3,
    "DB_finalize": 4,
    "completed": 5,
}
# The G5 cross-scope step each deployment-mutation state has reached.
_CROSS_STEP: Final = {
    "denied": 1,
    "pending_unknown": 1,
    "deployment_pending": 2,
    "scopes_settled": 3,
    "ready_unknown": 3,
    "deployment_ready": 4,
    "completed": 5,
}
_PRODUCER: Final = {"completed": "succeeded", "conflict": "blocked", "blocked": "blocked"}


def _progress(outcome: ControlOutcome) -> Progress:
    if outcome.scope_id == DEPLOYMENT_SCOPE:
        return Progress(_CROSS_STEP.get(outcome.reached or "", 0), 5, "G5 cross-scope step", None)
    return Progress(_STEP.get(outcome.reached or "", 0), 5, "G5 control step", None)


def _audit(outcome: ControlOutcome) -> Ref:
    document = outcome.evidence_id or evidence_id(outcome.scope_id, outcome.mutation_id)
    return Ref(projection.G5, "G5.ControlMutation", document)


def _ask[T](lookup: Callable[..., T | None], *args: object) -> T:
    """Ask the controller; a timeout, lost connection or no answer is unknown current state."""
    try:
        answer = lookup(*args)
    except _DEPENDENCY_ERRORS:
        raise CommandRefusal("current_authority_unknown", 503, "controller_dependency") from None
    if answer is None:
        raise CommandRefusal("current_authority_unknown", 503, "controller_unanswered")
    return answer


def _parameter(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


class OperationsOwner:
    """The owner of the ARCH-C15/C16 handlers and reads (module docstring)."""

    def __init__(
        self, state: ControlState, catalog: Catalog, impact: ScopeImpact | None = None
    ) -> None:
        self.state = state
        self.impact = impact
        self.catalog = catalog
        self.book = RehearsalBook()
        # (scope_id, mutation_id) -> the command that ran it, for the history's receipt IDs.
        self._control_commands: dict[tuple[str, str], str] = {}

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's five handlers installed, each declared to run under the
        operations purpose only (ADR-124 §3)."""
        handlers = {
            "arch_c15_4": self.validate,
            "arch_c15_5": self.cutover,
            "arch_c15_6": self.plan,
            IMPACT: self.contained,
            "arch_c16_5": self.control,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=OPERATIONS_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The current transport head of a rehearsal or barrier command's target (``None``:
        absent)."""
        if operation_id == IMPACT:
            shown = self._scope(scope, {p.name: p.value for p in path_parameters}.get("id", ""))
            if shown is None:
                return None
            etag, ref = projection.barrier_head(shown)
            return TargetHead(etag, (ref,))
        if operation_id not in ("arch_c15_4", "arch_c15_5"):
            return None
        names = {p.name: p.value for p in path_parameters}
        record = self.book.record(scope.tenant_id, scope.realm, names.get("id", ""))
        return None if record is None else TargetHead(record.etag, (record.head.ref,))

    # --- command handlers -------------------------------------------------------------------

    def control(self, invocation: Invocation) -> OwnerResult:
        """``arch_c16_5``: one control mutation through the whole G5 protocol."""
        request = decode_control_input(invocation.input)
        if request.checkpoint_ref is not None:
            raise CommandRefusal("invalid_semantics", 422, "control_checkpoint_unsupported")
        outcome: ControlOutcome = _ask(
            self.state.control,
            invocation.scope,
            request.target_ref,
            invocation.context.guard.budget_root_id,
        )
        self._control_commands[outcome.scope_id, outcome.mutation_id] = invocation.command_id
        return OwnerResult(
            target_ref=projection.scope_ref(outcome.scope_id),
            job_id=None,
            producer_state=_PRODUCER.get(outcome.state, "outcome_unknown"),
            progress=_progress(outcome),
            result_refs=(request.target_ref, *request.basis_refs),
            audit_ref=_audit(outcome),
        )

    def contained(self, invocation: Invocation) -> OwnerResult:
        """``arch_c16_4``: what a containment of the barrier's whole scope holds."""
        asked = decode_graph_input(invocation.input)
        scope = self._scope(invocation.scope, _parameter(invocation))
        if scope is None:
            raise CommandRefusal("absent", 404, "barrier_absent")
        if scope.retired:
            raise CommandRefusal("conflict", 409, "scope_retired")
        ref = projection.scope_ref(scope.scope_id)
        events = self._events(invocation.scope, scope.scope_id)
        base = projection.evidence_ref(events[-1]) if events else ref
        if asked["direction"] == "inbound" or asked["edge_kinds"]:
            raise CommandRefusal("invalid_semantics", 422, "impact_not_narrowed")
        if set(asked["roots"]) != {ref}:
            raise CommandRefusal("invalid_semantics", 422, "root_not_of_the_barrier")
        if asked["cut"] != base:
            raise CommandRefusal("conflict", 409, "control_head_differs")
        plan = self._contain(scope.scope_id)
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state="partial",  # no selective answer exists for a whole scope
            progress=Progress(0, len(plan.closed_domains), "consumer domains that answered", base),
            result_refs=(ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _contain(self, scope_id: str) -> ContainmentPlan:
        """The semantic owner's answer. No owner, a failing one, another answer, or one that does
        not hold the whole scope is no answer."""
        if self.impact is None:
            raise CommandRefusal("dependency_unavailable", 503, "impact_provider_unavailable")
        try:
            plan = self.impact(scope_id)
        except Exception:
            plan = None
        if not isinstance(plan, ContainmentPlan) or not (
            plan.effective and plan.scopes == {scope_id} and plan.closed_domains
        ):
            raise CommandRefusal("dependency_unavailable", 503, "impact_provider_unanswered")
        return plan

    def _scope(self, grant: GrantScope, scope_id: str) -> ScopeControl | None:
        """The scope, if ``grant`` may see it."""
        return next((s for s in _ask(self.state.scopes, grant) if s.scope_id == scope_id), None)

    def plan(self, invocation: Invocation) -> OwnerResult:
        """``arch_c15_6``: append one immutable recovery rehearsal proposal."""
        rehearsal = decode_rehearsal(invocation.input)
        if not set(rehearsal.plan.scope_ids) <= self._visible_ids(invocation.scope):
            raise CommandRefusal("absent", 404, "scope_absent")  # never name a hidden scope
        version = self.book.append(
            invocation.tenant_id or "",
            invocation.realm,
            rehearsal,
            invocation.principal_id,
            invocation.command_id,
            invocation.now,
        )
        return OwnerResult(
            target_ref=version.ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "rehearsal proposal", None),
            result_refs=(version.ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def validate(self, invocation: Invocation) -> OwnerResult:
        """``arch_c15_4``: the recovery decision for the rehearsal's exact current version."""
        request = decode_control_input(invocation.input)
        tenant, realm = invocation.tenant_id or "", invocation.realm
        record = self.book.record(tenant, realm, _parameter(invocation))
        if record is None or not _shown(record, self._visible_ids(invocation.scope)):
            raise CommandRefusal("absent", 404, "rehearsal_absent")
        if request.target_ref != record.head.ref:
            raise CommandRefusal("conflict", 409, "rehearsal_head_differs")
        check = _ask(self.state.recovery_check, invocation.scope, record.head.rehearsal.plan)
        validation = self.book.validate(
            tenant,
            realm,
            record.rehearsal_id,
            request.target_ref,
            check,
            invocation.principal_id,
            invocation.command_id,
            invocation.now,
        )
        return OwnerResult(
            target_ref=record.head.ref,
            job_id=None,
            producer_state="succeeded" if check.mode is not None else "blocked",
            progress=Progress(1, 1, "recovery decision", None),
            result_refs=(validation.ref,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def cutover(self, invocation: Invocation) -> OwnerResult:
        """``arch_c15_5``: RB7 reset and readmission under a reviewed ``reset_only`` decision;
        otherwise refused before any effect until restore readiness exists."""
        review = decode_review_input(invocation.input)
        tenant, realm = invocation.tenant_id or "", invocation.realm
        record = self.book.record(tenant, realm, _parameter(invocation))
        if record is None or not _shown(record, self._visible_ids(invocation.scope)):
            raise CommandRefusal("absent", 404, "rehearsal_absent")
        if review.candidate_ref != record.head.ref:
            raise CommandRefusal("conflict", 409, "rehearsal_head_differs")
        if review.decision != "approve":
            raise CommandRefusal("invalid_semantics", 422, "review_not_approved")
        if not record.validations or record.validations[-1].check.mode != "reset_only":
            raise CommandRefusal("dependency_unavailable", 503, "restore_readiness_unavailable")
        if record.readmitted:
            raise CommandRefusal("conflict", 409, "readmission_completed")
        latest = record.validations[-1]
        if latest.rehearsal_ref != record.head.ref:  # the decision is of an older plan version
            raise CommandRefusal("conflict", 409, "validation_stale")
        if review.readout_refs != (latest.ref,):  # the operator reviewed exactly this decision
            raise CommandRefusal("conflict", 409, "validation_differs")
        outcome: ControlOutcome = _ask(  # only from the fence the decision read (ADR-115)
            self.state.readmit,
            invocation.scope,
            record.head.rehearsal.plan,
            invocation.context.guard.budget_root_id,
            latest.check.fence_nonce,
        )
        run = self.book.readmit(
            tenant,
            realm,
            record.rehearsal_id,
            latest.ref,
            outcome,
            invocation.principal_id,
            invocation.command_id,
            invocation.now,
        )
        return OwnerResult(
            target_ref=record.head.ref,
            job_id=None,
            producer_state=_PRODUCER.get(outcome.state, "outcome_unknown"),
            progress=_progress(outcome),
            result_refs=(run.ref, latest.ref),
            audit_ref=_audit(outcome),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], dict[str, Any] | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the six reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        if operation_id.startswith("arch_c16"):
            connected = self.impact is not None
            scopes = {s.scope_id: s for s in _ask(self.state.scopes, grant)}
            if operation_id == "arch_c16_1":
                ids = sorted(  # RB7 retired scopes are no longer barrier inventory (ADR-116)
                    i
                    for i in scopes
                    if (only is None or i == only)
                    and (cursor is None or i > cursor)
                    and not scopes[i].retired
                )
                shown = ids[:limit]
                items = [
                    projection.barrier(
                        scopes[i], self._events(grant, i), grant, self.catalog, connected
                    )
                    for i in shown
                ]
                more = shown[-1] if len(ids) > limit else None
                omitted = projection.barrier_omissions(
                    list(zip((scopes[i] for i in shown), items, strict=True))
                )
                return page(items, more, omitted, grant, "BarrierPage")
            scope = scopes.get(identifier)
            if scope is None:
                raise CommandRefusal("absent", 404, "barrier_absent")
            events = self._events(grant, identifier)
            if operation_id == "arch_c16_2":
                body = projection.barrier(scope, events, grant, self.catalog, connected)
                return {
                    "state": projection.barrier_state(
                        scope, body, grant, self.catalog, now, connected
                    ),
                    "document": body,
                }
            receipts = self._receipts(receipt)
            entries = [
                projection.control_history(
                    e, receipts(self._control_commands.get((identifier, e.mutation_id)))
                )
                for e in events
            ]
            # A retired scope's control evidence stays an audit read (G5 keeps immutable intent
            # evidence apart from payload), labelled partial: its data history and replay are
            # lost (RB7; ADR-117 §7).
            lost = [RETIRED_HISTORY_LOST] if scope.retired else []
            return history_page(entries, cursor, limit, only, grant, "BarrierHistory", lost)
        tenant, realm = grant.tenant_id, grant.realm
        visible = self._visible_ids(grant)
        if operation_id == "arch_c15_1":
            omissions: list[str] = []
            items = []
            records = [
                r
                for r in self.book.records(tenant, realm)
                if (only is None or r.rehearsal_id == only)
                and (cursor is None or r.rehearsal_id > cursor)
                and _shown(r, visible)
            ]
            for listed in records[:limit]:
                latest = self._latest_receipt(listed, receipt)
                if latest is None:
                    omissions.append("receipt_unavailable")
                    continue
                items.append(projection.recovery(listed, latest))
            more = records[limit - 1].rehearsal_id if len(records) > limit else None
            return page(items, more, sorted(set(omissions)), grant, "RecoveryPage")
        record = self.book.record(tenant, realm, identifier)
        if record is None or not _shown(record, visible):
            raise CommandRefusal("absent", 404, "rehearsal_absent")
        if operation_id == "arch_c15_2":
            operation = self._latest_receipt(record, receipt)
            if operation is None:
                raise CommandRefusal("current_authority_unknown", 503, "receipt_unavailable")
            return {
                "state": projection.recovery_state(record, grant, self.catalog, now),
                "document": projection.recovery(record, operation),
            }
        entries = projection.recovery_history(record, self._receipts(receipt))
        return history_page(entries, cursor, limit, only, grant, "RecoveryHistory")

    def _visible_ids(self, grant: GrantScope) -> frozenset[str]:
        return frozenset(s.scope_id for s in _ask(self.state.scopes, grant))

    def _events(self, grant: GrantScope, scope_id: str) -> tuple[Any, ...]:
        found: tuple[Any, ...] = _ask(self.state.events, grant, scope_id)
        return found

    @staticmethod
    def _receipts(
        receipt: Callable[[str], dict[str, Any] | None],
    ) -> Callable[[str | None], str | None]:
        def operation_id(command_id: str | None) -> str | None:
            found = None if command_id is None else receipt(command_id)
            return None if found is None else str(found["operation_id"])

        return operation_id

    @staticmethod
    def _latest_receipt(
        record: Any, receipt: Callable[[str], dict[str, Any] | None]
    ) -> dict[str, Any] | None:
        commands = [
            *(v.command_id for v in record.validations),
            *(r.command_id for r in record.readmissions),
        ] or [record.head.command_id]
        return receipt(commands[-1])


def _shown(record: Any, visible: frozenset[str]) -> bool:
    """A rehearsal is shown only when every version names only scopes the grant can see."""
    return all(set(v.rehearsal.plan.scope_ids) <= visible for v in record.versions)


def read_operations(
    service: CommandService,
    owner: OperationsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one ARCH-C15/C16 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, OPERATIONS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "operations_owner_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> dict[str, Any] | None:
        # Only the caller's own retained receipt, as the receipt read itself answers it.
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        return entry.operation.wire()

    return owner.read(operation_id, grant, identifier, query, receipt, now)
