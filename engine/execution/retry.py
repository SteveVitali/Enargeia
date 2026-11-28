"""The next state of a finished attempt: success, bounded retry, hold or stop.

Failure classes map to their G4 section 3-4 outcomes: transient known-safe failures retry with
full jitter ``Uniform(0, min(60, 2**(attempt - 1)))`` seconds, never earlier than a valid
Retry-After, and only while attempts and the absolute deadline remain (waiting past the deadline
stops; nothing retries early to fit). Representation, semantic, completeness and payload failures
quarantine; current policy or access denial suspends (section 3 "running -> quarantined /
suspended"); an unknown effect holds for reconciliation; budget or deadline exhaustion is an
explicit dead letter. Stale fences and heads roll back the whole effect; a bounded new attempt at
the current state follows only if attempts remain.

A completed effect (``committed``, ``observed_complete``) never carries a failure class, and the
``unknown_effect`` class belongs only to a ``handoff_unknown`` effect: contradictory outcomes are
refused before anything is decided (ADR-107). A Retry-After that is not a finite non-negative
number is refused; one past the deadline stops. The jitter source is clamped into its interval.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .refusals import ExecutionRefusal
from .vocabulary import EffectState, FailureClass, JobState

RETRY_CAP_SECONDS = 60
# Longer than any representable job deadline: a Retry-After beyond it is a dead letter anyway.
RETRY_AFTER_CAP_SECONDS = 10**12
_QUARANTINE: frozenset[FailureClass] = frozenset(
    {"payload", "representation_drift", "semantic_drift", "incomplete"}
)
_SUSPEND: frozenset[FailureClass] = frozenset({"policy", "access"})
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
    high = float(min(RETRY_CAP_SECONDS, 2 ** min(attempt - 1, 6)))
    drawn = uniform(0.0, high)
    if type(drawn) not in (int, float) or math.isnan(drawn):
        return high  # an unusable draw waits the longest permitted delay, never less
    return min(max(float(drawn), 0.0), high)


def require_retry_after(value: object) -> float | None:
    """A Retry-After as a finite non-negative number of seconds, or refused."""
    if value is None:
        return None
    if type(value) is int and value >= 0:
        # An integer of any size: beyond the cap it waits past every deadline (a dead letter),
        # and converting it never overflows.
        return float(min(value, RETRY_AFTER_CAP_SECONDS))
    if type(value) is not float or not math.isfinite(value) or value < 0:
        raise ExecutionRefusal("invalid_outcome", "Retry-After must be finite and non-negative")
    return value


def require_consistent(effect: EffectState, failure: FailureClass | None) -> None:
    """Refuse a contradictory outcome: a completed effect with a failure class, or the
    ``unknown_effect`` class on anything but a ``handoff_unknown`` effect."""
    if failure is not None and effect in ("committed", "observed_complete"):
        raise ExecutionRefusal("invalid_outcome", "a completed effect is not a failed attempt")
    if failure == "unknown_effect" and effect != "handoff_unknown":
        raise ExecutionRefusal("invalid_outcome", "unknown_effect is a handoff_unknown outcome")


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
    require_consistent(effect, failure)
    wait = require_retry_after(retry_after_seconds)
    if effect == "handoff_unknown":
        return Next("reconciliation_hold")
    if failure is None:
        if effect in ("committed", "observed_complete"):
            return Next("succeeded")
        raise ExecutionRefusal("invalid_outcome", "success needs a committed or observed effect")
    if failure in _QUARANTINE:
        return Next("quarantined")
    if failure in _SUSPEND:
        return Next("suspended")
    if failure == "cancelled":
        raise ExecutionRefusal("invalid_outcome", "cancellation is a cancellation transaction")
    if failure in ("budget", "deadline") or failure not in _RETRYABLE:
        return Next("dead_letter")
    if attempts_used >= max_attempts:
        return Next("dead_letter")
    delay = max(retry_delay(attempts_used, uniform), wait or 0.0)
    if delay >= (deadline_at - now).total_seconds():
        return Next("dead_letter")  # waiting would pass the deadline: stop, never retry early
    return Next("retry_wait", now + timedelta(seconds=delay))
