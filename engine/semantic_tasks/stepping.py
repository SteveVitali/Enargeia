"""The kernel bridge of semantic task attempts: each attempt is a job of the one durable-execution
kernel, charged to the task's original budget root (07 §6.3; G4; AC2).

* ``KernelTasks.register`` admits an attempt with ``register_job`` as a **child of the job that
  owns the task's budget root ledger**: it shares that root ledger, its approved limits and its
  cancellation scope and is charged one ``child_jobs`` unit there, so a retry or a challenger
  never opens a new root. The effect key is the root ledger, the task and its attempt ordinal
  (an admission repeated after a lost answer is the same job); every attempt of one task uses
  the task's one lease key (one active writer), scoped by the root ledger too, so a restarted
  in-process store reusing a task id under another root never shares a lease (ADR-243 §8).
  ``root_state`` answers the root read-only (``root_budget_state``) before the packet is read.
  The G4 kind is ``normalize`` (G4's closed list has no semantic kind: ADR-242 §6,
  D-SEM03B-5) with the payload ``semantic-task:<realm>/<tenant>/<task>``, composed with other
  owners' handlers by exact payload prefix (``PayloadHandlers``).
  ``job_state`` reads the state the kernel recorded for an attempt's job, read-only: the task
  store records a staged result and draft only once it is ``succeeded`` (ADR-244 §1), and follows
  a job the kernel ended before any claim (ADR-245 §1). ``root_closed`` reads, read-only, whether
  the root still admits a child (its cancellation scope and its job's state), so a ``retry_wait``
  task under a closed root offers no retry (ADR-245 §1).
* ``SemanticTaskHandler`` is the ``JobHandler`` the one scheduler runs: its reservation is the
  attempt's worst case frozen at admission (one attempt plus what remains of the task's profile,
  cash included); ``run`` runs the attempt and reports its actual usage. The broker renews the
  claim through the worker's own ``heartbeat`` before every step (never a second lease path): a
  refused renewal (``ExecutionRefusal``: expired, reclaimed, or the root's cancellation scope
  cancelled) is ``LeaseLost`` and stops the attempt as unknown. An attempt whose outcome, charge
  or usage is unknown raises, so the scheduler records an unknown effect and the reservation stays
  held (never a timeout-as-zero-cost); the task store holds it too (``reconciliation_hold``, no
  result or draft). Nothing else is guessed. Only payloads of this owner reach the handler when
  it is installed through ``PayloadHandlers`` under ``PAYLOAD_PREFIX``.

Nothing here grants, schedules or mounts anything (F-018, D-OPS02-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from engine.control import CurrentControl
from engine.execution import (
    TERMINAL_STATES,
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobPlan,
    JobView,
    RecordAuthority,
    Usage,
    read_job,
    read_ledger,
    register_job,
    root_budget_state,
    scoped_ref,
    stored_policy_epoch,
)

from .records import AttemptAdmission, LeaseLost, RefusalKind, TaskRefusal
from .tasks import SemanticTasks
from .vocabulary import INVOCATION_SCHEMA_URI, JOB_KIND, PAYLOAD_PREFIX

ATTEMPT_WINDOW: Final = timedelta(hours=6)
Connection = Any  # ``engine.database.migration.Connection``, named here as the kernel does
_KINDS: Final[dict[str, RefusalKind]] = {
    "control_unavailable": "unavailable",
    "cancelled": "conflict",
    "child_mismatch": "conflict",
    "effect_conflict": "conflict",
    "budget_exhausted": "exhausted",
    "budget_expired": "exhausted",
}


class OutcomeUnknown(Exception):
    """The attempt may have had an effect whose usage is unknown (the scheduler holds it)."""


def payload_of(realm: str, tenant_id: str, task_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{realm}/{tenant_id}/{task_id}"


def task_of(payload_ref: str) -> tuple[str, str, str] | None:
    """``(realm, tenant, task)`` of a semantic task payload (``None``: another owner's job)."""
    if not payload_ref.startswith(PAYLOAD_PREFIX):
        return None
    parts = payload_ref[len(PAYLOAD_PREFIX) :].split("/")
    return (parts[0], parts[1], parts[2]) if len(parts) == 3 and all(parts) else None


class KernelTasks:
    """Admits task attempts as kernel child jobs (module docstring)."""

    def __init__(
        self,
        connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl],
        scope_id: str,
        authority: RecordAuthority,
    ) -> None:
        self._connect = connect
        self._witness = witness
        self.scope_id = scope_id
        self.authority = authority

    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
            epoch = stored_policy_epoch(conn, self.scope_id)
            if epoch is None:
                return None
            context = CurrentContext(
                self._witness(conn, self.scope_id), self.scope_id, epoch, tenant_id
            )
            state = root_budget_state(conn, budget_root_id, context)
            conn.commit()
            return None if state is None else str(state)
        except ExecutionRefusal:
            conn.rollback()
            return None
        finally:
            conn.close()

    def job_state(self, realm: str, tenant_id: str, job_id: str) -> str | None:
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
            view = read_job(conn, job_id, (self.scope_id,), tenant_id)
            conn.commit()
            return None if view is None else str(view.state)
        except ExecutionRefusal:
            conn.rollback()
            return None
        finally:
            conn.close()

    def root_closed(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, budget_root_id, scopes, tenant_id)
            root = (
                None
                if ledger is None
                else read_job(conn, ledger.ledger.root_job_id, scopes, tenant_id)
            )
            conn.commit()
            if root is None:
                return "budget_root_absent"
            if root.cancellation.cancelled:
                return "cancelled"  # the kernel's refusal of a child in a cancelled scope
            if root.state in TERMINAL_STATES:
                return f"root_{root.state}"
            return None
        finally:
            conn.close()

    def register(self, admission: AttemptAdmission) -> str:
        tenant = admission.tenant_id
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant,))
            epoch = stored_policy_epoch(conn, self.scope_id)
            if epoch is None:
                raise TaskRefusal("unavailable", "control_scope_absent")
            context = CurrentContext(
                self._witness(conn, self.scope_id), self.scope_id, epoch, tenant
            )
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, admission.budget_root_id, scopes, tenant)
            if ledger is None:
                raise TaskRefusal("invalid", "budget_root_absent", "/budget_root_id")
            root = read_job(conn, ledger.ledger.root_job_id, scopes, tenant)
            if root is None:
                raise TaskRefusal("invalid", "budget_root_absent", "/budget_root_id")
            row = conn.execute("SELECT clock_timestamp()").fetchone()
            conn.commit()  # a rollback would also undo the tenant setting above
            now: datetime = row[0]
            limits = ledger.ledger.limits
            # Bound to the root ledger too: the in-process task store restarts with the same
            # deterministic task ids, and the durable kernel must never return another root's job.
            job_id = scoped_ref(
                "semantic-task",
                admission.realm,
                tenant,
                ledger.ledger.ledger_id,
                admission.task_id,
                str(admission.ordinal),
            )
            payload = payload_of(admission.realm, tenant, admission.task_id)
            plan = JobPlan(
                job_id=job_id,
                kind=JOB_KIND,
                scope_id=self.scope_id,
                tenant_id=tenant,
                effect_key=job_id,
                payload_ref=payload,
                payload_digest=hashlib.sha256(payload.encode()).hexdigest(),
                contract_refs=(INVOCATION_SCHEMA_URI,),
                dependencies=(),
                authority_ref=admission.authority_ref[:256],
                budget_ledger_id=ledger.ledger.ledger_id,
                limits=limits,
                created_at=now,
                not_before=now,
                deadline_at=min(limits.expires_at, admission.deadline, now + ATTEMPT_WINDOW),
                lease_key=scoped_ref(
                    "semantic-task-lease",
                    admission.realm,
                    tenant,
                    ledger.ledger.ledger_id,
                    admission.task_id,
                ),
                parent_job_id=root.job_id,
                cancellation_scope_id=root.cancellation_scope_id,
            )
            registration = register_job(conn, plan, self.authority, context)
            conn.commit()
            return str(registration.job_id)
        except ExecutionRefusal as refusal:
            conn.rollback()
            raise TaskRefusal(_KINDS.get(refusal.code, "invalid"), refusal.code) from None
        finally:
            conn.close()


class SemanticTaskHandler:
    """The ``JobHandler`` of semantic task attempts (module docstring)."""

    def __init__(
        self,
        tasks: SemanticTasks,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.tasks = tasks
        self.clock = clock

    def _reserved(self, job: JobView) -> tuple[tuple[str, str, str], dict[str, int], int] | None:
        found = task_of(str(job.spec["payload_ref"]))
        if found is None:
            return None
        reserved = self.tasks.reservation(found[0], found[1], found[2], job.job_id)
        return None if reserved is None else (found, reserved[0], reserved[1])

    def reservation(self, job: JobView) -> Usage:
        known = self._reserved(job)
        if known is None:
            return Usage.of(attempts=1)
        return Usage.of(known[2], attempts=1, **known[1])

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        known = self._reserved(job)
        nothing = Usage.of(attempts=1)
        if known is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        (realm, tenant, task_id), _, _ = known

        def renew() -> datetime:
            try:
                return heartbeat()
            except ExecutionRefusal as refusal:
                raise LeaseLost(refusal.code) from None

        report = self.tasks.run_attempt(
            realm, tenant, task_id, job.job_id, clock=self.clock, heartbeat=renew
        )
        if report is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "stale_head", nothing)
        if report.status == "outcome_unknown" or report.cash_used is None or report.usage_unknown:
            raise OutcomeUnknown(report.error_code or "outcome_unknown")
        used = {k: v for k, v in report.used.items() if k != "attempts"}
        actual = Usage.of(report.cash_used, attempts=1, **used)
        return AttemptOutcome(
            claim.attempt_id,
            "committed",
            None,
            actual,
            result_ref=payload_of(realm, tenant, task_id),
        )
