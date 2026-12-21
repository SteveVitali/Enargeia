"""One cumulative root ledger bounds every attempt, retry, restart and child of a logical job."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.execution import (
    AUTHORITY_TO_INCREASE,
    MAX_OUTSTANDING_RESERVATIONS,
    ExecutionRefusal,
    RootLedger,
    Usage,
    scoped_ref,
    settles_held,
)
from tests.support.execution import T0, attempt, limits

NOW = T0 + timedelta(hours=1)


def ledger(**counts: int) -> RootLedger:
    return RootLedger("ledger-1", "job-1", limits(**counts), opened_at=NOW)


def refused(code: str):  # type: ignore[no-untyped-def]
    return pytest.raises(ExecutionRefusal, match=f"^{code}")


def test_spent_plus_reserved_never_exceeds_the_approved_limits() -> None:
    """A reservation that would push spent + reserved past a cap is refused, unchanged."""
    book = ledger(requests=3).reserve("a1", attempt(requests=2), NOW)
    with refused("budget_exhausted"):
        book.reserve("a2", attempt(requests=2), NOW)
    assert book.remaining().counts["requests"] == 1


def test_a_reservation_survives_a_restart_and_bounds_the_next(  # G4-JOB-05
) -> None:
    """A reserved call whose worker crashed keeps its reservation; the next fits only what is
    left (a rebuilt ledger from the stored columns gives the same answer)."""
    book = ledger(attempts=2, requests=5).reserve("a1", attempt(requests=4), NOW)
    stored = book.to_json()
    rebuilt = RootLedger(
        book.ledger_id,
        book.root_job_id,
        book.limits,
        Usage.from_json(stored["cumulative_spent"]),  # type: ignore[arg-type]
        {k: Usage.from_json(v) for k, v in stored["outstanding_reserved"].items()},  # type: ignore[attr-defined]
        frozenset(stored["unknown_reservations"]),  # type: ignore[arg-type]
        opened_at=book.opened_at,
    )
    assert rebuilt.reserved == book.reserved
    with refused("budget_exhausted"):
        rebuilt.reserve("a2", attempt(requests=2), NOW)
    rebuilt.reserve("a2", attempt(requests=1), NOW)


def test_hidden_retries_and_children_debit_the_same_root(  # G4-JOB-06
) -> None:
    """A new attempt ID or a child charge cannot reset the counters: every one counts."""
    book = ledger(attempts=2, child_jobs=1)
    book = book.reserve("a1", attempt(), NOW).settle("a1", "known_no_effect", attempt(), NOW)
    book = book.reserve("a2-sdk-retry", attempt(), NOW)
    with refused("budget_exhausted"):
        book.reserve("a3-new-id", attempt(), NOW)
    book = book.charge("child:c1", Usage.of(child_jobs=1), NOW)
    with refused("budget_exhausted"):
        book.charge("child:c2", Usage.of(child_jobs=1), NOW)


def test_a_known_failure_releases_only_its_own_reservation() -> None:
    """``known_no_effect`` spends the actual use and frees the rest of that reservation only."""
    book = ledger().reserve("a1", attempt(requests=4), NOW).reserve("a2", attempt(requests=3), NOW)
    book = book.settle("a1", "known_no_effect", attempt(requests=1), NOW)
    assert book.spent.counts["requests"] == 1
    assert book.reserved.counts["requests"] == 3
    assert set(book.reservations) == {"a2"}


def test_an_unknown_outcome_keeps_its_whole_reservation_until_reconciled() -> None:
    """``handoff_unknown`` keeps the maximum reserved and the ledger unresolved; only a later
    known settlement releases it."""
    book = ledger().reserve("a1", attempt(requests=4), NOW)
    book = book.settle("a1", "handoff_unknown", None, NOW)
    assert book.certainty == "unresolved"
    assert book.reserved.counts["requests"] == 4 and book.unknown == {"a1"}
    book = book.settle("a1", "committed", attempt(requests=2), NOW)
    assert book.certainty == "known" and book.spent.counts["requests"] == 2


def test_actual_use_cannot_exceed_its_reservation() -> None:
    """Settling more than the worst-case reservation is refused (no retroactive overspend)."""
    book = ledger().reserve("a1", attempt(requests=1), NOW)
    with refused("budget_inconsistent"):
        book.settle("a1", "committed", attempt(requests=2), NOW)


@pytest.mark.parametrize(
    ("caps", "amount", "code"),
    [
        pytest.param(
            {}, Usage.of(attempts=1, cash_minor_units=None), "cash_unbounded", id="unknown-cash"
        ),
        pytest.param(
            {}, Usage.of(attempts=1, cash_minor_units=1), "cash_cap_unset", id="no-cash-cap"
        ),
        pytest.param(
            {"cash_minor_units": 5, "cash_currency": "USD"},
            Usage.of(attempts=1, cash_minor_units=6),
            "budget_exhausted",
            id="over-cash-cap",
        ),
    ],
)
def test_unknown_or_unauthorized_cash_blocks_a_paid_call(  # G4-JOB-25
    caps: dict[str, object], amount: Usage, code: str
) -> None:
    """An unknown cash maximum or price blocks the call; a cap is a currency and an amount."""
    book = RootLedger("l", "j", limits(**caps), opened_at=NOW)  # type: ignore[arg-type]
    with refused(code):
        book.reserve("a1", amount, NOW)


def test_cash_needs_a_currency_and_an_amount_together() -> None:
    """An amount without a currency (or the reverse) is not an authorized cash cap."""
    with refused("invalid_budget"):
        limits(cash_minor_units=5)


def test_expired_limits_admit_nothing() -> None:
    """After ``expires_at`` the root is exhausted and refuses every reservation."""
    book = RootLedger("l", "j", limits(expires_at=NOW), opened_at=NOW)
    assert book.state(NOW) == "exhausted"
    with refused("budget_expired"):
        book.reserve("a1", attempt(), NOW)


def test_the_root_is_exhausted_when_no_attempt_fits() -> None:
    """``admitted`` while an attempt still fits; ``exhausted`` once the attempts are used."""
    book = ledger(attempts=1)
    assert book.state(NOW) == "admitted"
    assert book.reserve("a1", attempt(), NOW).state(NOW) == "exhausted"


def test_nothing_can_raise_the_approved_limits() -> None:
    """The ledger has no increase operation and the contract's authority flag is false."""
    assert AUTHORITY_TO_INCREASE is False
    assert not [name for name in dir(RootLedger) if "increase" in name or "raise" in name]


def test_a_reservation_identifier_is_never_reused() -> None:
    """Re-reserving a settled or outstanding identifier is refused, so a retry cannot replay."""
    book = ledger().reserve("a1", attempt(), NOW)
    with refused("reservation_exists"):
        book.reserve("a1", attempt(), NOW)


@pytest.mark.parametrize(
    "counts",
    [
        pytest.param({"attempts": -1}, id="negative"),
        pytest.param({"attempts": True}, id="boolean"),
        pytest.param({"attempts": 1.0}, id="float"),
    ],
)
def test_counts_are_non_negative_integers(counts: dict[str, object]) -> None:
    """A count that is negative, boolean or fractional is refused."""
    with refused("invalid_budget"):
        Usage.of(**counts)  # type: ignore[arg-type]


def test_a_naive_expiry_is_refused() -> None:
    """Times are timezone-aware instants, never naive values."""
    with refused("invalid_time"):
        replace(limits(), expires_at=T0.replace(tzinfo=None))


# --- repair round (ADR-107) ----------------------------------------------------------------------

SETTLED_OUTCOMES = ("known_no_effect", "committed", "observed_complete")


@pytest.mark.parametrize("effect", SETTLED_OUTCOMES)
@pytest.mark.parametrize("reported", [0, 1])
def test_a_settled_attempt_always_spends_its_reserved_attempt(effect: str, reported: int) -> None:
    """An attempt is charged at dispatch: whatever usage the outcome reports, settling spends
    exactly the reserved attempt, so a known pre-handoff failure refunds none."""
    book = ledger(attempts=3, requests=5)
    for n in range(1, 4):
        reported_use = Usage.of(attempts=reported, requests=1)
        book = book.reserve(f"a{n}", attempt(requests=2), NOW)
        book = book.settle(f"a{n}", effect, reported_use, NOW)  # type: ignore[arg-type]
        assert book.spent.counts["attempts"] == n
        assert book.spent.counts["requests"] == n
    with refused("budget_exhausted"):
        book.reserve("a4", attempt(), NOW)


def test_zero_reported_usage_cannot_recycle_one_attempt() -> None:
    """With one approved attempt, a known failure reporting zero usage leaves none: the next
    attempt (another retry or a child) is refused, never twenty."""
    book = ledger(attempts=1).reserve("a1", attempt(), NOW)
    book = book.settle("a1", "known_no_effect", Usage.of(), NOW)
    assert book.spent.counts["attempts"] == 1
    assert book.state(NOW) == "exhausted"
    with refused("budget_exhausted"):
        book.reserve("c1", attempt(), NOW)


def test_the_approved_wall_time_bounds_the_root() -> None:
    """``wall_seconds`` (900 in the fixture) run from the root's opening: at the end the root
    is exhausted and refuses reservations; just before it, it admits."""
    book = ledger()
    end = NOW + timedelta(seconds=900)
    assert book.wall_ends_at == end
    assert book.state(end - timedelta(microseconds=1)) == "admitted"
    book.reserve("a1", attempt(), end - timedelta(microseconds=1))
    assert book.state(end) == "exhausted"
    with refused("budget_exhausted"):
        book.reserve("a1", attempt(), end)


def test_a_wall_time_past_the_expiry_ends_at_the_expiry() -> None:
    """A wall time longer than the approval ends at ``expires_at`` (no overflow)."""
    approved = replace(limits(), wall_seconds=10**18)
    book = RootLedger("l", "j", approved, opened_at=NOW)
    assert book.wall_ends_at == approved.expires_at


def test_outstanding_reservations_are_bounded_so_unknowns_stay_within_100() -> None:
    """At most 100 reservations are outstanding (G4 ``unknown_reservations`` maxItems 100): the
    next is refused and the root reads exhausted, so the unknown list can never exceed it."""
    assert MAX_OUTSTANDING_RESERVATIONS == 100
    book = ledger(attempts=500)
    for n in range(100):
        book = book.reserve(f"a{n}", attempt(), NOW).settle(f"a{n}", "handoff_unknown", None, NOW)
    assert len(book.unknown) == 100
    assert book.state(NOW) == "exhausted"
    with refused("budget_exhausted"):
        book.reserve("a100", attempt(), NOW)
    book = book.settle("a0", "known_no_effect", attempt(), NOW)
    assert book.state(NOW) == "admitted"


def test_state_counts_unresolved_reservations() -> None:
    """An unresolved reservation still holds its attempt: with the last attempt unknown the
    root is exhausted, not admitted (the command layer must not see a false admission)."""
    book = ledger(attempts=2).reserve("a1", attempt(), NOW)
    assert book.state(NOW) == "admitted"
    book = book.reserve("a2", attempt(), NOW).settle("a2", "handoff_unknown", None, NOW)
    assert book.state(NOW) == "exhausted"


def test_state_is_exactly_whether_the_minimum_next_reservation_fits() -> None:
    """``state`` shares ``reserve``'s admission rule: requests exhausted alone still admits a
    one-attempt reservation, attempts exhausted does not, an expired approval does not."""
    book = ledger(attempts=3, requests=1).reserve("a1", attempt(requests=1), NOW)
    assert book.state(NOW) == "admitted"
    book.reserve("a2", attempt(), NOW)
    assert ledger(attempts=0).state(NOW) == "exhausted"


@pytest.mark.parametrize("bad", ["", "x" * 257, None])
def test_a_reservation_identifier_is_bounded(bad: object) -> None:
    """A reservation identifier is 1-256 characters (the G4 reference bound)."""
    with refused("invalid_budget"):
        ledger().reserve(bad, attempt(), NOW)  # type: ignore[arg-type]


class _UsageLike(Usage):
    """A ``Usage`` subclass: never vouches for an actual use."""


@pytest.mark.parametrize(
    ("finding", "actual", "settles"),
    [
        pytest.param("completed", attempt(requests=2), True, id="completed-within"),
        pytest.param("absent", attempt(requests=1), True, id="absent-within"),
        pytest.param("unknown", attempt(requests=1), False, id="unknown-finding"),
        pytest.param("lost", attempt(requests=1), False, id="other-finding"),
        pytest.param("completed", attempt(requests=3), False, id="beyond-reserved"),
        pytest.param("completed", Usage.of(None, attempts=1), False, id="unknown-cash"),
        pytest.param("completed", None, False, id="no-use"),
        pytest.param(
            "completed", _UsageLike(attempt(requests=1).counts), False, id="usage-subclass"
        ),
    ],
)
def test_only_a_known_use_within_the_reservation_settles_a_held_attempt(
    finding: str, actual: object, settles: bool
) -> None:
    """``settles_held`` (ADR-127 §2): a settling finding needs an exact ``Usage`` of known cash
    within the held attempt's reservation; any other finding settles nothing. Pure checks."""
    reservation = scoped_ref("attempt", "job-1", "attempt-1")
    book = ledger().reserve(reservation, attempt(requests=2), NOW)
    assert settles_held(book, "job-1", "attempt-1", finding, actual) is settles
    assert settles_held(book, "job-1", "attempt-2", "completed", attempt()) is False
    assert book.can_settle("no-such-reservation", attempt()) is False
    assert book.reservations == {reservation: attempt(requests=2)}, "changes nothing"


# --- recorded overspend of reconciliation lookups (operator decision B70, ADR-128 §2) ----------

LOOKUP = Usage.of(requests=1)


def test_only_a_lookup_past_the_limit_passes_the_counted_limits_and_it_is_recorded() -> None:
    """``reserve`` still refuses past the requests; ``reserve_past_limit`` admits it, the excess
    is ``past_limit`` exactly (spent and reserved both count), and nothing else fits there."""
    book = ledger(requests=1).reserve("a1", attempt(requests=1), NOW)
    with refused("budget_exhausted"):
        book.reserve("l1", LOOKUP, NOW)
    assert book.past_limit() == Usage.of() and not book.overspent
    assert book.admits_past_limit(LOOKUP, NOW)
    book = book.reserve_past_limit("l1", LOOKUP, NOW)
    assert book.past_limit() == Usage.of(requests=1) and book.overspent
    book = book.settle("l1", "committed", LOOKUP, NOW)
    assert book.spent.counts["requests"] == 1 and book.past_limit() == Usage.of(requests=1)
    book = book.reserve_past_limit("l2", LOOKUP, NOW).settle("l2", "committed", LOOKUP, NOW)
    assert book.past_limit() == Usage.of(requests=2)
    assert book.remaining().counts["requests"] == 0  # clamped, never negative
    with refused("budget_exhausted"):
        book.reserve("a2", attempt(requests=1), NOW)
    assert book.state(NOW) == "admitted"  # an attempt without requests still fits


@pytest.mark.parametrize(
    ("book", "at", "code"),
    [
        pytest.param(ledger(requests=0), NOW + timedelta(seconds=900), "budget_exhausted",
                     id="wall-time"),
        pytest.param(ledger(requests=0), T0 + timedelta(days=3650), "budget_expired",
                     id="expired"),
    ],
)  # fmt: skip
def test_a_lookup_past_the_limit_still_meets_expiry_and_wall_time(
    book: RootLedger, at: object, code: str
) -> None:
    assert not book.admits_past_limit(LOOKUP, at)  # type: ignore[arg-type]
    with refused(code):
        book.reserve_past_limit("l1", LOOKUP, at)  # type: ignore[arg-type]


def test_a_lookup_past_the_limit_still_meets_the_outstanding_bound_and_identity() -> None:
    book = ledger(attempts=500, requests=0)
    for n in range(100):
        book = book.reserve(f"a{n}", attempt(), NOW).settle(f"a{n}", "handoff_unknown", None, NOW)
    with refused("budget_exhausted"):
        book.reserve_past_limit("l1", LOOKUP, NOW)
    fresh = ledger(requests=0).reserve_past_limit("l1", LOOKUP, NOW)
    with refused("reservation_exists"):
        fresh.reserve_past_limit("l1", LOOKUP, NOW)
    for bad in ("", "x" * 257):
        with refused("invalid_budget"):
            fresh.reserve_past_limit(bad, LOOKUP, NOW)


def test_a_lookup_past_the_limit_never_passes_cash() -> None:
    """Cash is never overspent: an unknown amount, no authorized cap, or more than the cap is
    refused as by ``reserve``."""
    capped = RootLedger("l", "j", limits(cash_minor_units=5, cash_currency="USD"), opened_at=NOW)
    with refused("budget_exhausted"):
        capped.reserve_past_limit("l1", Usage.of(cash_minor_units=6, requests=1), NOW)
    with refused("cash_unbounded"):
        capped.reserve_past_limit("l1", Usage.of(cash_minor_units=None, requests=1), NOW)
    with refused("cash_cap_unset"):
        ledger().reserve_past_limit("l1", Usage.of(cash_minor_units=1, requests=1), NOW)
