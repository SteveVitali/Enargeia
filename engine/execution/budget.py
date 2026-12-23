"""The original-root budget ledger: one cumulative ledger per logical root job.

Every attempt, retry, process restart, hidden retry and child job of one logical work debits the
same root ledger, and ``spent + reserved <= approved`` holds in every dimension at every step
(G4 semantic invariants). Values are immutable; each operation returns the next ledger or raises
``ExecutionRefusal`` and changes nothing.

* A reservation is the worst-case usage of one attempt or charge, taken durably before any
  external work. Settling it moves the actual usage (never more than reserved) to ``spent`` and
  releases the rest, except the attempts: an attempt is charged at dispatch (G4 section 4), so
  settling always spends exactly the reserved attempts whatever the reported usage says.
* A known pre-handoff failure (``known_no_effect``) releases only its own reservation; its
  actual usage and its attempt are still spent.
* A root ledger admits a reservation only before its approved expiry, within ``wall_seconds`` of
  its opening and while fewer than ``MAX_OUTSTANDING_RESERVATIONS`` are outstanding (so the
  unknown list never exceeds the G4 bound of 100). ``state`` answers ``admitted`` exactly when the
  minimum next reservation (one attempt) would be admitted now (ADR-107).
* An unknown outcome (``handoff_unknown``) keeps the whole reservation and lists it as unknown
  until reconciliation settles it; timeouts and process exits never prove no effect.
* Cash: an unknown cash maximum (``None``) blocks a paid reservation; a reservation with an
  unknown cash amount is refused outright. Nothing can raise the approved limits: there is no
  increase operation (``authority_to_increase`` is ``false`` in the G4 BudgetLedger).
* The one exception to ``spent + reserved <= approved`` (operator decision B70, ADR-128 §2):
  ``reserve_past_limit`` admits a reconciliation lookup past the counted limits. Every other
  rule still holds for it (expiry, wall time, the outstanding bound and cash, which is never
  passed), and the excess is never hidden: ``past_limit`` is exactly what ``spent + reserved``
  holds above the approved counts, and only that method can make it non-zero. ``remaining``
  is then zero in that dimension, so nothing else is admitted there.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any, Final, Literal

from .refusals import ExecutionRefusal
from .vocabulary import (
    BUDGET_DIMENSIONS,
    CASH_DIMENSION,
    MAX_OUTSTANDING_RESERVATIONS,
    EffectState,
)

Certainty = Literal["known", "unresolved"]
RootState = Literal["admitted", "exhausted"]
AUTHORITY_TO_INCREASE: Final = False


def _count(name: str, value: object) -> int:
    if type(value) is not int or value < 0:
        raise ExecutionRefusal("invalid_budget", f"{name} must be a non-negative integer")
    return value


def _aware(name: str, value: object) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ExecutionRefusal("invalid_time", f"{name} must be a timezone-aware instant")
    return value


@dataclass(frozen=True, slots=True)
class Usage:
    """An amount in every counted dimension plus cash (``None``: unknown cash)."""

    counts: Mapping[str, int]
    cash_minor_units: int | None = 0

    def __post_init__(self) -> None:
        if set(self.counts) != set(BUDGET_DIMENSIONS):
            raise ExecutionRefusal("invalid_budget", "usage must name exactly every dimension")
        counts = {name: _count(name, self.counts[name]) for name in BUDGET_DIMENSIONS}
        object.__setattr__(self, "counts", MappingProxyType(counts))
        if self.cash_minor_units is not None:
            _count(CASH_DIMENSION, self.cash_minor_units)

    @classmethod
    def of(cls, cash_minor_units: int | None = 0, **counts: int) -> Usage:
        """A usage naming only its non-zero dimensions; every other dimension is zero."""
        unknown = set(counts) - set(BUDGET_DIMENSIONS)
        if unknown:
            raise ExecutionRefusal("invalid_budget", f"unknown dimensions {sorted(unknown)}")
        return cls({name: counts.get(name, 0) for name in BUDGET_DIMENSIONS}, cash_minor_units)

    def to_json(self) -> dict[str, int | None]:
        return {**self.counts, CASH_DIMENSION: self.cash_minor_units}

    @classmethod
    def from_json(cls, value: Mapping[str, object]) -> Usage:
        if set(value) != {*BUDGET_DIMENSIONS, CASH_DIMENSION}:
            raise ExecutionRefusal("invalid_budget", "stored usage has other dimensions")
        cash = value[CASH_DIMENSION]
        counts = {name: _count(name, value[name]) for name in BUDGET_DIMENSIONS}
        return cls(counts, None if cash is None else _count(CASH_DIMENSION, cash))


ZERO: Final = Usage.of()
# The least any attempt reserves: the attempt itself (``claim`` requires exactly one).
MIN_NEXT_RESERVATION: Final = Usage.of(attempts=1)


def _add(a: Usage, b: Usage) -> Usage:
    cash = (
        None
        if a.cash_minor_units is None or b.cash_minor_units is None
        else (a.cash_minor_units + b.cash_minor_units)
    )
    return Usage({n: a.counts[n] + b.counts[n] for n in BUDGET_DIMENSIONS}, cash)


def _sub(a: Usage, b: Usage) -> Usage:
    counts = {n: a.counts[n] - b.counts[n] for n in BUDGET_DIMENSIONS}
    cash = (
        None
        if a.cash_minor_units is None or b.cash_minor_units is None
        else (a.cash_minor_units - b.cash_minor_units)
    )
    if min(counts.values()) < 0 or (cash is not None and cash < 0):
        raise ExecutionRefusal("budget_inconsistent", "a release exceeds what was reserved")
    return Usage(counts, cash)


@dataclass(frozen=True, slots=True)
class Limits:
    """The approved finite limits of one root ledger (the G4 ``Limits`` record).

    ``adoption_ref`` names the actual adoption evidence; the kernel never creates one. Cash is
    authorized only as a currency and an amount together; both ``None`` means no paid use.
    """

    counts: Mapping[str, int]
    cash_minor_units: int | None
    cash_currency: str | None
    wall_seconds: int
    adoption_ref: str
    expires_at: datetime

    def __post_init__(self) -> None:
        Usage(self.counts)  # every dimension, each a non-negative integer
        object.__setattr__(self, "counts", MappingProxyType(dict(self.counts)))
        if (self.cash_minor_units is None) != (self.cash_currency is None):
            raise ExecutionRefusal("invalid_budget", "cash needs both a currency and an amount")
        if self.cash_minor_units is not None:
            _count(CASH_DIMENSION, self.cash_minor_units)
        currency = self.cash_currency
        if currency is not None and not (
            type(currency) is str
            and len(currency) == 3
            and currency.isascii()
            and currency.isupper()
        ):
            raise ExecutionRefusal("invalid_budget", "cash_currency must be three capitals")
        if type(self.wall_seconds) is not int or self.wall_seconds < 1:
            raise ExecutionRefusal("invalid_budget", "wall_seconds must be a positive integer")
        if type(self.adoption_ref) is not str or not 1 <= len(self.adoption_ref) <= 256:
            raise ExecutionRefusal("invalid_budget", "limits need an adoption reference")
        _aware("expires_at", self.expires_at)

    @classmethod
    def from_json(cls, value: Mapping[str, Any]) -> Limits:
        """The approved limits of a stored ``G4.Limits`` document body (``to_json``'s inverse)."""
        return cls(
            {name: value[name] for name in BUDGET_DIMENSIONS},
            value[CASH_DIMENSION],
            value["cash_currency"],
            value["wall_seconds"],
            value["adoption_ref"],
            datetime.fromisoformat(value["expires_at"]),
        )

    def to_json(self) -> dict[str, object]:
        return {
            **self.counts,
            CASH_DIMENSION: self.cash_minor_units,
            "cash_currency": self.cash_currency,
            "wall_seconds": self.wall_seconds,
            "adoption_ref": self.adoption_ref,
            "expires_at": self.expires_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class RootLedger:
    """One root ledger: approved limits, cumulative spent and outstanding reservations.

    ``opened_at`` is when the root was admitted (database time); the approved ``wall_seconds``
    run from it.
    """

    ledger_id: str
    root_job_id: str
    limits: Limits
    spent: Usage = ZERO
    reservations: Mapping[str, Usage] = field(default_factory=dict)
    unknown: frozenset[str] = frozenset()
    updated_at: datetime | None = None
    opened_at: datetime = field(kw_only=True)

    def __post_init__(self) -> None:
        object.__setattr__(self, "reservations", MappingProxyType(dict(self.reservations)))
        if not self.unknown <= set(self.reservations):
            raise ExecutionRefusal("budget_inconsistent", "an unknown reservation is missing")
        _aware("opened_at", self.opened_at)

    @property
    def wall_ends_at(self) -> datetime:
        """When the approved wall time ends (never after the approved expiry)."""
        span = self.limits.expires_at - self.opened_at
        if self.limits.wall_seconds >= span.total_seconds():
            return self.limits.expires_at
        return self.opened_at + timedelta(seconds=self.limits.wall_seconds)

    @property
    def reserved(self) -> Usage:
        total = ZERO
        for amount in self.reservations.values():
            total = _add(total, amount)
        return total

    @property
    def certainty(self) -> Certainty:
        return "unresolved" if self.unknown else "known"

    def remaining(self) -> Usage:
        """What can still be reserved in each dimension (cash ``None``: no paid use); zero in a
        dimension already past its limit (``past_limit``)."""
        committed = _add(self.spent, self.reserved)
        counts = {n: max(0, self.limits.counts[n] - committed.counts[n]) for n in BUDGET_DIMENSIONS}
        cap = self.limits.cash_minor_units
        used = committed.cash_minor_units
        cash = None if cap is None or used is None else cap - used
        return Usage(counts, cash)

    def past_limit(self) -> Usage:
        """How far ``spent + reserved`` is above the approved counts in each dimension: the
        recorded overspend of reconciliation lookups admitted past the limit
        (``reserve_past_limit``, operator decision B70), zero everywhere else. Cash is never
        passed (always 0)."""
        committed = _add(self.spent, self.reserved)
        counts = {n: max(0, committed.counts[n] - self.limits.counts[n]) for n in BUDGET_DIMENSIONS}
        return Usage(counts, 0)

    @property
    def overspent(self) -> bool:
        """Whether any dimension is past its approved limit (``past_limit`` is not zero)."""
        return self.past_limit() != ZERO

    def state(self, now: datetime) -> RootState:
        """``admitted`` exactly when the minimum next reservation would be admitted at ``now``
        (every dimension, cash, expiry, wall time and the outstanding bound, with unresolved
        reservations still counted); else ``exhausted``."""
        return "admitted" if self._refusal(MIN_NEXT_RESERVATION, now) is None else "exhausted"

    def reserve(self, reservation_id: str, amount: Usage, now: datetime) -> RootLedger:
        """Reserve ``amount`` durably before external work, or refuse with nothing changed."""
        if type(reservation_id) is not str or not 1 <= len(reservation_id) <= 256:
            raise ExecutionRefusal("invalid_budget", "a reservation needs a 1-256 identifier")
        if reservation_id in self.reservations:
            raise ExecutionRefusal("reservation_exists", "a reservation identifier is never reused")
        refusal = self._refusal(amount, now)
        if refusal is not None:
            raise refusal
        return replace(
            self, reservations={**self.reservations, reservation_id: amount}, updated_at=now
        )

    def reserve_past_limit(self, reservation_id: str, amount: Usage, now: datetime) -> RootLedger:
        """Reserve a reconciliation lookup even past the approved counts (operator decision B70;
        only ``transactions.reserve_lookup`` asked with ``past_limit`` calls it). Every other
        admission rule of ``reserve`` still refuses: expiry, wall time, the outstanding bound,
        unknown or unauthorized cash and any cash above the cap. The excess stays visible as
        ``past_limit``."""
        if type(reservation_id) is not str or not 1 <= len(reservation_id) <= 256:
            raise ExecutionRefusal("invalid_budget", "a reservation needs a 1-256 identifier")
        if reservation_id in self.reservations:
            raise ExecutionRefusal("reservation_exists", "a reservation identifier is never reused")
        refusal = self._refusal(amount, now, counted_limits=False)
        if refusal is not None:
            raise refusal
        return replace(
            self, reservations={**self.reservations, reservation_id: amount}, updated_at=now
        )

    def admits_past_limit(self, amount: Usage, now: datetime) -> bool:
        """Whether ``reserve_past_limit`` would admit ``amount`` at ``now``. Changes nothing."""
        return self._refusal(amount, now, counted_limits=False) is None

    def _refusal(
        self, amount: Usage, now: datetime, *, counted_limits: bool = True
    ) -> ExecutionRefusal | None:
        """Why ``amount`` cannot be reserved at ``now``, or ``None``: the one admission rule
        that ``reserve`` and ``state`` share (``counted_limits`` false: the counted dimensions
        may pass their limits, ``reserve_past_limit``)."""
        if _aware("now", now) >= self.limits.expires_at:
            return ExecutionRefusal("budget_expired", "the approved limits have expired")
        if now >= self.wall_ends_at:
            return ExecutionRefusal("budget_exhausted", "the approved wall time has elapsed")
        if len(self.reservations) >= MAX_OUTSTANDING_RESERVATIONS:
            return ExecutionRefusal(
                "budget_exhausted", f"{MAX_OUTSTANDING_RESERVATIONS} reservations are outstanding"
            )
        if amount.cash_minor_units is None:
            return ExecutionRefusal("cash_unbounded", "an unknown cash maximum blocks the call")
        left = self.remaining()
        if amount.cash_minor_units > 0 and (
            self.limits.cash_minor_units is None or left.cash_minor_units is None
        ):
            return ExecutionRefusal("cash_cap_unset", "no authorized currency and amount")
        over = [
            n for n in BUDGET_DIMENSIONS if counted_limits and amount.counts[n] > left.counts[n]
        ]
        if left.cash_minor_units is not None and amount.cash_minor_units > left.cash_minor_units:
            over.append(CASH_DIMENSION)
        if over:
            return ExecutionRefusal("budget_exhausted", f"exceeds the root limits: {over}")
        return None

    def charge(self, reservation_id: str, amount: Usage, now: datetime) -> RootLedger:
        """Reserve and settle a known completed charge in one step (a child-job charge)."""
        return self.reserve(reservation_id, amount, now).settle(
            reservation_id, "committed", amount, now
        )

    def can_settle(self, reservation_id: str, actual: object) -> bool:
        """Whether ``settle`` accepts ``actual`` as the known use of the outstanding reservation
        ``reservation_id``: an exact ``Usage`` (never a subclass) of known cash, never more than
        reserved in any dimension. Changes nothing."""
        reserved = self.reservations.get(reservation_id)
        if reserved is None or type(actual) is not Usage or actual.cash_minor_units is None:
            return False
        try:
            _sub(reserved, actual)
        except ExecutionRefusal:
            return False
        return True

    def settle(
        self, reservation_id: str, effect: EffectState, actual: Usage | None, now: datetime
    ) -> RootLedger:
        """Settle one reservation with its actual outcome.

        ``handoff_unknown`` keeps the whole reservation as unknown. Every other outcome spends
        ``actual`` (at most the reservation) and releases the rest of that reservation only; the
        reserved attempts are always spent (charged at dispatch, never refunded).
        """
        if reservation_id not in self.reservations:
            raise ExecutionRefusal("reservation_missing", "no such outstanding reservation")
        if effect == "handoff_unknown":
            return replace(self, unknown=self.unknown | {reservation_id}, updated_at=now)
        if effect == "not_started" or actual is None:
            raise ExecutionRefusal("invalid_outcome", "a settled reservation needs its actual use")
        reserved = self.reservations[reservation_id]
        if actual.cash_minor_units is None:
            raise ExecutionRefusal("invalid_outcome", "settle with a known cash amount")
        _sub(reserved, actual)  # actual never exceeds the reservation
        charged = Usage(
            {**actual.counts, "attempts": reserved.counts["attempts"]}, actual.cash_minor_units
        )
        rest = {k: v for k, v in self.reservations.items() if k != reservation_id}
        return replace(
            self,
            spent=_add(self.spent, charged),
            reservations=rest,
            unknown=self.unknown - {reservation_id},
            updated_at=now,
        )

    def to_json(self) -> dict[str, object]:
        """The stored root-ledger columns: cumulative spent, outstanding reservations by
        reference, unknown reservation references and certainty (ADR-106)."""
        return {
            "cumulative_spent": self.spent.to_json(),
            "outstanding_reserved": {k: v.to_json() for k, v in sorted(self.reservations.items())},
            "unknown_reservations": sorted(self.unknown),
            "certainty": self.certainty,
        }
