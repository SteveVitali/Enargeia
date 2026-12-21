"""The job owner's database seam: consistent snapshot reads and kernel acts.

``JobStore`` opens a fresh connection for each read or act (``connect``), so a request never
reuses another request's transaction. A read runs in one ``REPEATABLE READ, READ ONLY``
transaction and is rolled back; an act runs at ``READ COMMITTED`` (the kernel's rechecks under
its row locks assume it, ADR-120) and commits. Every positive kernel operation gets a
``CurrentContext`` whose witness is bound to the act's own connection and the job's control
scope (``witness(conn, scope_id)``, for example OPS01's ``ReleaseGate``) and whose policy epoch
is the scope's stored epoch at the start of the act; the kernel rechecks both under its locks.
Each transaction carries the caller's server-derived tenant (from the authenticated grant, never
the request body) as the transaction-local ``app.tenant_id`` the J1 document policies read.

Failures: a database error before the commit is a typed 503 (nothing was written); a receipt the
shared protocol could not represent is refused before the commit (422 ``receipt_unrepresentable``,
nothing was written); a failed commit acknowledgement is ``OutcomeUnknown`` (not a
``CommandRefusal``), so the shared protocol keeps the command's outcome unknown instead of
releasing its key (ADR-104 §10).
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.control import CONTROL_UNAVAILABLE, CurrentControl
from engine.execution import (
    CurrentContext,
    ExecutionRefusal,
    root_budget_state,
    stored_policy_epoch,
)

from ..commands import CommandRefusal, OwnerResult, require_owner_result
from ..registration import GrantScope

Connection = Any
Connect = Callable[[], Connection]
Witness = Callable[[Connection, str], CurrentControl]
Visible = Callable[[GrantScope], frozenset[str]]
_SNAPSHOT: Final = b"SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
_ACT: Final = b"SET TRANSACTION ISOLATION LEVEL READ COMMITTED"
# A row lock that is not granted within this bound refuses instead of waiting.
_LOCK_TIMEOUT: Final = b"SET lock_timeout = '2s'"
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, true)"
# The guard of an act refused because a row lock was not granted in time or the server broke a
# deadlock: ordinary contention, nothing was written and the same act may succeed later.
LOCK_WAIT: Final = "jobs_lock_wait"
_CONTENTION: Final = (
    psycopg.errors.LockNotAvailable,
    psycopg.errors.DeadlockDetected,
    psycopg.errors.SerializationFailure,
)


# Kernel refusal -> the closed Problem (code, status) of a command (prose section 4): a state the
# caller can see and resolve is 409, a contract the act cannot meet 422, a bounded budget 429, a
# missing or hidden row 404, a changed policy epoch 412 and a request value 400. A refusal that
# says the stored rows or the kernel caller (this owner) are not what the kernel needs is not the
# client's to resolve: 503, current authority unknown. Every code the kernel raises is listed
# (tests/engine/workbench/jobs/test_refusal_statuses.py); an unlisted one is 503 too.
_UNKNOWN: Final = ("current_authority_unknown", 503)
_CONFLICT: Final = ("conflict", 409)
_SEMANTICS: Final = ("invalid_semantics", 422)
_BUDGET: Final = ("budget_exhausted", 429)
_ABSENT: Final = ("absent", 404)
_REFUSALS: Final[Mapping[str, tuple[str, int]]] = {
    # current control, clock and policy epoch
    "control_unavailable": _UNKNOWN,
    "clock_unavailable": _UNKNOWN,
    "policy_epoch_changed": ("stale_version", 412),
    # missing or hidden rows (another scope's or tenant's are answered as missing)
    "job_missing": _ABSENT,
    "cancellation_missing": _ABSENT,
    "budget_root_absent": _ABSENT,
    "budget_root_scope": _ABSENT,
    # the job's, lease's or root's current state refuses the act
    "invalid_transition": _CONFLICT,
    "not_claimable": _CONFLICT,
    "not_claimed": _CONFLICT,
    "not_due": _CONFLICT,
    # the job's deadline, or (from the effect and root-claim guards, never one of this owner's
    # acts) its approval's expiry: one shared kernel code, kept 409 here (ADR-128 §5)
    "deadline": _CONFLICT,
    "stale_fence": _CONFLICT,
    "attempt_changed": _CONFLICT,
    "attempt_exists": _CONFLICT,
    "reservation_missing": _CONFLICT,
    "reservation_absent": _CONFLICT,
    "reservation_exists": _CONFLICT,
    "lease_held": _CONFLICT,
    "lease_expired": _CONFLICT,
    "lease_unexpired": _CONFLICT,
    "cancelled": _CONFLICT,
    "cancellation_exists": _CONFLICT,
    "cancellation_mismatch": _CONFLICT,
    "ledger_exists": _CONFLICT,
    "effect_conflict": _CONFLICT,
    "effect_mismatch": _CONFLICT,
    "accepted_never_rebound": _CONFLICT,
    "revalidation_required": _CONFLICT,
    "decision_identity_used": _CONFLICT,
    "budget_unadopted": _CONFLICT,
    # the root's bounded budget
    "budget_exhausted": _BUDGET,
    "budget_expired": _BUDGET,
    "reconciliation_exhausted": _BUDGET,
    # a contract the act cannot meet (no paid use is authorized; a plan the kernel refuses)
    "cash_unset": _SEMANTICS,
    "cash_unbounded": _SEMANTICS,
    "cash_cap_unset": _SEMANTICS,
    "plan_rejected": _SEMANTICS,
    "child_mismatch": _SEMANTICS,
    # a request value out of bounds
    "invalid_identifier": ("invalid_request", 400),
    # what the owner passed or what the rows hold is not what the kernel needs
    "invalid_budget": _UNKNOWN,
    # a tenantless plan is the owner's own (no request names a tenant; ADR-128 §5)
    "tenant_required": _UNKNOWN,
    "invalid_outcome": _UNKNOWN,
    "invalid_time": _UNKNOWN,
    "invalid_job": _UNKNOWN,
    "invalid_lease": _UNKNOWN,
    "invalid_attempt": _UNKNOWN,
    "invalid_claim": _UNKNOWN,
    "invalid_context": _UNKNOWN,
    "budget_inconsistent": _UNKNOWN,
    "budget_root_job": _UNKNOWN,
    "uncatalogued": _UNKNOWN,
    "transaction_required": _UNKNOWN,
    "attempt_missing": _UNKNOWN,
    "lease_missing": _UNKNOWN,
    "projection_missing": _UNKNOWN,
}


def refused(refusal: ExecutionRefusal) -> CommandRefusal:
    """The closed Problem of a kernel refusal (an unlisted code: 503, never a guessed 409)."""
    code, status = _REFUSALS.get(refusal.code, _UNKNOWN)
    return CommandRefusal(code, status, refusal.code)


def require_root(conn: Any, ledger_id: str, context: CurrentContext) -> None:
    """Refuse unless current control holds and the original root is admitted, answered by the
    kernel inside the caller's transaction (its control-scope lock is kept until the commit)."""
    state = root_budget_state(conn, ledger_id, context)
    if state is None:
        raise CommandRefusal("current_authority_unknown", 503, "control_unavailable")
    if state == "exhausted":
        raise CommandRefusal("budget_exhausted", 429, "budget_exhausted")
    if state != "admitted":
        raise CommandRefusal("conflict", 409, "budget_root_differs")


def require_control(conn: Any, ledger_id: str, context: CurrentContext) -> None:
    """Refuse unless the kernel answers under current control of the context's scope (any other
    answer about ``ledger_id`` will do: a root of another scope is simply not this scope's)."""
    if root_budget_state(conn, ledger_id, context) is None:
        raise CommandRefusal("current_authority_unknown", 503, "control_unavailable")


def require_current_records(conn: Any, storage_ids: tuple[str, ...], guard: str) -> None:
    """Refuse (409 ``guard``) unless the use evaluation and retention disposition a new document
    cites are still current: no later revision of the record, no ``supersedes`` or ``corrects``
    edge onto it, no knowledge closure of it and no other head of its object.

    Each cited row is locked (in the caller's order, the one its document's foreign keys take)
    and then read again, so a closure or an edge naming it, whose foreign key needs that row,
    waits for the commit. A later revision of the record or another head of its object has no row
    of this one to wait on: only its writer's own control-scope lock keeps it out. An evaluation
    made under another identity without an edge names nothing here and is not found."""
    for storage_id in storage_ids:
        conn.execute(
            b"SELECT 1 FROM g2_contract.validated_record WHERE storage_id = %s FOR UPDATE",
            (storage_id,),
        )
        row = conn.execute(
            b"SELECT NOT EXISTS (SELECT 1 FROM g2_contract.validated_record l"
            b"  WHERE l.record_type = v.record_type"
            b"  AND l.tenant_id IS NOT DISTINCT FROM v.tenant_id AND l.object_id = v.object_id"
            b"  AND l.version_key = v.version_key AND l.storage_revision > v.storage_revision)"
            b" AND NOT EXISTS (SELECT 1 FROM g2_contract.record_edge e"
            b"  WHERE e.parent_storage_id = v.storage_id AND e.role IN ('supersedes', 'corrects'))"
            b" AND NOT EXISTS (SELECT 1 FROM g2_contract.knowledge_closure k"
            b"  WHERE k.prior_storage_id = v.storage_id)"
            b" AND NOT EXISTS (SELECT 1 FROM g2_contract.semantic_head h"
            b"  WHERE h.scope_id = v.scope_id AND h.record_type = v.record_type"
            b"  AND h.object_id = v.object_id AND h.storage_id <> v.storage_id)"
            b" FROM g2_contract.validated_record v WHERE v.storage_id = %s",
            (storage_id,),
        ).fetchone()
        if row is None or row[0] is not True:
            raise CommandRefusal("conflict", 409, guard)


def _represented[T](result: T) -> T:
    """A receipt, once the shared protocol can represent every field of it: checked before the
    commit, so an act it could not show is refused and not merely unknown."""
    if isinstance(result, OwnerResult):
        try:
            require_owner_result(result)
        except CommandRefusal:
            raise CommandRefusal("invalid_semantics", 422, "receipt_unrepresentable") from None
    return result


class OutcomeUnknown(RuntimeError):
    """The act's commit was sent and its acknowledgement lost: the effect may have happened."""


class JobStore:
    """Fresh-connection reads and acts over the installed job rows (module docstring)."""

    def __init__(
        self,
        connect: Connect,
        witness: Witness,
        visible: Visible,
        on_fault: Callable[[Exception], None] | None = None,
    ) -> None:
        # Told of a witness that could not be built (read as unavailable control), inside the act
        # and under its locks: a mount connects a report that never blocks; the default drops it.
        self._on_fault = on_fault or (lambda fault: None)
        self._connect = connect
        self._witness = witness
        self._visible = visible

    def visible(self, grant: GrantScope) -> frozenset[str]:
        """The control scopes whose jobs and ledgers ``grant`` may see."""
        return self._visible(grant)

    def _open(self) -> Connection:
        try:
            return self._connect()
        except psycopg.Error:
            raise CommandRefusal("current_authority_unknown", 503, "jobs_database") from None

    def snapshot[T](self, tenant_id: str, read: Callable[[Connection], T]) -> T:
        """``read(conn)`` in one read-only snapshot transaction of ``tenant_id`` (rolled back)."""
        conn = self._open()
        try:
            conn.execute(_SNAPSHOT)
            conn.execute(_TENANT, (tenant_id,))
            result = read(conn)
            conn.rollback()
            return result
        except psycopg.Error:
            raise CommandRefusal("current_authority_unknown", 503, "jobs_database") from None
        finally:
            conn.close()

    def act[T](self, tenant_id: str, act: Callable[[Connection], T]) -> T:
        """``act(conn)`` in one READ COMMITTED transaction of ``tenant_id``, committed on
        success; a refusal (an unrepresentable receipt's too) or a database error before the
        commit rolls back (nothing written)."""
        conn = self._open()
        try:
            try:
                conn.execute(_LOCK_TIMEOUT)
                conn.commit()
                conn.execute(_ACT)
                conn.execute(_TENANT, (tenant_id,))
                result = _represented(act(conn))
            except (ExecutionRefusal, CommandRefusal):
                with contextlib.suppress(psycopg.Error):  # the refusal stands on a dead connection
                    conn.rollback()
                raise
            except psycopg.Error as error:
                with contextlib.suppress(psycopg.Error):
                    conn.rollback()
                guard = LOCK_WAIT if isinstance(error, _CONTENTION) else "jobs_database"
                raise CommandRefusal("current_authority_unknown", 503, guard) from None
            try:
                conn.commit()
            except psycopg.Error as lost:
                raise OutcomeUnknown("the commit acknowledgement was lost") from lost
            return result
        finally:
            conn.close()

    def context(
        self, conn: Connection, scope_id: str, tenant_id: str, epoch: int | None = None
    ) -> CurrentContext:
        """The caller's context for one scope: its bound witness and the stored policy epoch
        (or the ``epoch`` an earlier step of the same command acted under). A witness that cannot
        be built is unavailable control, as the worker reads it: only acts that need none go on."""
        epoch = stored_policy_epoch(conn, scope_id) if epoch is None else epoch
        if epoch is None:
            raise CommandRefusal("current_authority_unknown", 503, "control_scope_absent")
        try:
            control = self._witness(conn, scope_id)
        except psycopg.Error:
            raise  # the act's transaction is unusable
        except Exception as fault:
            with contextlib.suppress(Exception):
                self._on_fault(fault)
            control = CONTROL_UNAVAILABLE
        return CurrentContext(control, scope_id, epoch, tenant_id)


def database_now(conn: Connection) -> datetime:
    """The database clock, the one clock of job and work rows."""
    row = conn.execute(b"SELECT clock_timestamp()").fetchone()
    value: datetime = row[0]
    return value
