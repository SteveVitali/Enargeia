"""Lease scopes, fences and cancellation scopes: the sole authority for who may act now.

A ``LeaseScope`` (unique by scope and lease key) owns the active job, the monotonic fence, the
expiry and the claim state; a ``CancellationScope`` owns its generation and cancelled flag. Every
claim and reclaim increments the fence, so an older holder's fence is stale for ever. Renewal is
compare-and-set on the same job and fence before expiry, and never extends the absolute
deadline. Every state-changing effect checks ``require_current`` inside its own transaction:
the current job pointer and fence, an active unexpired lease, and an unchanged uncancelled
cancellation generation (G4 section 3; G2 persistence bridge ``guard``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Literal

from .refusals import ExecutionRefusal

ClaimState = Literal["idle", "active", "revoked"]


@dataclass(frozen=True, slots=True)
class CancellationScope:
    """A cancellation scope: every descendant job inherits it; each cancellation increments the
    generation, which every effect checks."""

    cancellation_scope_id: str
    generation: int
    cancelled: bool

    def cancel(self) -> CancellationScope:
        return replace(self, generation=self.generation + 1, cancelled=True)


@dataclass(frozen=True, slots=True)
class LeaseScope:
    """The current lease of one exclusion domain (the G4 ``LeaseScope``)."""

    scope_id: str
    lease_key: str
    current_job_id: str | None
    fence: int
    lease_until: datetime | None
    claim_state: ClaimState
    cancellation_scope_id: str
    claimed_cancel_generation: int

    def claim(
        self,
        job_id: str,
        now: datetime,
        lease_seconds: int,
        deadline_at: datetime,
        cancellation: CancellationScope,
    ) -> LeaseScope:
        """Claim for ``job_id``: refused while any claim is active (an expired one is reclaimed
        first), after the deadline or once the job's cancellation scope is cancelled. The claim
        binds the lease to the claiming job's cancellation scope and its current generation."""
        if cancellation.cancelled:
            raise ExecutionRefusal("cancelled", "the cancellation scope is cancelled")
        if self.claim_state == "active":
            raise ExecutionRefusal("lease_held", "an active claim must end or be reclaimed first")
        if now >= deadline_at:
            raise ExecutionRefusal("deadline", "the job's absolute deadline has passed")
        return replace(
            self,
            current_job_id=job_id,
            fence=self.fence + 1,
            lease_until=_until(now, lease_seconds, deadline_at),
            claim_state="active",
            cancellation_scope_id=cancellation.cancellation_scope_id,
            claimed_cancel_generation=cancellation.generation,
        )

    def renew(
        self,
        job_id: str,
        fence: int,
        now: datetime,
        lease_seconds: int,
        deadline_at: datetime,
        cancellation: CancellationScope,
    ) -> LeaseScope:
        """Compare-and-set renewal: same job and fence, unexpired, before the deadline."""
        # The expiry is clamped to the deadline, so at the deadline the claim has expired and
        # ``require_current`` refuses: a heartbeat never passes the absolute deadline.
        self.require_current(job_id, fence, now, cancellation)
        return replace(self, lease_until=_until(now, lease_seconds, deadline_at))

    def reclaim(self, now: datetime) -> LeaseScope:
        """Take back an expired active claim: the fence increments before any new holder, so
        the expired holder can neither renew nor commit."""
        if self.claim_state != "active" or self.lease_until is None:
            raise ExecutionRefusal("not_claimed", "no active claim to reclaim")
        if now < self.lease_until:
            raise ExecutionRefusal("lease_unexpired", "the claim has not expired")
        return replace(self, fence=self.fence + 1, lease_until=None, claim_state="idle")

    def revoke(self) -> LeaseScope:
        """Cancellation: increment the fence so no current holder can act again."""
        return replace(self, fence=self.fence + 1, lease_until=None, claim_state="revoked")

    def release(self, job_id: str, fence: int) -> LeaseScope:
        """End the claim of ``job_id`` at ``fence`` after its outcome is recorded."""
        if self.current_job_id != job_id or self.fence != fence:
            raise ExecutionRefusal("stale_fence", "only the current holder ends its claim")
        return replace(self, lease_until=None, claim_state="idle")

    def require_current(
        self, job_id: str, fence: int, now: datetime, cancellation: CancellationScope
    ) -> None:
        """The effect-boundary guard, checked inside each state-changing transaction."""
        _same_cancellation(self, cancellation)
        if self.current_job_id != job_id or self.fence != fence:
            raise ExecutionRefusal("stale_fence", "not the current job pointer and fence")
        if self.claim_state != "active" or self.lease_until is None:
            raise ExecutionRefusal("stale_fence", "the claim is not active")
        if now >= self.lease_until:
            raise ExecutionRefusal("lease_expired", "an expired claim cannot renew or commit")
        if cancellation.cancelled or cancellation.generation != self.claimed_cancel_generation:
            raise ExecutionRefusal("cancelled", "the cancellation generation changed")


def _same_cancellation(lease: LeaseScope, cancellation: CancellationScope) -> None:
    if cancellation.cancellation_scope_id != lease.cancellation_scope_id:
        raise ExecutionRefusal("cancellation_mismatch", "another cancellation scope")


def _until(now: datetime, lease_seconds: int, deadline_at: datetime) -> datetime:
    if type(lease_seconds) is not int or lease_seconds < 1:
        raise ExecutionRefusal("invalid_lease", "lease_seconds must be a positive integer")
    return min(now + timedelta(seconds=lease_seconds), deadline_at)
