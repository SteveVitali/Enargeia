"""``JobWorker``: the one scheduler, dispatching one scope's and tenant's due jobs via the kernel.

One tick (``run_once``), each step on the worker's own connection and in its own transaction:

1. **Reclaim** every expired running claim of the scope and tenant (``reclaim``: the fence
   increments first, the attempt's reservation stays whole as unknown and the job holds for
   reconciliation; a crashed or stalled holder is never assumed to have done nothing).
2. **Dispatch** due jobs whose kind has an installed handler, earliest first: refuse unless the
   job's root ledger is adopted by an appointed budget owner (``require_adopted``), then
   ``claim`` (fence + 1 and the attempt's worst-case usage reserved in the original root ledger,
   durably, before any external work) and commit; run the handler, which renews the claim through
   its ``heartbeat`` (compare-and-set, never past the deadline; it raises once the claim is lost);
   then record the outcome with ``finish``, or ``complete_cancellation`` when the scope was
   cancelled meanwhile. A handler that raises (a failure, or a heartbeat refused after a
   cancellation or reclaim) leaves the effect unknown (``handoff_unknown``): never a guessed
   no-effect. A cancelled job records it as its stopped attempt (a reconciliation hold); after a
   reclaim the kernel refuses the stale fence and nothing is recorded: the reclaim already holds
   the job.

``run`` repeats ticks until ``stop`` is set, waiting ``idle_seconds`` between idle ticks; ``wake``
cuts that wait short. Wake-ups coalesce (one pending wake-up is one tick) and none is lost: a
tick reads the due jobs from the database every time. Positive operations need the witness the
worker binds to its connection and scope; with the shipped ``CONTROL_UNAVAILABLE`` nothing is
claimed. A witness that cannot be built or that fails is unavailable control, never a stopped
worker: nothing is claimed and no success is recorded under it, while expired claims are still
taken back (that needs no current control). ``run`` outlives any failed tick and reports it
through ``on_fault``. Nothing here grants, creates or alters a database object (ADR-125).
"""

from __future__ import annotations

import contextlib
import secrets
import threading
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.control import CONTROL_UNAVAILABLE, CurrentControl
from engine.execution import (
    Appointment,
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobView,
    abandoned_cancellations,
    appointments,
    claim,
    complete_cancellation,
    due_jobs,
    expired_claims,
    finish,
    read_attempts,
    read_job,
    reclaim,
    renew,
    require_adopted,
    stored_policy_epoch,
)

from .handlers import JobHandler

Connection = Any
LEASE_SECONDS: Final = 60
BATCH: Final = 10
# The kernel rechecks under its row locks assume READ COMMITTED (ADR-120).
_READ_COMMITTED: Final = (
    b"SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL READ COMMITTED"
)


@dataclass(frozen=True, slots=True)
class Dispatch:
    """One dispatched attempt: its job, attempt, fence and the state the kernel recorded
    (``None`` when the claim was lost before the outcome could be recorded)."""

    job_id: str
    attempt_id: str
    fence: int
    state: str | None


@dataclass(frozen=True, slots=True)
class Tick:
    """What one tick did: jobs reclaimed, attempts dispatched and candidates skipped (with the
    kernel's or the adoption check's refusal code)."""

    reclaimed: tuple[str, ...]
    dispatched: tuple[Dispatch, ...]
    skipped: tuple[tuple[str, str], ...]


class JobWorker:
    """The one scheduler for one scope and tenant (module docstring)."""

    def __init__(
        self,
        connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl],
        scope_id: str,
        tenant_id: str,
        handlers: Mapping[str, JobHandler],
        *,
        budget_owners: Collection[Appointment] = (),
        lease_seconds: int = LEASE_SECONDS,
        new_attempt_id: Callable[[], str] = lambda: f"attempt-{secrets.token_hex(8)}",
        on_fault: Callable[[Exception], None] = lambda fault: None,
    ) -> None:
        self._connect = connect
        self._witness = witness
        self.scope_id = scope_id
        self.tenant_id = tenant_id
        self.handlers = dict(handlers)
        self.budget_owners = budget_owners
        self.lease_seconds = lease_seconds
        self._new_attempt_id = new_attempt_id
        # Told of each failed tick and unusable witness (the deployment's own reporting).
        self._on_fault = on_fault
        self._wakeup = threading.Event()

    @property
    def budget_owners(self) -> frozenset[Appointment]:
        """The appointed budget owners, each for one tenant: a human appointment (H104), never
        inferred."""
        return self._budget_owners

    @budget_owners.setter
    def budget_owners(self, owners: Collection[Appointment]) -> None:
        self._budget_owners = appointments(owners)  # a bare principal set is refused

    def wake(self) -> None:
        """Ask for a tick now (coalesced with any wake-up not yet consumed)."""
        self._wakeup.set()

    def run(self, stop: threading.Event, *, idle_seconds: float = 1.0) -> None:
        """Tick until ``stop`` is set; an idle tick waits ``idle_seconds`` or for a wake-up."""
        while not stop.is_set():
            try:
                tick = self.run_once()
            except Exception as fault:  # a lost connection or any other fault: a fresh tick
                self._report(fault)
                tick = Tick((), (), ())
            if not (tick.reclaimed or tick.dispatched):
                self._wakeup.wait(idle_seconds)
            self._wakeup.clear()

    def _report(self, fault: Exception) -> None:
        with contextlib.suppress(Exception):  # reporting never stops the worker either
            self._on_fault(fault)

    def _context(self, conn: Connection) -> CurrentContext | None:
        epoch = stored_policy_epoch(conn, self.scope_id)
        if epoch is None:
            return None
        try:
            control = self._witness(conn, self.scope_id)
        except psycopg.Error:
            raise  # the connection or its transaction is unusable: the tick ends
        except Exception as fault:
            self._report(fault)
            control = CONTROL_UNAVAILABLE
        return CurrentContext(control, self.scope_id, epoch, self.tenant_id)

    def run_once(self) -> Tick:
        """One tick (module docstring)."""
        conn = self._connect()
        try:
            # The worker's tenant for every transaction of this connection (the J1 document
            # policies read it); it acts for exactly this scope and tenant.
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (self.tenant_id,))
            conn.execute(_READ_COMMITTED)
            conn.commit()
            reclaimed = [*self._reclaim(conn), *self._settle_abandoned(conn)]
            dispatched, skipped = self._dispatch(conn)
            return Tick(tuple(reclaimed), tuple(dispatched), tuple(skipped))
        finally:
            conn.close()

    def _reclaim(self, conn: Connection) -> list[str]:
        done: list[str] = []
        expired = expired_claims(conn, self.scope_id, self.tenant_id)
        conn.rollback()
        for job_id in expired:
            context = self._context(conn)
            if context is None:
                conn.rollback()
                break
            try:
                reclaim(conn, job_id, context)
                conn.commit()
                done.append(job_id)
            except ExecutionRefusal:
                conn.rollback()
        return done

    def _settle_abandoned(self, conn: Connection) -> list[str]:
        """Record the stopped attempt of every cancelled job whose holder is gone as unknown."""
        done: list[str] = []
        found = abandoned_cancellations(conn, self.scope_id, self.tenant_id)
        conn.rollback()
        for job_id in found:
            context = self._context(conn)
            view = read_job(conn, job_id, (self.scope_id,), self.tenant_id)
            claims = [] if view is None else read_attempts(conn, view)
            if context is None or not claims:
                conn.rollback()
                continue
            last = claims[-1].body
            unknown = AttemptOutcome(last["attempt_id"], "handoff_unknown", "unknown_effect", None)
            try:
                complete_cancellation(conn, job_id, last["fence"], unknown, context)
                conn.commit()
                done.append(job_id)
            except ExecutionRefusal:
                conn.rollback()
        return done

    def _dispatch(self, conn: Connection) -> tuple[list[Dispatch], list[tuple[str, str]]]:
        dispatched: list[Dispatch] = []
        skipped: list[tuple[str, str]] = []
        due = due_jobs(conn, self.scope_id, self.tenant_id, self.handlers)
        conn.rollback()
        for job_id in due:
            if len(dispatched) == BATCH:
                break
            context = self._context(conn)
            view = read_job(conn, job_id, (self.scope_id,), self.tenant_id)
            if context is None or view is None:
                conn.rollback()
                skipped.append((job_id, "job_unreadable"))
                continue
            handler = self.handlers[view.kind]
            attempt_id = self._new_attempt_id()
            try:
                with conn.transaction():
                    claimed = claim(
                        conn,
                        job_id,
                        attempt_id,
                        handler.reservation(view),
                        context,
                        lease_seconds=self.lease_seconds,
                    )
                    # Under the claim's locks: a decision committed while waiting counts.
                    require_adopted(conn, view.root_ledger_id, self.budget_owners)
                conn.commit()
            except ExecutionRefusal as refusal:
                conn.rollback()
                skipped.append((job_id, refusal.code))
                continue
            except psycopg.Error:
                raise  # the tick ends; the next one reconnects
            except Exception as fault:  # a faulty handler or witness never stops the other jobs
                # Before the report, no lock the witness took may still be held: roll back, and
                # if the rollback fails, close the connection (the server ends its transaction)
                # and end the tick with the rollback's own error after reporting.
                try:
                    conn.rollback()
                except BaseException:
                    with contextlib.suppress(Exception):
                        conn.close()
                    raise
                finally:
                    self._report(fault)
                skipped.append((job_id, "handler_failed"))
                continue
            state = self._attempt(conn, handler, view, claimed, context)
            dispatched.append(Dispatch(job_id, attempt_id, claimed.fence, state))
        return dispatched, skipped

    def _attempt(
        self,
        conn: Connection,
        handler: JobHandler,
        view: JobView,
        claimed: Claim,
        context: CurrentContext,
    ) -> str | None:
        def heartbeat() -> datetime:
            try:
                until = renew(
                    conn, claimed.job_id, claimed.fence, context, lease_seconds=self.lease_seconds
                )
                conn.commit()
                return until
            except ExecutionRefusal:
                conn.rollback()
                raise

        try:
            outcome = handler.run(view, claimed, heartbeat)
            if not isinstance(outcome, AttemptOutcome):
                raise TypeError("a handler returns an AttemptOutcome")
        except Exception:
            # A lost claim (a reclaim, a cancellation's revocation), a database failure or a
            # handler failure: the effect is unknown, never a guessed no-effect. A cancelled
            # scope records it as the stopped attempt; a reclaimed claim refuses it.
            _rollback(conn)
            outcome = AttemptOutcome(claimed.attempt_id, "handoff_unknown", "unknown_effect", None)
        return self._record(conn, view, claimed, outcome, context)

    def _record(
        self,
        conn: Connection,
        view: JobView,
        claimed: Claim,
        outcome: AttemptOutcome,
        context: CurrentContext,
    ) -> str | None:
        try:
            try:
                state = finish(conn, view.job_id, claimed.fence, outcome, context)
            except ExecutionRefusal:  # a cancellation revoked the claim, at any moment
                conn.rollback()
                state = complete_cancellation(conn, view.job_id, claimed.fence, outcome, context)
            conn.commit()
            return state
        except (ExecutionRefusal, psycopg.Error):
            _rollback(conn)
            return None
        except Exception as fault:  # nothing recorded: the expired claim is held as unknown
            self._report(fault)
            _rollback(conn)
            return None


def _rollback(conn: Connection) -> None:
    """Roll back, tolerating a connection the failure already closed."""
    with contextlib.suppress(psycopg.Error):
        conn.rollback()
