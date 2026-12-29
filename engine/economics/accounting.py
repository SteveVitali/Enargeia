"""All-in actual accounting: attempts, effects, payments and physical-person work kept apart.

The F201 models (``attempts``, ``cash``, ``model``, ``human``, ``utility``) and money rules, exactly
(``Fraction`` inside, ``Decimal`` out; never a float):

* **Attempts** (``attempt_totals``). Every attempt is counted once whatever its outcome (failed,
  cancelled, retried, rejected, unknown, a child of another); logical effects are deduplicated
  separately by ``effect_key``. Each attempt keeps its own cost and original currency; an attempt
  of unknown cost makes that currency's attempt total unknown. An unresolved attempt
  (``outcome_unknown``/``unsettled``) with no known cost reserves its maximum admitted exposure,
  shown separately from spent; without a stated maximum the exposure is unknown, never zero.
* **Model cost** (``model_cost``). Noncached input, cached input and output tokens are disjoint
  counts, each at its own effective-dated price (the price whose interval holds the attempt's
  instant), plus tool calls and browser seconds, for every attempt including rejected ones. A
  missing price or count makes that attempt's model cost unknown.
* **Cash** (``cash_report``). One payment once: entries are keyed by their payment event (a
  repeated event with the same content is the same payment; a different one is
  ``payment_conflict``). Only ``paid``/``reconciled`` outflows and refunds are paid cash, in the
  UTC month they were paid; committed cash is separate; an estimated, unknown or disputed entry
  makes the whole cost unknown; a paid entry without a paid instant is in no month. Recurring and
  one-off cash are shown apart. Each reporting view (source, product, …) allocates every payment
  once with non-negative weights summing to exactly one; a view never adds to the company total.
* **Currencies** never add without an explicit dated conversion policy (``convert_subtotals``),
  which names its rate, date and fee; a missing policy leaves the converted total unknown.
* **Work** (``work_hours``). Hours are the union of one physical person's actual intervals (an
  overlap counts once); an open interval makes that person's hours unknown; agent wall time is
  reported apart and is never founder work. Paid labour is cash (a cash entry), never derived
  from hours; a noncash valuation is a separate figure only when a value per hour is stated.
* **Whole cost and cost per useful result** (``whole_cost``, ``cost_per_correct_useful``). An
  unpriced required category makes the whole cost unknown and a numeric subtotal names its
  exclusions; a cost per correct useful result needs a known single-currency whole cost and an
  independently verified positive count (zero: ``zero_denominator``; unverified or self-reported:
  ``denominator_unverified``).

See ADR-250.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from .documents import EconomicsRefusal, Number
from .scenarios import exact_decimal
from .vocabulary import (
    ATTEMPT_STATES,
    CASH_DIRECTIONS,
    CASH_STATUSES,
    PAID_STATUSES,
    UNRESOLVED_ATTEMPTS,
)


def _fraction(value: Number, what: str) -> Fraction:
    if type(value) not in (int, Decimal) or (type(value) is Decimal and not value.is_finite()):
        raise EconomicsRefusal("invalid", f"{what}_not_exact")
    return Fraction(value)


def _out(value: Fraction) -> Decimal:
    found = exact_decimal(value)
    if found is None:  # sums and products of finite decimals always terminate
        raise EconomicsRefusal("invalid", "inexact_amount")
    return found


@dataclass(frozen=True, slots=True)
class Money:
    """An exact amount in one currency (its major unit)."""

    amount: Decimal | int
    currency: str

    def __post_init__(self) -> None:
        _fraction(self.amount, "amount")
        if type(self.currency) is not str or not self.currency:
            raise EconomicsRefusal("invalid", "currency_required")


# --- attempts ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AttemptCost:
    """One attempt: its identity, task, logical effect, outcome and parent, its cost (``None``:
    unknown) in its original currency (``None``: unknown too), and for an unresolved attempt its
    maximum admitted exposure (``None``: unknown)."""

    attempt_id: str
    task_id: str
    effect_key: str | None
    state: str
    cost: Decimal | int | None
    currency: str | None
    parent_attempt_id: str | None = None
    max_exposure: Money | None = None

    def __post_init__(self) -> None:
        if self.state not in ATTEMPT_STATES:
            raise EconomicsRefusal("invalid", "attempt_state")
        if self.cost is not None and self.currency is None:
            raise EconomicsRefusal("invalid", "currency_required")


@dataclass(frozen=True, slots=True)
class AttemptTotals:
    """``attempts`` (every attempt once), ``logical_effects`` (distinct effect keys), the known
    spent per original currency, the currencies whose total an unknown attempt cost leaves
    unknown (``None`` among them: an attempt of unknown currency), the unknown-cost attempts,
    reserved exposure per currency and whether an unresolved attempt's exposure is unknown."""

    attempts: int
    logical_effects: int
    known_spent: Mapping[str, Decimal]
    incomplete_currencies: frozenset[str | None]
    unknown_cost_attempts: tuple[str, ...]
    reserved: Mapping[str, Decimal]
    exposure_unknown: bool

    @property
    def spent_complete(self) -> bool:
        return not self.unknown_cost_attempts


def attempt_totals(attempts: Sequence[AttemptCost]) -> AttemptTotals:
    """Count every attempt once and deduplicate effects separately (module docstring)."""
    ids: set[str] = set()
    effects: set[str] = set()
    spent: dict[str, Fraction] = {}
    reserved: dict[str, Fraction] = {}
    unknown: list[str] = []
    incomplete: set[str | None] = set()
    exposure_unknown = False
    for attempt in attempts:
        if attempt.attempt_id in ids:
            raise EconomicsRefusal("invalid", "attempt_repeated")
        ids.add(attempt.attempt_id)
        if attempt.parent_attempt_id == attempt.attempt_id:
            raise EconomicsRefusal("invalid", "attempt_own_parent")
        if attempt.effect_key is not None:
            effects.add(attempt.effect_key)
        if attempt.cost is not None:
            assert attempt.currency is not None
            _add(spent, attempt.currency, _fraction(attempt.cost, "cost"))
            continue
        unknown.append(attempt.attempt_id)
        incomplete.add(attempt.currency)
        if attempt.state in UNRESOLVED_ATTEMPTS:
            if attempt.max_exposure is None:
                exposure_unknown = True
            else:
                e = attempt.max_exposure
                _add(reserved, e.currency, _fraction(e.amount, "exposure"))
    missing = {p for p in (a.parent_attempt_id for a in attempts) if p is not None} - ids
    if missing:
        raise EconomicsRefusal("invalid", "parent_attempt_missing")
    return AttemptTotals(
        len(ids),
        len(effects),
        {c: _out(v) for c, v in sorted(spent.items())},
        frozenset(incomplete),
        tuple(unknown),
        {c: _out(v) for c, v in sorted(reserved.items())},
        exposure_unknown,
    )


# --- model cost --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ModelPrice:
    """Effective-dated model prices in one currency, per ``token_unit`` tokens; each price is its
    stated value (``None``: unknown) and ``basis`` says where it came from."""

    effective_from: datetime
    effective_until: datetime | None
    currency: str
    token_unit: int
    noncached_input: Decimal | int | None
    cached_input: Decimal | int | None
    output: Decimal | int | None
    tool_call: Decimal | int | None
    browser_second: Decimal | int | None
    basis: Literal["quoted", "actual", "scenario"]

    def holds(self, moment: datetime) -> bool:
        return self.effective_from <= moment and (
            self.effective_until is None or moment < self.effective_until
        )


@dataclass(frozen=True, slots=True)
class ModelUsage:
    """One attempt's model usage: disjoint noncached-input, cached-input and output tokens, tool
    calls and browser seconds (``None``: unreported)."""

    attempt_id: str
    at: datetime
    noncached_input_tokens: int | None
    cached_input_tokens: int | None
    output_tokens: int | None
    tool_calls: int | None
    browser_seconds: int | None
    rejected: bool = False


@dataclass(frozen=True, slots=True)
class ModelCost:
    per_attempt: Mapping[str, Money | None]
    subtotals: Mapping[str, Decimal]
    unknown_attempts: tuple[str, ...]


def _price(prices: Sequence[ModelPrice], moment: datetime) -> ModelPrice | None:
    held = [p for p in prices if p.holds(moment)]
    if len(held) > 1:
        raise EconomicsRefusal("invalid", "prices_overlap")
    return held[0] if held else None


def model_cost(usages: Sequence[ModelUsage], prices: Sequence[ModelPrice]) -> ModelCost:
    """Every attempt's model cost at its effective price, rejected ones included."""
    per: dict[str, Money | None] = {}
    sums: dict[str, Fraction] = {}
    unknown: list[str] = []
    for usage in usages:
        if usage.attempt_id in per:
            raise EconomicsRefusal("invalid", "attempt_repeated")
        price = _price(prices, usage.at)
        terms = (
            (usage.noncached_input_tokens, None if price is None else price.noncached_input, True),
            (usage.cached_input_tokens, None if price is None else price.cached_input, True),
            (usage.output_tokens, None if price is None else price.output, True),
            (usage.tool_calls, None if price is None else price.tool_call, False),
            (usage.browser_seconds, None if price is None else price.browser_second, False),
        )
        total: Fraction | None = Fraction(0)
        for count, unit_price, per_token in terms:
            if count is None or unit_price is None or price is None:
                # An unused dimension (count 0) costs nothing whatever its price.
                if count == 0:
                    continue
                total = None
                break
            if type(count) is not int or count < 0:
                raise EconomicsRefusal("invalid", "usage_count")
            value = Fraction(count) * _fraction(unit_price, "price")
            assert total is not None
            total += value / price.token_unit if per_token else value
        if total is None or price is None:
            per[usage.attempt_id] = None
            unknown.append(usage.attempt_id)
            continue
        per[usage.attempt_id] = Money(_out(total), price.currency)
        sums[price.currency] = sums.get(price.currency, Fraction(0)) + total
    return ModelCost(per, {c: _out(v) for c, v in sorted(sums.items())}, tuple(unknown))


# --- cash --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CashEntry:
    """One invoice line or payment event (G6 ``CashEntry``): amount ``None`` is unknown, weights
    per reporting view (``{"source": {"s1": 0.4, ...}}``) must each sum to exactly one."""

    entry_id: str
    payment_event_id: str | None
    direction: str
    category: str
    amount: Money | None
    status: str
    paid_at: datetime | None
    recurring: bool
    allocations: Mapping[str, Mapping[str, Decimal | int]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.direction not in CASH_DIRECTIONS:
            raise EconomicsRefusal("invalid", "cash_direction")
        if self.status not in CASH_STATUSES:
            raise EconomicsRefusal("invalid", "cash_status")


@dataclass(frozen=True, slots=True)
class CashReport:
    """Paid company cash per currency (each payment once), committed cash, paid-month cash
    (``YYYY-MM`` → currency → amount) split recurring/one-off, entries paid with no instant, the
    unknown entries, and each view's allocation (view → key → currency → amount)."""

    company_paid: Mapping[str, Decimal]
    committed: Mapping[str, Decimal]
    paid_months: Mapping[str, Mapping[str, Mapping[str, Decimal]]]
    unplaced: tuple[str, ...]
    unknown_entries: tuple[str, ...]
    views: Mapping[str, Mapping[str, Mapping[str, Decimal]]]

    @property
    def whole_known(self) -> bool:
        return not self.unknown_entries


def _weights(entry: CashEntry) -> dict[str, dict[str, Fraction]]:
    out: dict[str, dict[str, Fraction]] = {}
    for view, weights in entry.allocations.items():
        fractions = {key: _fraction(w, "weight") for key, w in weights.items()}
        if any(w < 0 for w in fractions.values()) or sum(fractions.values()) != 1:
            raise EconomicsRefusal("invalid", "allocation_weights")
        out[view] = fractions
    return out


def _add(target: dict[str, Fraction], currency: str, amount: Fraction) -> None:
    target[currency] = target.get(currency, Fraction(0)) + amount


def cash_report(entries: Sequence[CashEntry], *, views: Iterable[str] = ()) -> CashReport:
    """The paid-month and allocation views of ``entries`` (module docstring). Each name in
    ``views`` must be allocated by every paid entry (``allocation_missing``)."""
    required = tuple(views)
    by_event: dict[str, CashEntry] = {}
    kept: list[CashEntry] = []
    for entry in entries:
        key = entry.payment_event_id
        if key is not None and key in by_event:
            if by_event[key] != entry:
                raise EconomicsRefusal("conflict", "payment_conflict")
            continue  # the same payment, once
        if key is not None:
            by_event[key] = entry
        kept.append(entry)
    paid: dict[str, Fraction] = {}
    committed: dict[str, Fraction] = {}
    months: dict[str, dict[str, dict[str, Fraction]]] = {}
    view_totals: dict[str, dict[str, dict[str, Fraction]]] = {v: {} for v in required}
    unplaced, unknown = [], []
    for entry in kept:
        if entry.direction == "inflow":
            continue  # a receipt, not a cost
        if entry.amount is None or entry.status in ("estimated", "unknown", "disputed"):
            unknown.append(entry.entry_id)
            continue
        sign = -1 if entry.direction == "refund" else 1
        amount = sign * _fraction(entry.amount.amount, "amount")
        currency = entry.amount.currency
        if entry.status == "committed":
            _add(committed, currency, amount)
            continue
        assert entry.status in PAID_STATUSES
        _add(paid, currency, amount)
        if entry.paid_at is None:
            unplaced.append(entry.entry_id)
        else:
            month = entry.paid_at.astimezone(UTC).strftime("%Y-%m")
            kind = "recurring" if entry.recurring else "oneoff"
            _add(months.setdefault(month, {}).setdefault(kind, {}), currency, amount)
        weights = _weights(entry)
        for view in required:
            if view not in weights:
                raise EconomicsRefusal("invalid", "allocation_missing")
            for key, weight in weights[view].items():
                _add(view_totals[view].setdefault(key, {}), currency, amount * weight)

    def done(values: Mapping[str, Fraction]) -> dict[str, Decimal]:
        return {c: _out(v) for c, v in sorted(values.items())}

    return CashReport(
        done(paid),
        done(committed),
        {m: {k: done(v) for k, v in sorted(kinds.items())} for m, kinds in sorted(months.items())},
        tuple(unplaced),
        tuple(unknown),
        {v: {k: done(c) for k, c in sorted(keys.items())} for v, keys in view_totals.items()},
    )


@dataclass(frozen=True, slots=True)
class ConversionPolicy:
    """An explicit dated conversion of one currency into another, with its fee treatment."""

    source: str
    target: str
    rate: Decimal | int
    as_of: datetime
    fee: Decimal | int


@dataclass(frozen=True, slots=True)
class Converted:
    """A converted total (``None``: a currency had no policy) and the policies it used."""

    target: str
    total: Decimal | None
    used: tuple[ConversionPolicy, ...]
    missing: tuple[str, ...]


def convert_subtotals(
    subtotals: Mapping[str, Decimal], target: str, policies: Sequence[ConversionPolicy]
) -> Converted:
    """One total in ``target`` only through an explicit policy per foreign currency."""
    total = Fraction(0)
    used, missing = [], []
    for currency, amount in sorted(subtotals.items()):
        if currency == target:
            total += _fraction(amount, "amount")
            continue
        found = [p for p in policies if p.source == currency and p.target == target]
        if len(found) != 1:
            missing.append(currency)
            continue
        policy = found[0]
        total += _fraction(amount, "amount") * _fraction(policy.rate, "rate") + _fraction(
            policy.fee, "fee"
        )
        used.append(policy)
    return Converted(target, None if missing else _out(total), tuple(used), tuple(missing))


# --- work --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class WorkInterval:
    """One actual interval of work: a physical person's (``actor_kind`` ``person``) or an
    agent's; ``end`` ``None`` is an open, unknown interval."""

    work_id: str
    actor_id: str
    actor_kind: Literal["person", "agent"]
    start: datetime
    end: datetime | None
    paid: bool


@dataclass(frozen=True, slots=True)
class WorkHours:
    """Each person's seconds (the union of their intervals; ``None``: unknown), the unpaid
    (founder) seconds, and agent seconds reported apart."""

    person_seconds: Mapping[str, Decimal | None]
    unpaid_person_seconds: Decimal | None
    agent_seconds: Decimal | None


def _union_seconds(intervals: Sequence[tuple[datetime, datetime]]) -> Fraction:
    total = Fraction(0)
    current_start: datetime | None = None
    current_end: datetime | None = None
    for start, end in sorted(intervals):
        if current_end is None or start > current_end:
            if current_start is not None and current_end is not None:
                total += _seconds(current_end - current_start)
            current_start, current_end = start, end
        elif end > current_end:
            current_end = end
    if current_start is not None and current_end is not None:
        total += _seconds(current_end - current_start)
    return total


def work_hours(intervals: Sequence[WorkInterval]) -> WorkHours:
    """Physical-person hours counted once per interval union (module docstring)."""
    seen: set[str] = set()
    spans: dict[tuple[str, str, bool], list[tuple[datetime, datetime]]] = {}
    open_actors: set[tuple[str, str, bool]] = set()
    for interval in intervals:
        if interval.work_id in seen:
            raise EconomicsRefusal("invalid", "work_repeated")
        seen.add(interval.work_id)
        key = (interval.actor_kind, interval.actor_id, interval.paid)
        if interval.end is None:
            open_actors.add(key)
            continue
        if interval.end < interval.start:
            raise EconomicsRefusal("invalid", "interval_reversed")
        spans.setdefault(key, []).append((interval.start, interval.end))
    people: dict[str, Decimal | None] = {}
    unpaid: Fraction | None = Fraction(0)
    agents: Fraction | None = Fraction(0)
    actors = sorted({(k[0], k[1]) for k in (*spans, *open_actors)})
    for kind, actor in actors:
        both = [s for paid in (True, False) for s in spans.get((kind, actor, paid), [])]
        is_open = any((kind, actor, paid) in open_actors for paid in (True, False))
        seconds = None if is_open else _union_seconds(both)
        if kind == "agent":
            agents = None if agents is None or seconds is None else agents + seconds
            continue
        people[actor] = None if seconds is None else _out(seconds)
        own = spans.get((kind, actor, False), [])
        if (kind, actor, False) in open_actors:
            unpaid = None
        elif unpaid is not None:
            unpaid += _union_seconds(own)
    return WorkHours(
        people,
        None if unpaid is None else _out(unpaid),
        None if agents is None else _out(agents),
    )


def noncash_valuation(seconds: Decimal | None, value_per_hour: Money | None) -> Money | None:
    """A separate hypothetical valuation of unpaid hours; never added to cash."""
    if seconds is None or value_per_hour is None:
        return None
    hours = _fraction(seconds, "seconds") / 3600
    found = exact_decimal(hours * _fraction(value_per_hour.amount, "value"))
    return None if found is None else Money(found, value_per_hour.currency)


# --- whole cost and cost per useful result -----------------------------------------------------


@dataclass(frozen=True, slots=True)
class WholeCost:
    """A known subtotal per currency, its exclusions, and the whole (``None``: unknown)."""

    known_subtotals: Mapping[str, Decimal]
    exclusions: tuple[str, ...]
    whole: Mapping[str, Decimal] | None


def whole_cost(known: Mapping[str, Decimal], unpriced: Sequence[str]) -> WholeCost:
    """The whole cost is known only when no required category is unpriced."""
    exclusions = tuple(unpriced)
    return WholeCost(dict(known), exclusions, None if exclusions else dict(known))


@dataclass(frozen=True, slots=True)
class UsefulDenominator:
    """A correct-useful count and its basis: only ``independent`` (resolved independent truth, an
    evaluation owner's readout) counts; ``self_reported`` and ``unverified`` never do."""

    count: int | None
    basis: Literal["independent", "self_reported", "unverified"]
    readout_ref: Mapping[str, str] | None = None


@dataclass(frozen=True, slots=True)
class PerUseful:
    value: Decimal | None
    currency: str | None
    reason: str | None


def cost_per_correct_useful(cost: WholeCost, useful: UsefulDenominator | None) -> PerUseful:
    """The cost per correct useful result, or ``None`` with its reason (module docstring)."""
    if useful is None or useful.count is None:
        return PerUseful(None, None, "denominator_unknown")
    if useful.basis != "independent" or useful.readout_ref is None:
        return PerUseful(None, None, "denominator_unverified")
    if useful.count == 0:
        return PerUseful(None, None, "zero_denominator")
    if cost.whole is None:
        return PerUseful(None, None, "whole_cost_unknown")
    if len(cost.whole) != 1:
        return PerUseful(None, None, "currencies_not_added")
    ((currency, amount),) = cost.whole.items()
    value = exact_decimal(_fraction(amount, "amount") / useful.count)
    if value is None:
        return PerUseful(None, currency, "inexact_ratio")
    return PerUseful(value, currency, None)


def _seconds(span: timedelta) -> Fraction:
    return Fraction(span.days * 86400 + span.seconds) + Fraction(span.microseconds, 10**6)
