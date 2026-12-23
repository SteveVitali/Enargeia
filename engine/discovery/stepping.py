"""The kernel bridge: each iteration attempt is a job of the one durable-execution kernel, charged
to the campaign's original budget root (C201 I03/I04; G4; ADR-142 §4).

* ``KernelIterations.register`` admits an iteration's next attempt with ``register_job`` as a
  **child of the job that owns the campaign's budget root ledger**: it shares that root ledger,
  its approved limits and its cancellation scope, and is charged one ``child_jobs`` unit there, so
  a retry, a resume or a recurring iteration never opens a new root. Every attempt of one
  iteration uses one lease key, so the kernel's fence is monotonic across the iteration's jobs and
  the frontier can refuse a stale holder. The effect key is the iteration and its start ordinal: an
  admission repeated after a lost answer returns the same job. The G4 job kind is ``acquire`` (a
  discovery attempt reads source metadata representations; G4 has no other kind for it) with the
  payload ``discovery-iteration:<realm>/<iteration>``; ``acquire`` handlers of other owners are
  composed by payload when they land (D-DISC02-3).
* ``FrontierStepHandler`` is the ``JobHandler`` the one scheduler (``engine.scheduling``) runs for
  such a job: its reservation is the worst case its attempt was admitted with (every start and
  every admitted expansion read once at the source's byte bound), frozen per job at admission
  (ADR-143 §3) and reserved in the root ledger before any read; ``run`` steps the frontier under
  the claim's fence, bounded by that reservation, renewing the claim between steps, and reports
  the actual usage (never more than reserved), every read it made included, whatever
  ended the run (a cancellation or a lost claim mid-run still reports what was read and
  committed). A claim behind the frontier's fence before any read is a known no-effect
  ``stale_fence`` attempt; anything else that raises is left to the scheduler as an unknown
  effect, never a guessed no-effect.

Nothing here grants, schedules or mounts anything (F-018, D-OPS02-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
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

from .campaigns import DiscoveryCampaigns
from .records import DiscoveryRefusal, IterationStart, RefusalKind
from .vocabulary import CAMPAIGN_SCHEMA

JOB_KIND: Final = "acquire"
PAYLOAD_PREFIX: Final = "discovery-iteration:"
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


def payload_of(realm: str, iteration_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{realm}/{iteration_id}"


def iteration_of(payload_ref: str) -> tuple[str, str] | None:
    """``(realm, iteration id)`` of a discovery payload (``None``: another owner's job)."""
    if not payload_ref.startswith(PAYLOAD_PREFIX):
        return None
    realm, _, iteration = payload_ref[len(PAYLOAD_PREFIX) :].partition("/")
    return (realm, iteration) if realm and iteration else None


class KernelIterations:
    """Admits iteration attempts as kernel child jobs (module docstring)."""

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

    def register(self, start: IterationStart) -> str:
        """The job of the iteration's next attempt (``DiscoveryRefusal`` when the kernel
        refuses; nothing is admitted then)."""
        conn = self._connect()
        try:
            # The tenant the J1 document policies read: the iteration's own (callers own it).
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (start.tenant_id,))
            epoch = stored_policy_epoch(conn, self.scope_id)
            if epoch is None:
                raise DiscoveryRefusal("unavailable", "control_scope_absent")
            context = CurrentContext(
                self._witness(conn, self.scope_id), self.scope_id, epoch, start.tenant_id
            )
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, start.budget_root_id, scopes, start.tenant_id)
            if ledger is None:
                raise DiscoveryRefusal("invalid", "budget_root_absent")
            root = read_job(conn, ledger.ledger.root_job_id, scopes, start.tenant_id)
            if root is None:
                raise DiscoveryRefusal("invalid", "budget_root_absent")
            row = conn.execute("SELECT clock_timestamp()").fetchone()
            conn.commit()  # a rollback would also undo the tenant setting above
            now: datetime = row[0]
            limits = ledger.ledger.limits
            job_id = scoped_ref(
                "discovery-iteration", start.realm, start.iteration_id, str(start.start_ordinal)
            )
            payload = payload_of(start.realm, start.iteration_id)
            plan = JobPlan(
                job_id=job_id,
                kind=JOB_KIND,
                scope_id=self.scope_id,
                tenant_id=start.tenant_id,
                effect_key=job_id,
                payload_ref=payload,
                payload_digest=hashlib.sha256(payload.encode()).hexdigest(),
                contract_refs=(CAMPAIGN_SCHEMA,),
                dependencies=(),
                authority_ref=start.authority_ref[:256],
                budget_ledger_id=ledger.ledger.ledger_id,
                limits=limits,
                created_at=now,
                not_before=now,
                deadline_at=min(limits.expires_at, now + ATTEMPT_WINDOW),
                lease_key=scoped_ref("discovery-lease", start.realm, start.iteration_id),
                parent_job_id=root.job_id,
                cancellation_scope_id=root.cancellation_scope_id,
            )
            registration = register_job(conn, plan, self.authority, context)
            conn.commit()
            return registration.job_id
        except ExecutionRefusal as refusal:
            conn.rollback()
            raise DiscoveryRefusal(_KINDS.get(refusal.code, "invalid"), refusal.code) from None
        finally:
            conn.close()


class FrontierStepHandler:
    """The ``JobHandler`` of discovery iteration attempts (module docstring)."""

    def __init__(
        self,
        campaigns: DiscoveryCampaigns,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.campaigns = campaigns
        self.clock = clock

    def _reserved(self, job: JobView) -> tuple[tuple[str, str], Mapping[str, int]] | None:
        """The job's iteration and the reservation it was admitted with, frozen at admission
        (``None``: not a discovery attempt this registry admitted)."""
        found = iteration_of(str(job.spec["payload_ref"]))
        if found is None:
            return None
        reserved = self.campaigns.reservation(found[0], found[1], job.job_id)
        return None if reserved is None else (found, reserved)

    def reservation(self, job: JobView) -> Usage:
        known = self._reserved(job)
        return Usage.of(attempts=1) if known is None else Usage.of(**known[1])

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        known = self._reserved(job)
        nothing = Usage.of(attempts=1)
        if known is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        found, reserved = known
        try:
            # Bounded by this job's own reservation, never a later attempt's (ADR-143 §3).
            report = self.campaigns.run_iteration(
                found[0], found[1], job.job_id, claim.fence, self.clock, heartbeat,
                reservation=reserved,
            )  # fmt: skip
        except DiscoveryRefusal as refusal:
            if refusal.code != "stale_fence":
                raise
            # Behind the frontier's fence before any read: nothing was done.
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "stale_fence", nothing)
        actual = Usage.of(attempts=1, **report.usage)
        if report.committed:
            # Whatever ended the run, what it read and committed is spent and reported.
            return AttemptOutcome(
                claim.attempt_id, "committed", None, actual, result_ref=payload_of(*found)
            )
        if report.stopped_reason == "stale_fence":
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "stale_fence", actual)
        return AttemptOutcome(claim.attempt_id, "known_no_effect", None, actual)
