"""The kernel bridge of evaluation runs: each run is a job of the one durable-execution kernel,
charged to its charter's original budget root (G4; SP-RUN; ADR-247).

* ``KernelRuns`` implements ``RunJobs``. ``register`` admits a run with ``register_job`` as a
  **child of the job that owns the charter's budget root ledger**: it shares that ledger, its
  approved limits and its cancellation scope and is charged one ``child_jobs`` unit there, so a
  run never opens a new root. The job ID, effect key and lease key are scoped by the root ledger,
  the tenant and the run (an admission repeated after a lost answer is the same job, refused
  ``run_job_ended`` when that job will run no attempt, ADR-269 §1; one active writer
  per run). The G4 kind is ``normalize`` (G4 §3's closed list has no evaluation kind:
  D-EVAL02A-2, as D-SEM03B-5) with the payload ``evaluation-run:<realm>/<tenant>/<run>``,
  composed with other owners' handlers by exact payload prefix (``PayloadHandlers``).
  ``root_state`` answers the root read-only (``root_budget_state``); ``outcome`` reads the job's
  state and its last recorded attempt outcome (``read_job``, ``read_attempts``).
* ``EvaluationRunHandler`` is the ``JobHandler`` the one scheduler (``JobWorker``) runs. Its
  reservation is one attempt (a run's computation spends no other dimension; the arms' own costs
  are the producers', cited by reference). ``run`` renews the claim before it reads anything,
  before each arm and after the last (``heartbeat``: a lost lease or a cancelled root scope
  raises, so the scheduler records an unknown effect or the stopped attempt and nothing staged
  is kept), stages the trusted results unserved and reports them as the committed
  ``result_ref``. The registry serves them only after the kernel's ``finish`` committed exactly
  that attempt (``EvaluationRuns.settle``); a refused run is a known no-effect
  (``transient`` when authority or a report is unavailable, else ``payload``).

Nothing here grants, schedules or mounts anything (F-018, D-OPS02-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

from engine.control import CurrentControl
from engine.execution import (
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobPlan,
    JobView,
    RecordAuthority,
    Usage,
    read_attempts,
    read_job,
    read_ledger,
    register_job,
    root_budget_state,
    scoped_ref,
    stored_policy_epoch,
)

from .records import JobOutcome, RefusalKind, RunAdmission, RunRefusal
from .registry import EvaluationRuns
from .vocabulary import JOB_ENDED, JOB_KIND, PAYLOAD_PREFIX, RUN_SCHEMA_URI

RUN_WINDOW: Final = timedelta(hours=6)
Connection = Any  # ``engine.database.migration.Connection``, named here as the kernel does
_KINDS: Final[dict[str, RefusalKind]] = {
    "control_unavailable": "unavailable",
    "cancelled": "conflict",
    "child_mismatch": "conflict",
    "effect_conflict": "conflict",
    "budget_exhausted": "exhausted",
    "budget_expired": "exhausted",
}
# The kernel states of a job that may still run an attempt.
_MAY_RUN: Final = frozenset({"waiting", "ready", "running", "retry_wait"})


def payload_of(realm: str, tenant_id: str, run_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{realm}/{tenant_id}/{run_id}"


def run_of(payload_ref: str) -> tuple[str, str, str] | None:
    """``(realm, tenant, run)`` of an evaluation run payload (``None``: another owner's job)."""
    if not payload_ref.startswith(PAYLOAD_PREFIX):
        return None
    parts = payload_ref[len(PAYLOAD_PREFIX) :].split("/")
    return (parts[0], parts[1], parts[2]) if len(parts) == 3 and all(parts) else None


class KernelRuns:
    """Admits runs as kernel child jobs and reads their outcome (module docstring)."""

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

    def _context(self, conn: Connection, tenant_id: str) -> CurrentContext | None:
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
        epoch = stored_policy_epoch(conn, self.scope_id)
        if epoch is None:
            return None
        return CurrentContext(self._witness(conn, self.scope_id), self.scope_id, epoch, tenant_id)

    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        conn = self._connect()
        try:
            context = self._context(conn, tenant_id)
            if context is None:
                return None
            state = root_budget_state(conn, budget_root_id, context)
            conn.commit()
            return None if state is None else str(state)
        except ExecutionRefusal:
            conn.rollback()
            return None
        finally:
            conn.close()

    def outcome(self, realm: str, tenant_id: str, job_id: str) -> JobOutcome | None:
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
            view = read_job(conn, job_id, (self.scope_id,), tenant_id)
            if view is None:
                conn.rollback()
                return None
            outcomes = [e for e in read_attempts(conn, view) if e.revision == "outcome"]
            conn.rollback()
            if not outcomes:
                return JobOutcome(str(view.state), None, None, None)
            body = outcomes[-1].body
            return JobOutcome(
                str(view.state), str(body["attempt_id"]), str(body["effect_state"]),
                None if body["result_ref"] is None else str(body["result_ref"]),
            )  # fmt: skip
        finally:
            conn.close()

    def register(self, admission: RunAdmission) -> str:
        tenant = admission.tenant_id
        conn = self._connect()
        try:
            context = self._context(conn, tenant)
            if context is None:
                raise RunRefusal("unavailable", "control_scope_absent")
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, admission.budget_root_id, scopes, tenant)
            if ledger is None:
                raise RunRefusal("invalid", "budget_root_absent")
            root = read_job(conn, ledger.ledger.root_job_id, scopes, tenant)
            if root is None:
                raise RunRefusal("invalid", "budget_root_absent")
            row = conn.execute("SELECT clock_timestamp()").fetchone()
            conn.commit()  # a rollback would also undo the tenant setting above
            now: datetime = row[0]
            limits = ledger.ledger.limits
            ledger_id = ledger.ledger.ledger_id
            job_id = scoped_ref("evaluation-run", admission.realm, tenant, ledger_id,
                                admission.run_id)  # fmt: skip
            payload = payload_of(admission.realm, tenant, admission.run_id)
            plan = JobPlan(
                job_id=job_id,
                kind=JOB_KIND,
                scope_id=self.scope_id,
                tenant_id=tenant,
                effect_key=job_id,
                payload_ref=payload,
                payload_digest=hashlib.sha256(payload.encode()).hexdigest(),
                contract_refs=(RUN_SCHEMA_URI,),
                dependencies=(),
                authority_ref=admission.authority_ref[:256],
                budget_ledger_id=ledger_id,
                limits=limits,
                created_at=now,
                not_before=now,
                deadline_at=min(limits.expires_at, now + RUN_WINDOW),
                lease_key=scoped_ref(
                    "evaluation-run-lease", admission.realm, tenant, ledger_id, admission.run_id
                ),
                parent_job_id=root.job_id,
                cancellation_scope_id=root.cancellation_scope_id,
            )
            registration = register_job(conn, plan, self.authority, context)
            conn.commit()
            if registration.state not in _MAY_RUN:  # an earlier admission's job
                raise RunRefusal("conflict", JOB_ENDED)
            return str(registration.job_id)
        except ExecutionRefusal as refusal:
            conn.rollback()
            raise RunRefusal(_KINDS.get(refusal.code, "invalid"), refusal.code) from None
        finally:
            conn.close()


class EvaluationRunHandler:
    """The ``JobHandler`` of evaluation runs (module docstring)."""

    def __init__(
        self, runs: EvaluationRuns, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self.runs = runs
        self.clock = clock

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        nothing = Usage.of(attempts=1)
        found = run_of(str(job.spec["payload_ref"]))
        if found is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        realm, tenant, run_id = found
        heartbeat()
        try:
            staged = self.runs.stage(
                realm, tenant, run_id, job_id=job.job_id, attempt_id=claim.attempt_id,
                now=self.clock(), step=heartbeat,
            )  # fmt: skip
        except RunRefusal as refusal:
            failure: Literal["transient", "payload"] = (
                "transient" if refusal.kind == "unavailable" else "payload"
            )
            return AttemptOutcome(claim.attempt_id, "known_no_effect", failure, nothing)
        try:
            heartbeat()
        except BaseException:
            self.runs.discard(realm, tenant, run_id, claim.attempt_id)
            raise
        return AttemptOutcome(
            claim.attempt_id, "committed", None, nothing, result_ref=staged.result_ref
        )
