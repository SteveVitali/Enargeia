"""Lease fences, renewal, reclaim and cancellation, and the next state after an attempt."""

from __future__ import annotations

from datetime import timedelta

import pytest

from engine.execution import CancellationScope, ExecutionRefusal, LeaseScope, decide, retry_delay
from tests.support.execution import T0

LIVE = CancellationScope("c1", 0, False)
DEADLINE = T0 + timedelta(seconds=900)


def idle() -> LeaseScope:
    return LeaseScope("s1", "k", None, 0, None, "idle", "c1", 0)


def refused(code: str):  # type: ignore[no-untyped-def]
    return pytest.raises(ExecutionRefusal, match=f"^{code}")


def test_an_expired_holder_cannot_commit_after_a_new_claim() -> None:  # G4-JOB-01
    """Claim A, expire, reclaim, claim B: A's fence is stale; only B's current fence commits."""
    a = idle().claim("A", T0, 60, DEADLINE, LIVE)
    expired = T0 + timedelta(seconds=61)
    b = a.reclaim(expired).claim("B", expired, 60, DEADLINE, LIVE)
    assert b.fence == a.fence + 2
    with refused("stale_fence"):
        b.require_current("A", a.fence, expired, LIVE)
    b.require_current("B", b.fence, expired, LIVE)


def test_an_active_claim_is_not_claimed_again() -> None:
    """While a claim is active a second claim is refused (reclaim an expired one first)."""
    a = idle().claim("A", T0, 60, DEADLINE, LIVE)
    with refused("lease_held"):
        a.claim("B", T0 + timedelta(seconds=120), 60, DEADLINE, LIVE)


def test_renewal_is_compare_and_set_and_never_resurrects() -> None:
    """Renewal needs the same job and fence before expiry; an expired claim cannot renew."""
    a = idle().claim("A", T0, 60, DEADLINE, LIVE)
    renewed = a.renew("A", a.fence, T0 + timedelta(seconds=20), 60, DEADLINE, LIVE)
    assert renewed.lease_until == T0 + timedelta(seconds=80)
    with refused("stale_fence"):
        a.renew("A", a.fence - 1, T0, 60, DEADLINE, LIVE)
    with refused("lease_expired"):
        a.renew("A", a.fence, T0 + timedelta(seconds=60), 60, DEADLINE, LIVE)


def test_a_heartbeat_cannot_pass_the_absolute_deadline() -> None:  # G4-JOB-04
    """The lease never extends past the deadline, and renewal at the deadline is refused."""
    near = DEADLINE - timedelta(seconds=10)
    a = idle().claim("A", near, 60, DEADLINE, LIVE)
    assert a.lease_until == DEADLINE
    with refused("lease_expired"):
        a.renew("A", a.fence, DEADLINE, 60, DEADLINE, LIVE)
    with refused("deadline"):
        idle().claim("A", DEADLINE, 60, DEADLINE, LIVE)


def test_cancellation_revokes_and_a_changed_generation_stops_every_effect() -> None:
    """A cancelled scope refuses claims; an effect under an older generation is refused."""
    a = idle().claim("A", T0, 60, DEADLINE, LIVE)
    with refused("cancelled"):
        a.require_current("A", a.fence, T0, LIVE.cancel())
    with refused("cancelled"):
        idle().claim("A", T0, 60, DEADLINE, LIVE.cancel())
    revoked = a.revoke()
    assert revoked.fence == a.fence + 1 and revoked.claim_state == "revoked"
    with refused("stale_fence"):
        revoked.require_current("A", a.fence, T0, LIVE)


def test_reclaim_needs_an_expired_active_claim() -> None:
    """An unexpired claim or an idle lease is not reclaimed."""
    a = idle().claim("A", T0, 60, DEADLINE, LIVE)
    with refused("lease_unexpired"):
        a.reclaim(T0 + timedelta(seconds=59))
    with refused("not_claimed"):
        idle().reclaim(T0)


def uniform_max(low: float, high: float) -> float:
    return high


def nxt(
    effect: str, failure: str | None, *, used: int = 1, retry_after: float | None = None, now=T0
):  # type: ignore[no-untyped-def]
    return decide(
        effect,  # type: ignore[arg-type]
        failure,  # type: ignore[arg-type]
        attempts_used=used,
        max_attempts=5,
        now=now,
        deadline_at=DEADLINE,
        retry_after_seconds=retry_after,
        uniform=uniform_max,
    )


@pytest.mark.parametrize(
    ("effect", "failure", "state"),
    [
        pytest.param("committed", None, "succeeded", id="committed"),
        pytest.param("handoff_unknown", None, "reconciliation_hold", id="unknown-handoff"),
        pytest.param(
            "handoff_unknown", "unknown_effect", "reconciliation_hold", id="unknown-class"
        ),
        pytest.param("known_no_effect", "semantic_drift", "quarantined", id="meaning"),
        pytest.param("known_no_effect", "payload", "quarantined", id="payload"),
        # G4 section 3 "running -> quarantined / suspended": current policy or access denial
        # suspends (ADR-107; was quarantined).
        pytest.param("known_no_effect", "access", "suspended", id="access"),
        pytest.param("known_no_effect", "policy", "suspended", id="policy"),
        pytest.param("known_no_effect", "budget", "dead_letter", id="budget"),
        pytest.param("known_no_effect", "deadline", "dead_letter", id="deadline"),
        pytest.param("known_no_effect", "transient", "retry_wait", id="transient"),
        pytest.param("known_no_effect", "stale_head", "retry_wait", id="stale-head"),
    ],
)
def test_each_failure_class_has_its_contract_outcome(
    effect: str, failure: str | None, state: str
) -> None:
    """No automatic retry of meaning or rights failures; unknown effects hold."""
    assert nxt(effect, failure).state == state


def test_retries_are_bounded_by_attempts_and_the_deadline() -> None:
    """Five attempts include the first; a delay that would pass the deadline stops."""
    assert nxt("known_no_effect", "transient", used=5).state == "dead_letter"
    late = DEADLINE - timedelta(seconds=1)
    assert nxt("known_no_effect", "transient", used=2, now=late).state == "dead_letter"


def test_full_jitter_and_a_valid_retry_after() -> None:
    """Delay is Uniform(0, min(60, 2**(n-1))) and never earlier than Retry-After."""
    assert retry_delay(1, uniform_max) == 1.0
    assert retry_delay(4, uniform_max) == 8.0
    assert retry_delay(9, uniform_max) == 60.0
    assert nxt(
        "known_no_effect", "transient", used=1, retry_after=30
    ).next_attempt_at == T0 + timedelta(seconds=30)
    with refused("invalid_outcome"):
        nxt("known_no_effect", "transient", retry_after=-1)


def test_success_needs_an_actual_effect() -> None:
    """A success without a committed or observed effect is refused, not recorded."""
    with refused("invalid_outcome"):
        nxt("not_started", None)


def test_a_completed_effect_with_a_failure_class_is_refused() -> None:
    """A committed or observed effect is never classified as a failed, retryable attempt."""
    for effect in ("committed", "observed_complete"):
        with refused("invalid_outcome"):
            nxt(effect, "transient")


# --- repair round (ADR-107) ----------------------------------------------------------------------


@pytest.mark.parametrize("effect", ["committed", "observed_complete", "known_no_effect"])
def test_unknown_effect_belongs_only_to_an_unknown_handoff(effect: str) -> None:
    """A completed or known-absent effect labelled ``unknown_effect`` is contradictory and
    refused: it must never reach a hold after its reservation was settled."""
    with refused("invalid_outcome"):
        nxt(effect, "unknown_effect")


@pytest.mark.parametrize(
    "bad", [float("nan"), float("inf"), -1, -0.5, True, "30"], ids=repr
)
def test_an_invalid_retry_after_is_a_typed_refusal(bad: object) -> None:
    """A Retry-After that is not a finite non-negative number is refused (never an
    ``OverflowError`` or a comparison with NaN)."""
    with refused("invalid_outcome"):
        nxt("known_no_effect", "transient", retry_after=bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("huge", [1e300, 10**400, 10**12], ids=["1e300", "10**400", "10**12"])
def test_a_retry_after_past_the_deadline_is_a_dead_letter(huge: float) -> None:
    """Waiting past the deadline stops, whatever the size of the Retry-After."""
    assert nxt("known_no_effect", "transient", retry_after=huge).state == "dead_letter"


@pytest.mark.parametrize("draw", [-5.0, float("nan"), 1e9])
def test_the_jitter_source_is_clamped_into_its_interval(draw: float) -> None:
    """A jitter source outside ``[0, high]`` is clamped (NaN waits the longest delay)."""
    delay = retry_delay(4, lambda low, high: draw)
    assert 0.0 <= delay <= 8.0
    assert delay == (0.0 if draw < 0 else 8.0)


def test_reclaim_is_allowed_exactly_at_the_lease_expiry() -> None:
    """At ``lease_until`` the holder is expired (it can no longer commit) and the claim can be
    reclaimed; a microsecond earlier it cannot."""
    cancel = CancellationScope("c", 0, False)
    lease = LeaseScope("s", "k", None, 0, None, "idle", "c", 0).claim(
        "j", T0, 10, DEADLINE, cancel
    )
    until = lease.lease_until
    assert until is not None
    with refused("lease_unexpired"):
        lease.reclaim(until - timedelta(microseconds=1))
    lease.require_current("j", lease.fence, until - timedelta(microseconds=1), cancel)
    with refused("lease_expired"):
        lease.require_current("j", lease.fence, until, cancel)
    assert lease.reclaim(until).fence == lease.fence + 1
