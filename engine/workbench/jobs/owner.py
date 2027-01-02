"""The job, root-budget, capacity and work owner: its command handlers and its reads.

``JobsOwner`` mounts the one durable-execution kernel (``engine.execution``) on the shared
command protocol. ``install`` adds its handlers through ``CommandRegistry.with_handler`` only,
each declared to run under ``JOBS_PURPOSE``, so every command passes the shared admission,
idempotency, purpose, scope, policy-epoch, control-generation and budget-root checks first, and
the browser and API clients reach the same handler. ``read_jobs`` serves the reads after the same
current-scope check (identity, current-control witness, provider, grant scope and the exact
operation permission). A read refuses (400) a filter or cursor it cannot honour.

Commands (each resolves the job or ledger the caller may see, else 404, and compares the input's
``target_ref``/``root_ref`` with its current head, else 409; a job act compares it again in its
own transaction under the kernel's locks, ``lock_jobs``, before any effect):

* ``arch_c11_6`` cancel: the kernel's ``cancel`` of the job's whole cancellation scope (the job
  and every job sharing it); unstarted jobs are cancelled, a running one is asked to stop at a
  safe checkpoint, committed effects and spend stay. The kernel needs no current control for it;
  the shared protocol does. It spends nothing, so it is declared to accept a recorded but
  exhausted root (operator decision B70, ADR-128 §1).
* ``arch_c11_8`` reconcile: one ``requests`` unit is reserved in the original root (current
  control, adopted budget) before the job kind's reconciler looks up the same effect key; its
  finding settles only the attempt it was asked about, and comes from the effect owner, never
  the request. The lookup is charged in its own act as soon as it returned or raised, whatever it
  found and whatever happens to its finding; one without an answer leaves the job held. It is
  declared to accept an exhausted root, and a lookup past the root's counted limits is reserved
  and charged all the same, the excess recorded as the root's ``past_limit`` (operator decision
  B70, ADR-128 §2); approval expiry, wall time, the outstanding bound and cash still refuse it.
* ``arch_c11_7`` retry: asks the one scheduler to dispatch a due queued job now, under current
  control and the job's own adopted original root; it never makes a job due early, resets
  attempts or budget, or resubmits an unreconciled effect, and refuses (409) a job past its
  deadline or without an attempt left, which nothing would ever dispatch.
* ``arch_c11_4`` pause and ``arch_c11_5`` resume: refused (422 ``g4_transition_unapproved``)
  after resolution: the approved G4 table has no operator pause or resume transition.
* ``arch_c12_5`` and ``c201_ui16_6`` budget decisions (``budget_decisions``): an appointed budget
  owner's exact restatement of the approved limits, recorded under a source gate (403 unappointed,
  503 without the gate); no increase or reset exists.
* ``c201_ui16_7`` work assignment (``work_assignment``): one more immutable observation of a work
  item at its exact head; it coordinates only and settles no effect.
* ``c201_ui10_3`` rate-policy proposal (``rate_policies``) and ``c201_ui10_4`` circuit action
  (``origins``: always refused, no transition is declared): installed only with their seam.

The origin, capacity and cost reads (``origins``, ``cost_readouts``) need a connected producer:
without it they answer a typed 503 or an unknown frame, never a fabricated row. The work read is
``work_items``. ``provides`` says which operations this mount can serve at all.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final, Literal, Protocol

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import (
    CLAIMABLE_STATES,
    TERMINAL_STATES,
    Adoption,
    Appointment,
    ChargedLookup,
    CurrentContext,
    ExecutionRefusal,
    JobView,
    JournalEntry,
    LedgerView,
    RootLedger,
    Usage,
    appointments,
    budget_adoption,
    cancel,
    charge_lookup,
    document_identity,
    is_member,
    list_job_ids,
    list_jobs,
    list_ledger_ids,
    list_ledgers,
    lock_jobs,
    read_attempts,
    read_attempts_of,
    read_job,
    read_journal,
    read_ledger,
    read_ledger_journal,
    reconcile,
    require_adopted,
    reserve_lookup,
    root_budget_state,
    settles_held,
)
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    BudgetRootState,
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
)
from ..registration import GrantScope
from ..resources import E201, action, page, query_parameters
from . import budget_decisions, cost_readouts, origins, projection, work_items
from .budget_decisions import DecisionEvidence
from .list_pages import Frame, ListQuery, PageCursors, serve
from .origins import OriginSource
from .rate_policies import RatePolicyProposals, RateReferences, propose
from .store import LOCK_WAIT, JobStore, OutcomeUnknown, database_now, refused, require_root
from .work_assignment import assign

JOBS_PURPOSE: Final = "operations execution"
JOB_READS: Final = ("arch_c11_1", "arch_c11_2", "arch_c11_3", "arch_c11_9", "arch_c11_10")
BUDGET_READS: Final = (
    "arch_c12_1",
    "arch_c12_2",
    "arch_c12_3",
    "arch_c12_4",
    "c201_ui16_1",
    "c201_ui16_2",
    "c201_ui16_3",
)
FRAME_READS: Final = ("c201_ui10_2", "c201_ui16_4")
WORK_READS: Final = ("c201_ui16_5",)
READS: Final = (*JOB_READS, *BUDGET_READS, "c201_ui10_1", *FRAME_READS, *WORK_READS)
# The recovery commands that accept a recorded but exhausted root (operator decision B70): a
# cancellation spends nothing, and a reconciliation lookup past the limit is recorded overspend.
EXHAUSTED_ROOT_COMMANDS: Final = ("arch_c11_6", "arch_c11_8")
COMMANDS: Final = (
    "arch_c11_4",
    "arch_c11_5",
    "arch_c11_6",
    "arch_c11_7",
    "arch_c11_8",
    "arch_c12_5",
    "c201_ui16_6",
    "c201_ui16_7",
)
# Commands installed only when their seam is connected (else the protocol's typed 503).
ORIGIN_COMMANDS: Final = ("c201_ui10_3", "c201_ui10_4")
OWNED: Final = (*READS, *COMMANDS, *ORIGIN_COMMANDS)
# The reads whose ``filter_ref`` selects something (a root ledger, a ledger, a history entry's
# evidence, a work item; a frame's only with its producer, then an origin or a root ledger) and the
# reads that page by a cursor; any other read refuses both (400): an ignored filter or cursor
# would claim a page it did not select. Cursors are ``list_pages``.
FILTERED: Final = frozenset(
    {
        "arch_c11_1",
        "arch_c11_3",
        "arch_c12_1",
        "c201_ui16_1",
        "arch_c12_3",
        "c201_ui16_3",
        "c201_ui16_5",
    }
)
CURSORED: Final = FILTERED | {"arch_c11_9", "arch_c11_10"}
JOB_OWNER: Final = "job owner"
# The reasons only the original root's budget owner can remove.
ROOT_BLOCKS: Final = ("budget_exhausted", "budget_unadopted")
JOB_COMMANDS: Final = ("arch_c11_4", "arch_c11_5", "arch_c11_6", "arch_c11_7", "arch_c11_8")
BUDGET_COMMANDS: Final = ("arch_c12_5", "c201_ui16_6")
# Each read's omission when its producer is not connected (the frame is unknown, not empty).
FRAME_OMISSIONS: Final = {
    "c201_ui10_2": "origin_rate_state_unavailable",
    "c201_ui16_4": "allocation_policy_unavailable",
}
# The ledger history never shows reconciliation lookups: the kernel charges them to the ledger
# without a journal document (D-OPS02-5).
LOOKUPS_UNJOURNALED: Final = "reconciliation_lookups_not_journaled"
SNAPSHOTS_UNRETAINED: Final = "ledger_snapshots_not_retained"
LOOKUP_CHARGE: Final = projection.LOOKUP_CHARGE
# Ordinary contention on the root (a budget decision may hold it across two bounded evidence
# questions and its own lock waits) is waited out this long before a lookup's charge is stranded.
CHARGE_PATIENCE_SECONDS: Final = 15.0
CHARGE_PAUSE_SECONDS: Final = 0.1
# What one reconcile spends on charging earlier stranded lookups before its own work: at most
# this many charges, started within this many seconds (each act's own lock waits are bounded by
# the store); the rest wait for the next reconcile or the mount's timer (ADR-128 §4).
STRANDED_PER_RECONCILE: Final = 8
STRANDED_SECONDS: Final = 4.0
# The only kernel refusal of a lookup charge that trying again may clear (the database clock).
# Any other refusal is permanent: the lookup is recorded as unchargeable and never retried;
# ``reservation_missing`` says the reservation is gone, so it was charged already.
TRANSIENT_CHARGE_REFUSALS: Final = frozenset({"clock_unavailable"})
FINDINGS: Final = ("absent", "completed", "unknown")
Finding = Literal["absent", "completed", "unknown"]


@dataclass(frozen=True, slots=True)
class Lookup:
    """An effect owner's authorized lookup of one effect key: what it found and used.

    What settles a held job: ``completed`` (the effect happened) or ``absent`` (it did not), each
    with ``actual``, the attempt's actual use as an exact ``Usage`` of known cash that is never
    more than the held attempt's reservation in any dimension. ``unknown`` (``actual`` is then
    ignored) keeps the hold. Any other answer, including a settling finding without such an
    ``actual``, is read as ``unknown``: the lookup is charged and the job stays held."""

    finding: Finding
    actual: Usage | None


class Reconciler(Protocol):
    """A job kind's effect owner: looks up the same effect key (read-only, external) and
    answers a ``Lookup`` (its docstring says what settles a job)."""

    def lookup(self, job: JobView) -> Lookup: ...


@dataclass(frozen=True, slots=True)
class StrandedLookup:
    """A lookup that ran and whose charge could not be written in this process: its reservation
    stays listed as unknown until a later charge (``charge_stranded_lookups``) spends it."""

    tenant_id: str
    scope_id: str
    job_id: str
    lookup_id: str
    policy_epoch: int


@dataclass(frozen=True, slots=True)
class UnchargeableLookup:
    """A lookup that ran and whose charge the kernel refused for a permanent reason (``code``):
    it is not retried; its reservation stays listed as unknown in the root (never released),
    awaiting the durable lookup journal's recovery (D-OPS02-11)."""

    lookup: StrandedLookup
    code: str


@dataclass(frozen=True, slots=True)
class _Root:
    """A job's original root as one read saw it, and whether its limits are adopted."""

    view: LedgerView
    adoption: Adoption


def _parameter(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


class JobsOwner:
    """The owner of the ARCH-C11/C12 and C201-UI10/UI16 handlers and reads (module docstring)."""

    def __init__(
        self,
        store: JobStore,
        catalog: Catalog,
        *,
        reconcilers: Mapping[str, Reconciler] | None = None,
        budget_owners: Collection[Appointment] = (),
        wake: Callable[[], None] | None = None,
        decision_evidence: DecisionEvidence | None = None,
        origin_source: OriginSource | None = None,
        rate_references: RateReferences | None = None,
        allocation_policy: Ref | None = None,
        charge_patience: float = CHARGE_PATIENCE_SECONDS,
    ) -> None:
        if allocation_policy is not None and allocation_policy.version is None:
            raise ValueError("a cost allocation policy is an exact versioned reference")
        self.store = store
        self.catalog = catalog
        self.reconcilers = dict(reconcilers or {})
        self.budget_owners = budget_owners
        self.wake = wake
        # Other owners' seams, absent in the shipped runtime: the source gate and reviews, the
        # origins, the rate-policy references and the exact cost allocation policy.
        self.decision_evidence = decision_evidence
        self.origin_source = origin_source
        self.rate_references = rate_references
        self.allocation_policy = allocation_policy
        self.rate_proposals = RatePolicyProposals()
        self.cursors = PageCursors()  # keyed by a process-local secret
        # How long a lookup's charge waits out ordinary lock contention before it is stranded.
        self.charge_patience = charge_patience
        # Lookups that ran and whose charge failed, by lookup reservation (process-local: a
        # killed process loses them, D-OPS02-11).
        self._stranded: dict[tuple[str, str], StrandedLookup] = {}
        self._unchargeable: dict[tuple[str, str], UnchargeableLookup] = {}
        self._stranded_lock = threading.Lock()

    @property
    def budget_owners(self) -> frozenset[Appointment]:
        """The appointed budget owners, each for one tenant: a human appointment (H104), never
        inferred; empty in the shipped runtime."""
        return self._budget_owners

    @budget_owners.setter
    def budget_owners(self, owners: Collection[Appointment]) -> None:
        self._budget_owners = appointments(owners)  # a bare principal set is refused

    def provides(self, operation_id: str) -> bool:
        """Whether this mount can ever serve ``operation_id``: false for an operation without
        its producer or always refused (no pause, resume or circuit transition is declared)."""
        if operation_id in ("arch_c11_4", "arch_c11_5", "c201_ui10_4"):
            return False
        needed: dict[str, object] = {
            "arch_c11_7": self.wake is not None,
            "arch_c11_8": self.reconcilers,
            "c201_ui10_1": self.origin_source is not None,
            "c201_ui10_2": self.origin_source is not None,
            "c201_ui10_3": self.rate_references is not None,
            "c201_ui16_4": self.allocation_policy is not None,
        }
        decides = bool(self.budget_owners) and self.decision_evidence is not None
        needed |= dict.fromkeys(BUDGET_COMMANDS, decides)
        return operation_id in OWNED and bool(needed.get(operation_id, True))

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's handlers installed under the jobs purpose only
        (ADR-124 §3); an origin command stays uninstalled without its seam."""
        handlers = {
            "arch_c11_4": self.pause,
            "arch_c11_5": self.resume,
            "arch_c11_6": self.cancel,
            "arch_c11_7": self.retry,
            "arch_c11_8": self.reconcile,
            "arch_c12_5": self.budget_decision,
            "c201_ui16_6": self.budget_decision,
            "c201_ui16_7": self.assign_work,
        }
        installed = list(COMMANDS)
        if self.rate_references is not None:
            handlers["c201_ui10_3"] = self.propose_rate_policy
            installed.append("c201_ui10_3")
        if self.origin_source is not None:
            handlers["c201_ui10_4"] = self.circuit_action
            installed.append("c201_ui10_4")
        for operation_id in installed:
            registry = registry.with_handler(
                operation_id,
                handlers[operation_id],
                purpose=JOBS_PURPOSE,
                accepts_exhausted_root=operation_id in EXHAUSTED_ROOT_COMMANDS,
            )
        return registry

    # --- provider seams ---------------------------------------------------------------------

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The current head of a job command's target (``None``: absent or hidden)."""
        if operation_id not in JOB_COMMANDS:
            return None
        names = {p.name: p.value for p in path_parameters}
        view = self._job(scope, names.get("id", ""))
        if view is None:
            return None
        return TargetHead(projection.job_etag(view), (projection.job_ref(view),))

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        """The kernel's answer for a command's original root: ``admitted``, ``exhausted``,
        ``absent`` (missing or hidden) or ``None`` (current control unavailable)."""
        view = self.store.snapshot(
            scope.tenant_id,
            lambda c: read_ledger(c, budget_root_id, self.store.visible(scope), scope.tenant_id),
        )
        if view is None:
            return "absent"
        return self.store.act(
            scope.tenant_id,
            lambda c: root_budget_state(
                c, budget_root_id, self.store.context(c, view.scope_id, scope.tenant_id)
            ),
        )

    # --- job commands -----------------------------------------------------------------------

    def _job(self, grant: GrantScope, job_id: str) -> JobView | None:
        return self.store.snapshot(
            grant.tenant_id,
            lambda c: read_job(c, job_id, self.store.visible(grant), grant.tenant_id),
        )

    def _resolve(self, invocation: Invocation) -> tuple[JobView, Any]:
        request = decode_control_input(invocation.input)
        if request.checkpoint_ref is not None:
            raise CommandRefusal("invalid_semantics", 422, "checkpoint_unsupported")
        view = self._job(invocation.scope, _parameter(invocation))
        if view is None:
            raise CommandRefusal("absent", 404, "job_absent")
        if request.target_ref != projection.job_ref(view):
            raise CommandRefusal("conflict", 409, "job_head_differs")
        if invocation.context.guard.budget_root_id != view.root_ledger_id:
            raise CommandRefusal("conflict", 409, "budget_root_differs")
        return view, request

    def _result(
        self,
        invocation: Invocation,
        after: JobView,
        producer_state: str,
        progress: Progress,
        refs: tuple[Ref, ...],
        audit: Ref | None = None,
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=projection.job_ref(after),
            job_id=after.job_id,
            producer_state=producer_state,
            progress=progress,
            result_refs=refs,
            audit_ref=audit or Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _hold(
        self, conn: Any, invocation: Invocation, view: JobView, context: CurrentContext
    ) -> JobView:
        """The job re-read under the kernel's own locks inside the act's transaction, still at
        the head the caller named (409 otherwise): nothing can change it before the commit."""
        lock_jobs(conn, (view.job_id,), context)
        grant = invocation.scope
        held = read_job(conn, view.job_id, self.store.visible(grant), grant.tenant_id)
        if held is None:
            raise CommandRefusal("absent", 404, "job_absent")
        if projection.job_ref(held) != projection.job_ref(view):
            raise CommandRefusal("conflict", 409, "job_head_differs")
        return held

    def _after(self, conn: Any, invocation: Invocation, view: JobView) -> JobView:
        """The job as the act's own transaction left it (no read after the commit)."""
        grant = invocation.scope
        return read_job(conn, view.job_id, self.store.visible(grant), grant.tenant_id) or view

    def pause(self, invocation: Invocation) -> OwnerResult:
        """``arch_c11_4``: no operator pause transition is approved in G4 (module docstring)."""
        self._resolve(invocation)
        raise CommandRefusal("invalid_semantics", 422, "g4_transition_unapproved")

    def resume(self, invocation: Invocation) -> OwnerResult:
        """``arch_c11_5``: G4 has no transition out of ``suspended`` (module docstring)."""
        self._resolve(invocation)
        raise CommandRefusal("invalid_semantics", 422, "g4_transition_unapproved")

    def cancel(self, invocation: Invocation) -> OwnerResult:
        """``arch_c11_6``: cancel the job's whole cancellation scope through the kernel."""
        view, request = self._resolve(invocation)
        if view.state in TERMINAL_STATES:
            raise CommandRefusal("conflict", 409, "job_terminal")
        if view.cancellation.cancelled:
            raise CommandRefusal("conflict", 409, "already_cancelled")
        tenant = invocation.scope.tenant_id

        def act(conn: Any) -> OwnerResult:
            context = self.store.context(conn, view.scope_id, tenant)
            self._hold(conn, invocation, view, context)
            done = cancel(conn, view.cancellation_scope_id, invocation.command_id, context)
            after = self._after(conn, invocation, view)
            jobs = (*done.cancelled, *done.cancel_requested)
            return self._result(
                invocation,
                after,
                after.state,
                Progress(len(done.cancelled), len(jobs), "job in the cancellation scope", None),
                (
                    *(Ref(projection.G4, "G4.JobSpec", job) for job in jobs),
                    *request.basis_refs,
                ),
                Ref(
                    projection.G4,
                    "G4.CancellationScope",
                    document_identity(
                        "cancellation", view.cancellation_scope_id, str(done.generation)
                    ),
                ),
            )

        try:
            return self.store.act(tenant, act)
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None

    def retry(self, invocation: Invocation) -> OwnerResult:
        """``arch_c11_7``: ask the scheduler to dispatch a due queued job now.

        Current control, the original root and its adoption are checked under the locks that
        hold the job's head, then the scheduler is woken; its claim checks all of it again."""
        view, request = self._resolve(invocation)
        if view.state == "reconciliation_hold":
            raise CommandRefusal("conflict", 409, "reconcile_first")
        if view.state not in CLAIMABLE_STATES:
            raise CommandRefusal("conflict", 409, "not_retryable")
        if self.wake is None:
            raise CommandRefusal("dependency_unavailable", 503, "worker_unavailable")
        tenant = invocation.scope.tenant_id

        def act(conn: Any) -> OwnerResult:
            context = self.store.context(conn, view.scope_id, tenant)
            held = self._hold(conn, invocation, view, context)
            blocked = undispatchable(held, database_now(conn))
            if blocked is not None:
                raise CommandRefusal("conflict", 409, blocked)
            require_root(conn, held.root_ledger_id, context)
            require_adopted(conn, held.root_ledger_id, self.budget_owners)
            return self._result(
                invocation,
                held,
                held.state,
                projection_progress(held),
                (projection.job_ref(held), *request.basis_refs),
            )

        try:
            result = self.store.act(tenant, act)
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None
        self.wake()
        return result

    def reconcile(self, invocation: Invocation) -> OwnerResult:
        """``arch_c11_8``: settle a held job from its effect owner's lookup of the same key.

        Any reconcile first charges the caller's tenant's stranded lookups (earlier lookups whose
        charge could not be written), whatever it then answers itself."""
        tenant = invocation.scope.tenant_id
        self.charge_stranded_lookups(
            tenant,
            scopes=self.store.visible(invocation.scope),
            limit=STRANDED_PER_RECONCILE,
            seconds=STRANDED_SECONDS,
        )
        view, request = self._resolve(invocation)
        if view.state != "reconciliation_hold":
            raise CommandRefusal("conflict", 409, "not_held")
        reconciler = self.reconcilers.get(view.kind)
        if reconciler is None:
            raise CommandRefusal("dependency_unavailable", 503, "reconciler_unavailable")
        adoption = self.store.snapshot(
            tenant, lambda c: budget_adoption(c, view.root_ledger_id, self.budget_owners)
        )
        if not adoption.adopted:
            raise CommandRefusal("conflict", 409, "budget_unadopted")

        def reserve(conn: Any) -> tuple[str, int, RootLedger]:
            context = self.store.context(conn, view.scope_id, tenant)
            self._hold(conn, invocation, view, context)
            held = reserve_lookup(
                conn,
                view.job_id,
                lookup_id=invocation.command_id,
                lookup=LOOKUP_CHARGE,
                context=context,
                past_limit=True,  # B70: recorded overspend, never refused for the limit
            )
            require_adopted(conn, view.root_ledger_id, self.budget_owners)
            grant = invocation.scope
            root = read_ledger(conn, view.root_ledger_id, self.store.visible(grant), tenant)
            if root is None:  # the job's own root, just reserved under its locks
                raise CommandRefusal("current_authority_unknown", 503, "job_root_unreadable")
            return held, context.policy_epoch, root.ledger

        try:
            held, epoch, ledger = self.store.act(tenant, reserve)  # durable before the lookup
        except ExecutionRefusal as refusal:
            raise refused(refusal) from None
        found = _looked_up(reconciler, view)
        if not settles_held(ledger, view.job_id, held, found.finding, found.actual):
            # Nothing the kernel could settle the held attempt with: an unanswered lookup
            # (charged, still held: 202), not a settlement refused after the charge.
            found = Lookup("unknown", None)
        stranded = StrandedLookup(tenant, view.scope_id, view.job_id, invocation.command_id, epoch)

        def settle(conn: Any, charged: ChargedLookup) -> OwnerResult:
            context = self.store.context(conn, view.scope_id, tenant, epoch)
            settled = reconcile(
                conn,
                view.job_id,
                found.finding,
                lookup_id=invocation.command_id,
                lookup=charged,
                actual=found.actual,
                context=context,
                expected_attempt_id=held,
            )
            require_adopted(conn, view.root_ledger_id, self.budget_owners)
            after = self._after(conn, invocation, view)
            return self._result(
                invocation,
                after,
                settled,
                Progress(1, 1, "reconciliation lookup", None),
                (projection.job_ref(after), *request.basis_refs),
            )

        # The lookup's reservation is committed, so a refusal here is not pre-effect: the
        # command's outcome stays unknown instead of its key being released. The charge is its
        # own act: a finding that settles nothing any more is charged all the same; a charge
        # that cannot be written is kept as stranded and its reservation listed as unknown until
        # a later charge spends it.
        try:
            charged = self._charge(stranded)
            return self.store.act(tenant, lambda conn: settle(conn, charged))
        except (ExecutionRefusal, CommandRefusal) as refusal:
            raise OutcomeUnknown(f"the lookup ran, its settlement failed: {refusal}") from refusal

    def _charge(self, lookup: StrandedLookup) -> ChargedLookup:
        """Charge a lookup that ran. Ordinary lock contention is waited out for
        ``charge_patience`` seconds; any other failure to write is tried once more. A charge
        still not written (or whose commit was not acknowledged) is kept as stranded and raised;
        a kernel refusal is kept exactly as ``charge_stranded_lookups`` keeps it (``_refused``)
        and raised."""

        def charge(conn: Any) -> ChargedLookup:
            # Recording what ran needs no current control, so it asks for no witness.
            context = CurrentContext(
                CONTROL_UNAVAILABLE, lookup.scope_id, lookup.policy_epoch, lookup.tenant_id
            )
            return charge_lookup(conn, lookup.job_id, lookup.lookup_id, context)

        patience = time.monotonic() + self.charge_patience
        retried = False
        try:
            while True:
                try:
                    return self.store.act(lookup.tenant_id, charge)
                except CommandRefusal as refusal:  # nothing was written
                    if refusal.guard == LOCK_WAIT and time.monotonic() < patience:
                        time.sleep(CHARGE_PAUSE_SECONDS)
                    elif refusal.guard != LOCK_WAIT and not retried:
                        retried = True
                    else:
                        raise
        except ExecutionRefusal as refusal:
            self._refused(lookup, refusal)
            raise
        except (CommandRefusal, OutcomeUnknown):
            self._strand(lookup)
            raise

    def _strand(self, lookup: StrandedLookup) -> None:
        """Keep ``lookup`` stranded, behind every other stranded lookup (so one that keeps
        failing never starves the rest of a bounded pass)."""
        key = (lookup.job_id, lookup.lookup_id)
        with self._stranded_lock:
            self._stranded.pop(key, None)
            self._stranded[key] = lookup

    def _refused(self, lookup: StrandedLookup, refusal: ExecutionRefusal) -> bool:
        """Keep a lookup whose charge the kernel refused: ``reservation_missing`` means it was
        charged already (dropped, never charged twice; returns true); a transient refusal keeps
        it stranded; any other is permanent: recorded as unchargeable and no longer retried. The
        reservation is never released."""
        key = (lookup.job_id, lookup.lookup_id)
        if refusal.code == "reservation_missing":
            with self._stranded_lock:
                self._stranded.pop(key, None)
            return True
        if refusal.code in TRANSIENT_CHARGE_REFUSALS:
            self._strand(lookup)
            return False
        with self._stranded_lock:
            self._stranded.pop(key, None)
            self._unchargeable[key] = UnchargeableLookup(lookup, refusal.code)
        return False

    def charge_stranded_lookups(
        self,
        tenant_id: str | None = None,
        *,
        scopes: Collection[str] | None = None,
        limit: int | None = None,
        seconds: float | None = None,
    ) -> int:
        """Charge the stranded lookups (of ``tenant_id`` and ``scopes`` only, when given), each
        in its own act, oldest first; returns how many are no longer stranded. ``limit`` and
        ``seconds`` bound the pass: no charge is started after ``limit`` charges or once
        ``seconds`` have passed (a reconcile's pass is bounded; a mount's timer may pass none).
        A lookup whose reservation is already gone was charged (a lost acknowledgement): it is
        dropped, never charged twice. One refused for a permanent reason is recorded as
        unchargeable and no longer tried (``unchargeable_lookups``); one that still cannot be
        charged stays stranded. Never releases a reservation: a lookup that ran is spent
        whatever it found."""
        with self._stranded_lock:
            pending = [
                lookup for lookup in self._stranded.values()
                if (tenant_id is None or lookup.tenant_id == tenant_id)
                and (scopes is None or lookup.scope_id in scopes)
            ]  # fmt: skip
        ends = None if seconds is None else time.monotonic() + seconds
        done = 0
        for tried, lookup in enumerate(pending):
            if (limit is not None and tried >= limit) or (
                ends is not None and time.monotonic() >= ends
            ):
                break

            def charge(conn: Any, lookup: StrandedLookup = lookup) -> ChargedLookup:
                context = CurrentContext(
                    CONTROL_UNAVAILABLE, lookup.scope_id, lookup.policy_epoch, lookup.tenant_id
                )
                return charge_lookup(conn, lookup.job_id, lookup.lookup_id, context)

            try:
                self.store.act(lookup.tenant_id, charge)
            except ExecutionRefusal as refusal:
                done += self._refused(lookup, refusal)
                continue
            except (CommandRefusal, OutcomeUnknown):
                self._strand(lookup)  # kept; a lost acknowledgement is resolved by the next try
                continue
            with self._stranded_lock:
                self._stranded.pop((lookup.job_id, lookup.lookup_id), None)
            done += 1
        return done

    def stranded_lookups(self) -> tuple[StrandedLookup, ...]:
        """The lookups that ran and are not yet charged (process-local), oldest try first."""
        with self._stranded_lock:
            return tuple(self._stranded.values())

    def unchargeable_lookups(self) -> tuple[UnchargeableLookup, ...]:
        """The lookups that ran and whose charge the kernel refused for a permanent reason
        (process-local; their reservations stay unknown in the root, D-OPS02-11)."""
        with self._stranded_lock:
            return tuple(self._unchargeable.values())

    # --- budget decisions and origins ---------------------------------------------------------

    def budget_decision(self, invocation: Invocation) -> OwnerResult:
        """``arch_c12_5`` / ``c201_ui16_6``: record an appointed owner's budget decision."""
        return budget_decisions.decide(
            self.store, invocation, self.budget_owners, self.decision_evidence
        )

    def propose_rate_policy(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui10_3``: append one immutable rate-policy proposal."""
        if self.rate_references is None:
            raise CommandRefusal("dependency_unavailable", 503, "rate_references_unavailable")
        return propose(self.rate_proposals, self.rate_references, invocation)

    def circuit_action(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui10_4``: no circuit verb or transition is contracted (``origins``)."""
        request = decode_control_input(invocation.input)
        if self.origin_source is None:
            raise CommandRefusal("dependency_unavailable", 503, "origin_source_unavailable")
        grant = invocation.scope
        raise origins.refuse_circuit_action(
            self.origin_source, grant, self.store.visible(grant), request
        )

    def _rate_read(
        self, conn: Any, source: OriginSource, grant: GrantScope, identifier: str, now: datetime
    ) -> dict[str, Any]:
        """``c201_ui10_1``: one origin's rate state; its proposal action names the latest one."""
        record = origins.read_origin(source, grant, self.store.visible(grant), identifier)
        latest = self.rate_proposals.latest(grant, record.origin_ref)
        proposal = action(
            self.catalog,
            grant,
            "c201_ui10_3",
            None if self.rate_references is not None else "rate_references_unavailable",
            "origin owner",
            [] if latest is None else [latest.ref],
        )
        circuit = self._unsupported(
            grant, "c201_ui10_4", "circuit_transition_undeclared", "origin owner"
        )
        document = origins.rate_inspection(conn, record)
        return origins.rate_state(record, document, grant, now, [proposal, circuit])

    def _capacity_read(
        self,
        conn: Any,
        source: OriginSource,
        query: ListQuery,
    ) -> dict[str, Any]:
        """``c201_ui10_2``: the caller's origins and their stage capacity."""
        grant = query.grant
        found = {
            record.origin_ref.id: record
            for record in origins.list_origins(source, grant, self.store.visible(grant))
            if query.filter_ref in (None, record.origin_ref.id)
        }
        frame = self.cursors.frame(query, list(found))
        rows = [origins.rate_inspection(conn, found[i]) for i in frame.window]
        return serve(frame, rows, (), "RatePage")

    def _cost_read(self, conn: Any, policy: Ref, query: ListQuery) -> dict[str, Any]:
        """``c201_ui16_4``: one cost readout per root ledger the caller may see."""
        tenant, visible = query.grant.tenant_id, self.store.visible(query.grant)
        query = replace(query, limit=min(query.limit, cost_readouts.PAGE_MAX))
        frame, views = self._ledgers(conn, query)
        rows: list[dict[str, Any] | None] = []
        omissions: set[str] = set()
        for view in views:
            document, qualified = cost_readouts.readout(
                conn, view, tenant, visible, policy, database_now(conn)
            )
            omissions |= qualified | {LOOKUPS_UNJOURNALED}
            rows.append(document)
        return serve(frame, rows, sorted(omissions), "CostPage")

    def _ledgers(self, conn: Any, query: ListQuery) -> tuple[Frame, list[LedgerView]]:
        """The caller's root ledgers (``filter_ref``: one exact ledger) and one page of them."""
        tenant, visible = query.grant.tenant_id, self.store.visible(query.grant)
        ids = list_ledger_ids(conn, visible, tenant, ledger_id=query.filter_ref)
        frame = self.cursors.frame(query, ids)
        views = list_ledgers(
            conn, visible, tenant, after=frame.after, limit=len(frame.window),
            ledger_id=query.filter_ref,
        )  # fmt: skip
        return frame, views

    def _jobs(
        self,
        conn: Any,
        query: ListQuery,
        now: datetime,
        kind: str,
        *,
        ledger_id: str | None = None,
        cancellation_scope_id: str | None = None,
    ) -> dict[str, Any]:
        """One page of the caller's jobs of the selection, each inspected."""
        tenant, visible = query.grant.tenant_id, self.store.visible(query.grant)
        ids = list_job_ids(
            conn, visible, tenant, ledger_id=ledger_id, cancellation_scope_id=cancellation_scope_id
        )
        frame = self.cursors.frame(query, ids)
        views = list_jobs(
            conn, visible, tenant, after=frame.after, limit=len(frame.window),
            ledger_id=ledger_id, cancellation_scope_id=cancellation_scope_id,
        )  # fmt: skip
        attempts = read_attempts_of(conn, views)
        roots: dict[str, _Root] = {}
        found = []
        for view in views:
            if view.root_ledger_id not in roots:
                roots[view.root_ledger_id] = self._root(conn, query.grant, view)
            root = roots[view.root_ledger_id]
            found.append(self._inspection(query.grant, view, root, attempts[view.job_id], now))
        omissions = {code for _, codes in found for code in codes}
        return serve(frame, [document for document, _ in found], sorted(omissions), kind)

    def _history(
        self, query: ListQuery, entries: list[dict[str, Any]], kind: str, omissions: Sequence[str]
    ) -> dict[str, Any]:
        """One page of a journal; ``filter_ref`` keeps the entries whose evidence or after-ref
        names that identifier. The journal only grows, so the first page's frame is kept."""
        only = query.filter_ref
        kept = {
            entry["after_ref"]["id"]: entry
            for entry in entries
            if only in (None, *(r["id"] for r in (*entry["evidence_refs"], entry["after_ref"])))
        }
        frame = self.cursors.frame(query, list(kept), append_only=True)
        return serve(frame, [kept[i] for i in frame.window], omissions, kind)

    # --- work -------------------------------------------------------------------------------

    def assign_work(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui16_7``: append one coordination observation to a work item."""
        return assign(self.store, invocation)

    def _work_read(self, conn: Any, query: ListQuery) -> dict[str, Any]:
        """``c201_ui16_5``: the caller's work items, each re-resolved at its actual owners."""
        tenant, visible = query.grant.tenant_id, self.store.visible(query.grant)
        only = query.filter_ref
        frame = self.cursors.frame(query, work_items.list_ids(conn, tenant, visible, only=only))
        heads = work_items.list_heads(
            conn, tenant, visible, after=frame.after, only=only, limit=len(frame.window)
        )
        found = work_items.inspect(conn, heads, tenant, visible, database_now(conn))
        omissions: set[str] = set()
        for item in found:
            if isinstance(item, work_items.Withheld):
                omissions.add(item.omission)
            else:
                omissions |= item.omissions
        rows = [i.wire if isinstance(i, work_items.Inspection) else None for i in found]
        return serve(frame, rows, sorted(omissions), "WorkPage")

    def duty_work(
        self, grant: GrantScope, duty_ids: Sequence[str], per_duty: int
    ) -> dict[str, tuple[list[dict[str, Any]], frozenset[str]]]:
        """The caller's work inspections of each manual duty in ``duty_ids``, re-resolved now at
        their actual owners exactly as ``c201_ui16_5`` shows them (its frame and withholding),
        at most ``per_duty`` each, with each duty's omissions (``work_items_truncated`` past the
        bound). Read by the inherited-duty register (``e201_access_6``, ADR-212 §5)."""
        tenant, visible = grant.tenant_id, self.store.visible(grant)

        def read(conn: Any) -> dict[str, tuple[list[dict[str, Any]], frozenset[str]]]:
            heads, counts = work_items.duty_heads(conn, tenant, visible, duty_ids, per_duty)
            found = work_items.inspect(conn, heads, tenant, visible, database_now(conn))
            shown: dict[str, list[dict[str, Any]]] = {duty: [] for duty in duty_ids}
            omitted: dict[str, set[str]] = {duty: set() for duty in duty_ids}
            for head, item in zip(heads, found, strict=True):
                duty = head.manual_duty_id
                if isinstance(item, work_items.Withheld):
                    omitted[duty].add(item.omission)
                else:
                    shown[duty].append(item.wire)
                    omitted[duty] |= item.omissions
            for duty, count in counts.items():
                if count > per_duty:
                    omitted[duty].add("work_items_truncated")
            return {duty: (shown[duty], frozenset(omitted[duty])) for duty in duty_ids}

        return self.store.snapshot(tenant, read)

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], dict[str, Any] | None],
    ) -> dict[str, Any]:
        """One read for ``grant`` (already checked for ``operation_id``)."""
        if "\x00" in identifier or any("\x00" in value for value in query.values()):
            raise CommandRefusal("invalid_request", 400, "text_unrepresentable")  # no row holds it
        cursor, limit, only = query_parameters(query)
        produced = operation_id in FRAME_READS and self.provides(operation_id)
        if cursor is not None and operation_id not in CURSORED and not produced:
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        if only is not None and operation_id not in FILTERED and not produced:
            raise CommandRefusal("invalid_request", 400, "filter_ref_parameter")
        listing = ListQuery(operation_id, grant, identifier, only, cursor, limit)
        source, policy = self.origin_source, self.allocation_policy
        if operation_id == "c201_ui10_1":
            if source is None:
                raise CommandRefusal("dependency_unavailable", 503, "origin_rate_state_unavailable")
            return self.store.snapshot(
                grant.tenant_id,
                lambda c: self._rate_read(c, source, grant, identifier, database_now(c)),
            )
        if operation_id == "c201_ui10_2" and source is not None:
            return self.store.snapshot(
                grant.tenant_id,
                lambda c: self._capacity_read(c, source, listing),
            )
        if operation_id == "c201_ui16_4" and policy is not None:
            return self.store.snapshot(
                grant.tenant_id, lambda c: self._cost_read(c, policy, listing)
            )
        if operation_id in FRAME_OMISSIONS:
            frame = page([], None, [FRAME_OMISSIONS[operation_id]], grant, operation_id)
            return frame | {"completeness": "unknown"}
        if operation_id in WORK_READS:
            return self.store.snapshot(grant.tenant_id, lambda c: self._work_read(c, listing))
        read = self._job_read if operation_id in JOB_READS else self._budget_read
        # The rows' deadlines, leases and due times are the database clock's: so is this read's.
        return self.store.snapshot(
            grant.tenant_id, lambda c: read(c, listing, receipt, database_now(c))
        )

    def job_actions(
        self, grant: GrantScope, view: JobView, root: _Root, now: datetime
    ) -> list[dict[str, Any]]:
        """Each job command's availability under the caller's exact scoped permission, the job's
        own state first and then what its original root would refuse: a dispatch under an
        exhausted root, a dispatch or lookup under an unadopted one, a lookup the root admits not
        even past its counted limits (expired approval or wall time, the outstanding bound). A
        cancellation and a lookup past the counted limits are offered under an exhausted root
        (operator decision B70, ADR-128 §§1-2)."""
        ledger = root.view.ledger
        held = view.state == "reconciliation_hold"
        exhausted = "budget_exhausted" if ledger.state(now) == "exhausted" else None
        unadopted = None if root.adoption.adopted else "budget_unadopted"
        lookups = None if ledger.admits_past_limit(LOOKUP_CHARGE, now) else "budget_exhausted"
        retry = (
            "reconcile_first" if held
            else "not_retryable" if view.state not in CLAIMABLE_STATES
            else undispatchable(view, now)
            or ("worker_unavailable" if self.wake is None else exhausted or unadopted)
        )  # fmt: skip
        reconcile_block = (
            "not_held" if not held
            else "reconciler_unavailable" if view.kind not in self.reconcilers
            else unadopted or lookups
        )  # fmt: skip
        cancel_block = (
            "job_terminal" if view.state in TERMINAL_STATES
            else "already_cancelled" if view.cancellation.cancelled
            else None
        )  # fmt: skip
        actions = []
        for operation_id, block in (
            ("arch_c11_6", cancel_block),
            ("arch_c11_7", retry),
            ("arch_c11_8", reconcile_block),
        ):
            owner = "budget owner" if block in ROOT_BLOCKS else JOB_OWNER
            actions.append(action(self.catalog, grant, operation_id, block, owner))
        for refused_always in ("arch_c11_4", "arch_c11_5"):
            actions.append(
                self._unsupported(grant, refused_always, "g4_transition_unapproved", JOB_OWNER)
            )
        return sorted(actions, key=lambda a: str(a["operation_id"]))

    def _unsupported(
        self, grant: GrantScope, operation_id: str, reason: str, owner: str
    ) -> dict[str, Any]:
        shown = action(self.catalog, grant, operation_id, None, owner)
        if shown["state"] == "available":
            shown |= {"state": "unsupported", "reason_code": reason}
        return shown

    def budget_actions(
        self, conn: Any, grant: GrantScope, view: LedgerView, now: datetime
    ) -> list[dict[str, Any]]:
        """Each decision command's availability; its prerequisite is the latest decision, whose
        version is the ``expected_revision`` to name (no prerequisite: ``none``)."""
        ledger_id = view.ledger.ledger_id
        adoption = budget_adoption(conn, ledger_id, self.budget_owners)
        member = is_member(conn, grant.principal_id, grant.tenant_id)
        block = budget_decisions.blocked(
            grant, view, adoption, self.budget_owners, self.decision_evidence, now, member=member
        )
        latest = budget_decisions.decision_ref(ledger_id, adoption)
        return [
            action(self.catalog, grant, operation, block, "budget owner",
                   [] if latest is None else [latest])
            for operation in BUDGET_COMMANDS
        ]  # fmt: skip

    def _root(self, conn: Any, grant: GrantScope, view: JobView) -> _Root:
        ledger = read_ledger(conn, view.root_ledger_id, self.store.visible(grant), grant.tenant_id)
        if ledger is None:  # a job's root is in its own scope and tenant; never hidden alone
            raise CommandRefusal("current_authority_unknown", 503, "job_root_unreadable")
        return _Root(ledger, budget_adoption(conn, view.root_ledger_id, self.budget_owners))

    def _inspection(
        self,
        grant: GrantScope,
        view: JobView,
        root: _Root,
        documents: Sequence[JournalEntry],
        now: datetime,
    ) -> tuple[dict[str, Any], list[str]]:
        """The job's inspection and what it leaves out."""
        return projection.job_inspection(
            view, documents, root.view, self.job_actions(grant, view, root, now), now
        ), projection.inspection_omissions(documents)

    def _job_read(
        self,
        conn: Any,
        query: ListQuery,
        receipt: Callable[[str], dict[str, Any] | None],
        now: datetime,
    ) -> dict[str, Any]:
        operation_id, grant = query.operation_id, query.grant
        if operation_id == "arch_c11_1":
            return self._jobs(conn, query, now, "JobPage", ledger_id=query.filter_ref)
        visible = self.store.visible(grant)
        view = read_job(conn, query.resource_id, visible, grant.tenant_id)
        if view is None:
            raise CommandRefusal("absent", 404, "job_absent")
        if operation_id == "arch_c11_2":
            root = self._root(conn, grant, view)
            documents = read_attempts(conn, view)
            document, omissions = self._inspection(grant, view, root, documents, now)
            return {
                "state": projection.resource_state(
                    projection.job_ref(view),
                    projection.job_etag(view),
                    view.state,
                    grant,
                    now,
                    self.job_actions(grant, view, root, now),
                    projection.job_links(view),
                    omissions,
                ),
                "document": document,
            }
        if operation_id == "arch_c11_3":
            ledger = self._root(conn, grant, view).view
            entries = projection.history(read_journal(conn, view), _actor(receipt), grant, ledger)
            return self._history(query, entries, "JobHistory", ())
        if operation_id == "arch_c11_9":
            # Attempts are only appended (an outcome supersedes its claim in place).
            bodies = {
                str(body["attempt_id"]): body
                for body in projection.latest_attempts(read_attempts(conn, view))
            }
            frame = self.cursors.frame(query, list(bodies), append_only=True)
            return serve(frame, [bodies[i] for i in frame.window], (), "AttemptPage")
        # arch_c11_10: every job sharing the job's cancellation scope, with its effect.
        return self._jobs(
            conn, query, now, "EffectPage", cancellation_scope_id=view.cancellation_scope_id
        )

    def _budget_read(
        self,
        conn: Any,
        query: ListQuery,
        receipt: Callable[[str], dict[str, Any] | None],
        now: datetime,
    ) -> dict[str, Any]:
        operation_id, grant = query.operation_id, query.grant
        if operation_id in ("arch_c12_1", "c201_ui16_1"):
            frame, views = self._ledgers(conn, query)
            return serve(frame, [projection.budget_ledger(v) for v in views], (), "BudgetPage")
        view = read_ledger(conn, query.resource_id, self.store.visible(grant), grant.tenant_id)
        if view is None:
            raise CommandRefusal("absent", 404, "budget_root_absent")
        if operation_id in ("arch_c12_2", "c201_ui16_2"):
            ref = projection.ledger_ref(view)
            return {
                "state": projection.resource_state(
                    ref,
                    ref.digest or "",
                    view.ledger.certainty,
                    grant,
                    now,
                    self.budget_actions(conn, grant, view, now),
                    projection.ledger_links(view),
                ),
                "document": projection.budget_ledger(view),
            }
        if operation_id in ("arch_c12_3", "c201_ui16_3"):
            entries = projection.history(
                read_ledger_journal(conn, view), _actor(receipt), grant, view
            )
            return self._history(query, entries, "BudgetHistory", (LOOKUPS_UNJOURNALED,))
        # arch_c12_4: the current ledger; earlier snapshots are not retained (the row is
        # updated in place and its history is the journal, arch_c12_3).
        return page([projection.budget_ledger(view)], None, [SNAPSHOTS_UNRETAINED], grant,
                    "LedgerPage")  # fmt: skip


def undispatchable(view: JobView, now: datetime) -> str | None:
    """Why the scheduler would not claim the queued job at ``now`` (``None``: its own row lets
    it): the deadline has passed, no attempt is left, or it is not due yet."""
    if view.deadline <= now:
        return "deadline_passed"
    if view.attempts >= view.max_attempts:
        return "attempts_exhausted"
    due = view.next_attempt_at
    return None if due is None or due <= now else "not_due"


def _looked_up(reconciler: Reconciler, view: JobView) -> Lookup:
    """The effect owner's answer; a lookup that failed in any way, or answered anything but a
    closed finding, has no answer: charged and still held, never a free repeat."""
    try:
        found = reconciler.lookup(view)
    except Exception:
        return Lookup("unknown", None)
    if type(found) is not Lookup or found.finding not in FINDINGS:
        return Lookup("unknown", None)
    return found


def projection_progress(view: JobView) -> Progress:
    return Progress(view.attempts, view.max_attempts, "attempt", None)


def _actor(
    receipt: Callable[[str], dict[str, Any] | None],
) -> Callable[[str], tuple[str, str] | None]:
    """A cancellation's actor: ``you`` and the receipt's operation when the authority is the
    reader's own retained command; otherwise unnamed."""

    def own(command_id: str) -> tuple[str, str] | None:
        found = receipt(command_id)
        return None if found is None else ("you", str(found["operation_id"]))

    return own


def read_jobs(
    service: CommandService,
    owner: JobsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one job, budget, capacity or work read for the signed-in principal under current
    authority (the same path for the browser and an API client)."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, JOBS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "jobs_owner_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> dict[str, Any] | None:
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        return entry.operation.wire()

    return owner.read(operation_id, grant, identifier, query, receipt)
