"""The kernel bridge of acquisition runs: each run attempt is a job of the one durable-execution
kernel, charged to the run's original budget root (C201 I03/I04, §7.3; G4; AC2).

* ``KernelRuns.register`` admits a run's next attempt with ``register_job`` as a **child of the
  job that owns the run's budget root ledger** (the schedule's root): it shares that root ledger,
  its approved limits and its cancellation scope, and is charged one ``child_jobs`` unit there, so
  a refresh, a resume or a retry never opens a new root, and a discovery campaign and a refresh
  schedule naming one root draw from one ledger. Every attempt of every run of one stream uses
  the stream's one lease key, so the kernel's fence is monotonic across them and there is at
  most one active writer per stream. The effect key is the run and its attempt ordinal: an
  admission repeated after a lost answer returns the same job. The G4 kind is ``acquire`` with
  the payload ``acquisition-run:<realm>/<run>`` (composed with discovery's ``acquire`` handler by
  payload, ``engine.scheduling.PayloadHandlers``; D-DISC02-3 (a)). The job is not claimable before
  the run's ``Retry-After`` (``RunView.not_before``).
* ``AcquisitionRunHandler`` is the ``JobHandler`` the one scheduler runs for such a job: its
  reservation is the worst case frozen per job at admission and reserved in the root before any
  read; ``run`` steps the run under the claim's fence within that reservation and reports the
  actual usage (every read, whatever ended the step). A claim behind the run's fence before any
  read is a known no-effect ``stale_fence``; anything else that raises is left to the scheduler
  as an unknown effect, never a guessed no-effect.

Nothing here grants, schedules or mounts anything (F-018, D-OPS02-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final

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
    read_job,
    read_ledger,
    register_job,
    scoped_ref,
    stored_policy_epoch,
)

from .records import AcquisitionRefusal, RefusalKind
from .runs import AcquisitionRuns
from .vocabulary import JOB_KIND, PAYLOAD_PREFIX, SCHEMA_OF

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


def payload_of(realm: str, run_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{realm}/{run_id}"


def run_of(payload_ref: str) -> tuple[str, str] | None:
    """``(realm, run id)`` of an acquisition payload (``None``: another owner's job)."""
    if not payload_ref.startswith(PAYLOAD_PREFIX):
        return None
    realm, _, run_id = payload_ref[len(PAYLOAD_PREFIX) :].partition("/")
    return (realm, run_id) if realm and run_id else None


class KernelRuns:
    """Admits run attempts as kernel child jobs (module docstring)."""

    def __init__(
        self,
        runs: AcquisitionRuns,
        connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl],
        scope_id: str,
        authority: RecordAuthority,
    ) -> None:
        self.runs = runs
        self._connect = connect
        self._witness = witness
        self.scope_id = scope_id
        self.authority = authority

    def register(self, realm: str, run_id: str, ordinal: int, authority_ref: str) -> str:
        """The job of the run's attempt ``ordinal`` (``AcquisitionRefusal`` when the kernel
        refuses; nothing is admitted then)."""
        view = self.runs.view_of(realm, run_id)
        if view is None:
            raise AcquisitionRefusal("absent", "run_absent")
        conn = self._connect()
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (view.tenant_id,))
            epoch = stored_policy_epoch(conn, self.scope_id)
            if epoch is None:
                raise AcquisitionRefusal("unavailable", "control_scope_absent")
            context = CurrentContext(
                self._witness(conn, self.scope_id), self.scope_id, epoch, view.tenant_id
            )
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, view.budget_root_id, scopes, view.tenant_id)
            if ledger is None:
                raise AcquisitionRefusal("invalid", "budget_root_absent")
            root = read_job(conn, ledger.ledger.root_job_id, scopes, view.tenant_id)
            if root is None:
                raise AcquisitionRefusal("invalid", "budget_root_absent")
            row = conn.execute("SELECT clock_timestamp()").fetchone()
            conn.commit()  # a rollback would also undo the tenant setting above
            now: datetime = row[0]
            limits = ledger.ledger.limits
            start = now if view.not_before is None else max(now, view.not_before)
            job_id = scoped_ref("acquisition-run", realm, run_id, str(ordinal))
            payload = payload_of(realm, run_id)
            plan = JobPlan(
                job_id=job_id,
                kind=JOB_KIND,
                scope_id=self.scope_id,
                tenant_id=view.tenant_id,
                effect_key=job_id,
                payload_ref=payload,
                payload_digest=hashlib.sha256(payload.encode()).hexdigest(),
                contract_refs=(SCHEMA_OF["RunPlan"],),
                dependencies=(),
                authority_ref=authority_ref[:256],
                budget_ledger_id=ledger.ledger.ledger_id,
                limits=limits,
                created_at=now,
                # G3: never an earlier request than the run's Retry-After (the kernel holds it).
                not_before=start,
                deadline_at=min(limits.expires_at, start + ATTEMPT_WINDOW),
                lease_key=scoped_ref("acquisition-lease", realm, view.stream_id),
                parent_job_id=root.job_id,
                cancellation_scope_id=root.cancellation_scope_id,
            )
            registration = register_job(conn, plan, self.authority, context)
            # The attempt's worst case is frozen before the job becomes claimable (the commit).
            self.runs.register_job(realm, run_id, registration.job_id)
            conn.commit()
            return registration.job_id
        except ExecutionRefusal as refusal:
            conn.rollback()
            raise AcquisitionRefusal(_KINDS.get(refusal.code, "invalid"), refusal.code) from None
        finally:
            conn.close()


class AcquisitionRunHandler:
    """The ``JobHandler`` of acquisition run attempts (module docstring)."""

    def __init__(
        self,
        runs: AcquisitionRuns,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.runs = runs
        self.clock = clock

    def _reserved(self, job: JobView) -> tuple[tuple[str, str], dict[str, int]] | None:
        found = run_of(str(job.spec["payload_ref"]))
        if found is None:
            return None
        reserved = self.runs.reservation(found[0], found[1], job.job_id)
        return None if reserved is None else (found, dict(reserved))

    def reservation(self, job: JobView) -> Usage:
        known = self._reserved(job)
        return Usage.of(attempts=1) if known is None else Usage.of(attempts=1, **known[1])

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        known = self._reserved(job)
        nothing = Usage.of(attempts=1)
        if known is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        (realm, run_id), reserved = known
        try:
            report = self.runs.run_step(
                realm, run_id, job.job_id, claim.fence, self.clock, heartbeat, reservation=reserved
            )
        except AcquisitionRefusal as refusal:
            if refusal.code != "stale_fence":
                raise
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "stale_fence", nothing)
        actual = Usage.of(attempts=1, **report.usage)
        if report.committed:
            return AttemptOutcome(
                claim.attempt_id, "committed", None, actual, result_ref=payload_of(realm, run_id)
            )
        if report.stopped_reason == "stale_fence":
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "stale_fence", actual)
        return AttemptOutcome(claim.attempt_id, "known_no_effect", None, actual)
