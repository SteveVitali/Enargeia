"""The next state of a finished attempt: success, bounded retry, hold or stop.

Failure classes map to their G4 section 3-4 outcomes: transient known-safe failures retry with
full jitter ``Uniform(0, min(60, 2**(attempt - 1)))`` seconds, never earlier than a valid
Retry-After, and only while attempts and the absolute deadline remain (waiting past the deadline
stops; nothing retries early to fit). Meaning, payload and access failures quarantine, policy
denial suspends, an unknown effect holds for reconciliation, and budget or deadline exhaustion is
an explicit dead letter. Stale fences and heads roll back the whole effect; a bounded new attempt
at the current state follows only if attempts remain.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .refusals import ExecutionRefusal
from .vocabulary import EffectState, FailureClass, JobState

RETRY_CAP_SECONDS = 60
_QUARANTINE: frozenset[FailureClass] = frozenset(
    {"access", "payload", "representation_drift", "semantic_drift", "incomplete"}
)
_RETRYABLE: frozenset[FailureClass] = frozenset({"transient", "stale_fence", "stale_head"})


@dataclass(frozen=True, slots=True)
class Next:
    """The decided job state, with the earliest next attempt for ``retry_wait``."""

    state: JobState
    next_attempt_at: datetime | None = None


def retry_delay(attempt: int, uniform: Callable[[float, float], float]) -> float:
    """Full jitter for the ``attempt``-th attempt (the first attempt is 1)."""
    if type(attempt) is not int or attempt < 1:
        raise ExecutionRefusal("invalid_attempt", "attempts are counted from 1")
    return uniform(0.0, float(min(RETRY_CAP_SECONDS, 2 ** min(attempt - 1, 6))))


def decide(
    effect: EffectState,
    failure: FailureClass | None,
    *,
    attempts_used: int,
    max_attempts: int,
    now: datetime,
    deadline_at: datetime,
    retry_after_seconds: float | None,
    uniform: Callable[[float, float], float],
) -> Next:
    """The next job state after an attempt with ``effect`` and ``failure``."""
    if effect == "handoff_unknown" or failure == "unknown_effect":
        return Next("reconciliation_hold")
    if failure is not None and effect in ("committed", "observed_complete"):
        raise ExecutionRefusal("invalid_outcome", "a completed effect is not a failed attempt")
    if failure is None:
        if effect in ("committed", "observed_complete"):
            return Next("succeeded")
        raise ExecutionRefusal("invalid_outcome", "success needs a committed or observed effect")
    if failure in _QUARANTINE:
        return Next("quarantined")
    if failure == "policy":
        return Next("suspended")
    if failure == "cancelled":
        raise ExecutionRefusal("invalid_outcome", "cancellation is a cancellation transaction")
    if failure in ("budget", "deadline") or failure not in _RETRYABLE:
        return Next("dead_letter")
    if attempts_used >= max_attempts:
        return Next("dead_letter")
    delay = retry_delay(attempts_used, uniform)
    if retry_after_seconds is not None:
        if retry_after_seconds < 0:
            raise ExecutionRefusal("invalid_outcome", "Retry-After cannot be negative")
        delay = max(delay, retry_after_seconds)
    due = now + timedelta(seconds=delay)
    if due >= deadline_at:
        return Next("dead_letter")
    return Next("retry_wait", due)
