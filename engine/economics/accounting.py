"""All-in actual accounting: attempts, effects, payments and physical-person work kept apart.

The F201 models (``attempts``, ``cash``, ``model``, ``human``, ``utility``) and money rules, exactly
(``Fraction`` inside, ``Decimal`` out; never a float):

* **Values** (ADR-251 §1, §6). Every amount, price, weight, rate and count is exact: an ``int``
  (never ``bool``) or a finite ``Decimal`` inside the codec bound, never a float; every cost,
  exposure, outflow, price, fee and denominator is non-negative (a refund is its own direction);
  every instant carries a timezone (``instant_naive``). Arithmetic is ``Fraction`` throughout.
* **Attempts** (``attempt_totals``). Every attempt is counted once whatever its outcome (failed,
  cancelled, retried, rejected, unknown, a child of another; a parent cycle is refused);
  logical effects are deduplicated separately by ``effect_key``. Each attempt keeps its own cost
  and original currency; an attempt of unknown cost makes that currency's attempt total unknown.
  An unresolved attempt (``outcome_unknown``/``unsettled``) reserves its maximum admitted
  exposure until reconciled, even when a partial cost of it is known (the partial cost is spent,
  the maximum is reserved and shown apart); without a stated maximum the exposure is unknown,
  never zero, and spent is complete only when no attempt is unresolved.
* **Model cost** (``model_cost``). Noncached input, cached input and output tokens are disjoint
  counts, each at its own effective-dated price (the price whose interval holds the attempt's
  instant, its end exclusive), plus tool calls and browser seconds, for every attempt including
  rejected ones. A missing price or count makes that attempt's model cost unknown. Each attempt
  keeps its price basis (``quoted``/``actual``/``scenario``) and subtotals are per basis, then
  per currency: a scenario-priced cost never adds to an actual-priced one. A null cost names its
  reason (``price_missing``, ``usage_unknown``, ``price_unknown``, or ``non_terminating_decimal``
  for an exact cost no finite decimal equals, which still joins its exact subtotal).
* **Cash** (``cash_report``). One payment once (F201 ``C_paid`` = the sum of unique invoice
  lines/payment events), keyed as G6 ``CashEntry`` and the installed J1 table key it, on the
  invoice line (``entry_id``) and the payment event: one payment may settle several lines and one
  line may be settled by several payments, but the same line under the same event is
  ``entry_repeated``, as is a line listed both with and without an event. Paid or reconciled cash
  names its payment event (``payment_event_required``); entries of one event that disagree on
  its direction, currency or paid instant are 409 ``payment_conflict``. Categories are the F201
  ``C_all`` categories (``cash_category``). Paid and committed cash never substitute for one
  another (§19.1): a category is covered only by an entry stating its actual spend, a paid or
  reconciled outflow that its refunds do not exceed, or, for no spend, a ``committed`` outflow of
  exactly zero with nothing else committed or refunded there (a reading, ADR-252 §1). The whole
  is unknown while any category is uncovered (``missing_categories``) or an estimated, unknown or
  disputed entry exists. Only
  ``paid``/``reconciled`` outflows and refunds are paid cash, in the UTC month they were paid;
  committed cash is separate; a paid entry without a paid instant is in no month. Recurring and
  one-off cash are shown apart. Each reporting view (source, product, …) allocates every payment
  once with non-negative weights summing to exactly one; a view never adds to the company total.
* **Currencies** never add without an explicit dated conversion policy (``convert_subtotals``):
  each policy names a positive rate, its effective instant and its fee; the policy used for a
  pair is the latest one effective at the conversion instant (a history of policies is allowed;
  two effective at the same instant are ``conversion_ambiguous``), and a pair with none leaves
  the converted total unknown.
* **Work** (``work_hours``). Hours are the union of one physical person's actual intervals (an
  overlap counts once); an open interval makes that person's hours unknown; agent wall time is
  reported apart and is never founder work. Paid labour is cash (a cash entry), never derived
  from hours; a noncash valuation (``Valuation``) is a separate figure only when a value per
  hour is stated, and a null one names its reason.
* **Whole cost and cost per useful result** (``whole_cost``, ``cost_per_correct_useful``). Both
  read the cash entries themselves and derive the exclusions from ``cash_report``: no caller
  states that nothing is excluded. An uncovered or unknown required category makes the whole cost
  unknown and the numeric subtotal names it; a cost per correct useful result needs a known
  single-currency whole cost and a positive count declared ``independent`` with its readout
  reference (zero: ``zero_denominator``; self-reported or uncited: ``denominator_unverified``).
  That reference is decoded, never resolved, and the value says so (``PerUseful.qualification``).

See ADR-250, ADR-251 and ADR-252.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from .documents import (
    EconomicsRefusal,
    decimal_of,
    exact_decimal,
    exact_value,
    maybe_value,
    require_ref,
)
from .vocabulary import (
    ATTEMPT_STATES,
    CASH_CATEGORIES,
    CASH_DIRECTIONS,
    CASH_STATUSES,
    EVIDENCE_UNRESOLVED,
    PAID_STATUSES,
    UNRESOLVED_ATTEMPTS,
)

PRICE_BASES = ("quoted", "actual", "scenario")


def _fraction(value: Decimal | int, what: str) -> Fraction:
    return exact_value(value, what)


def _out(value: Fraction) -> Decimal:
    return decimal_of(value)  # sums and products of finite decimals always terminate


def _aware(moment: object, *, optional: bool = False) -> None:
    if moment is None and optional:
        return
    if type(moment) is not datetime or moment.utcoffset() is None:
        raise EconomicsRefusal("invalid", "instant_naive")


def _text(value: object, code: str) -> None:
    if type(value) is not str or not value:
        raise EconomicsRefusal("invalid", code)


@dataclass(frozen=True, slots=True)
class Money:
    """An exact amount in one currency (its major unit)."""

    amount: Decimal | int
    currency: str

    def __post_init__(self) -> None:
        _fraction(self.amount, "amount")
        _text(self.currency, "currency_required")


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
        _text(self.attempt_id, "attempt_id")
        if self.state not in ATTEMPT_STATES:
            raise EconomicsRefusal("invalid", "attempt_state")
        maybe_value(self.cost, "cost")
        if self.cost is not None and self.currency is None:
            raise EconomicsRefusal("invalid", "currency_required")
        if self.max_exposure is not None and type(self.max_exposure) is not Money:
            raise EconomicsRefusal("invalid", "exposure_not_money")


@dataclass(frozen=True, slots=True)
class AttemptTotals:
    """``attempts`` (every attempt once), ``logical_effects`` (distinct effect keys), the known
    spent per original currency, the currencies whose total an unknown attempt cost leaves
    unknown (``None`` among them: an attempt of unknown currency), the unknown-cost attempts,
    reserved exposure per currency, whether an unresolved attempt's exposure is unknown, and the
    unresolved attempts (whose final cost is not yet reconciled)."""

    attempts: int
    logical_effects: int
    known_spent: Mapping[str, Decimal]
    incomplete_currencies: frozenset[str | None]
    unknown_cost_attempts: tuple[str, ...]
    reserved: Mapping[str, Decimal]
    exposure_unknown: bool
    unresolved_attempts: tuple[str, ...] = ()

    @property
    def spent_complete(self) -> bool:
        return not self.unknown_cost_attempts and not self.unresolved_attempts


def attempt_totals(attempts: Sequence[AttemptCost]) -> AttemptTotals:
    """Count every attempt once and deduplicate effects separately (module docstring)."""
    ids: set[str] = set()
    effects: set[str] = set()
    spent: dict[str, Fraction] = {}
    reserved: dict[str, Fraction] = {}
    unknown: list[str] = []
    unresolved: list[str] = []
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
        else:
            unknown.append(attempt.attempt_id)
            incomplete.add(attempt.currency)
        if attempt.state in UNRESOLVED_ATTEMPTS:
            # Reserved until reconciled, whatever part of its cost is already known.
            unresolved.append(attempt.attempt_id)
            e = attempt.max_exposure
            if e is None:
                exposure_unknown = True
                continue
            exposure = _fraction(e.amount, "exposure")
            cost = attempt.cost
            if (
                cost is not None
                and attempt.currency == e.currency
                and exposure < _fraction(cost, "cost")
            ):
                raise EconomicsRefusal("invalid", "exposure_below_cost")
            _add(reserved, e.currency, exposure)
    parents = {a.attempt_id: a.parent_attempt_id for a in attempts}
    if {p for p in parents.values() if p is not None} - ids:
        raise EconomicsRefusal("invalid", "parent_attempt_missing")
    for start in parents:
        walked: set[str] = set()
        node: str | None = start
        while node is not None:
            if node in walked:
                raise EconomicsRefusal("invalid", "parent_cycle")
            walked.add(node)
            node = parents[node]
    return AttemptTotals(
        len(ids),
        len(effects),
        {c: _out(v) for c, v in sorted(spent.items())},
        frozenset(incomplete),
        tuple(unknown),
        {c: _out(v) for c, v in sorted(reserved.items())},
        exposure_unknown,
        tuple(unresolved),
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

    def __post_init__(self) -> None:
        _aware(self.effective_from)
        _aware(self.effective_until, optional=True)
        if self.effective_until is not None and self.effective_until <= self.effective_from:
            raise EconomicsRefusal("invalid", "price_window_reversed")
        _text(self.currency, "currency_required")
        if type(self.token_unit) is not int or self.token_unit < 1:
            raise EconomicsRefusal("invalid", "token_unit")
        for price in (self.noncached_input, self.cached_input, self.output, self.tool_call,
                      self.browser_second):  # fmt: skip
            maybe_value(price, "price")
        if self.basis not in PRICE_BASES:
            raise EconomicsRefusal("invalid", "price_basis")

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

    def __post_init__(self) -> None:
        _text(self.attempt_id, "attempt_id")
        _aware(self.at)
        for count in (self.noncached_input_tokens, self.cached_input_tokens, self.output_tokens,
                      self.tool_calls, self.browser_seconds):  # fmt: skip
            if count is not None and (type(count) is not int or count < 0):
                raise EconomicsRefusal("invalid", "usage_count")


@dataclass(frozen=True, slots=True)
class ModelCost:
    """Each attempt's model cost (``None`` with its entry in ``reasons``) and the basis of the
    price it was costed at (``None``: no price held), the exact subtotals per price basis then per
    currency (never one sum of two bases; ``None`` when no finite decimal equals one), and the
    attempts whose cost is unknown (an exact cost no finite decimal equals is not unknown)."""

    per_attempt: Mapping[str, Money | None]
    subtotals: Mapping[str, Mapping[str, Decimal | None]]
    unknown_attempts: tuple[str, ...]
    per_attempt_basis: Mapping[str, str | None] = field(default_factory=dict)
    reasons: Mapping[str, str] = field(default_factory=dict)


def _price(prices: Sequence[ModelPrice], moment: datetime) -> ModelPrice | None:
    held = [p for p in prices if p.holds(moment)]
    if len(held) > 1:
        raise EconomicsRefusal("invalid", "prices_overlap")
    return held[0] if held else None


def model_cost(usages: Sequence[ModelUsage], prices: Sequence[ModelPrice]) -> ModelCost:
    """Every attempt's model cost at its effective price, rejected ones included."""
    per: dict[str, Money | None] = {}
    bases: dict[str, str | None] = {}
    sums: dict[str, dict[str, Fraction]] = {}
    unknown: list[str] = []
    reasons: dict[str, str] = {}
    for usage in usages:
        if usage.attempt_id in per:
            raise EconomicsRefusal("invalid", "attempt_repeated")
        price = _price(prices, usage.at)
        bases[usage.attempt_id] = None if price is None else price.basis
        terms = (
            (usage.noncached_input_tokens, None if price is None else price.noncached_input, True),
            (usage.cached_input_tokens, None if price is None else price.cached_input, True),
            (usage.output_tokens, None if price is None else price.output, True),
            (usage.tool_calls, None if price is None else price.tool_call, False),
            (usage.browser_seconds, None if price is None else price.browser_second, False),
        )
        total = Fraction(0)
        reason = "price_missing" if price is None else None
        for count, unit_price, per_token in terms:
            if price is None or count == 0:
                continue  # an unused dimension (count 0) costs nothing whatever its price
            if count is None or unit_price is None:
                reason = "usage_unknown" if count is None else "price_unknown"
                break
            value = Fraction(count) * _fraction(unit_price, "price")
            total += value / price.token_unit if per_token else value
        if price is None or reason is not None:
            per[usage.attempt_id] = None
            reasons[usage.attempt_id] = str(reason)
            unknown.append(usage.attempt_id)
            continue
        found = exact_decimal(total)
        per[usage.attempt_id] = None if found is None else Money(found, price.currency)
        if found is None:
            reasons[usage.attempt_id] = "non_terminating_decimal"
        _add(sums.setdefault(price.basis, {}), price.currency, total)
    subtotals = {
        basis: {c: exact_decimal(v) for c, v in sorted(currencies.items())}
        for basis, currencies in sorted(sums.items())
    }
    return ModelCost(per, subtotals, tuple(unknown), bases, reasons)


# --- cash --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CashEntry:
    """What one payment event settled of one invoice line (G6 ``CashEntry``): ``entry_id`` names
    the invoice line and ``payment_event_id`` the payment (``None``: not paid). Amount ``None`` is
    unknown; weights per reporting view (``{"source": {"s1": 0.4, ...}}``) must each sum to
    exactly one."""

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
        _text(self.entry_id, "entry_id")
        if self.direction not in CASH_DIRECTIONS:
            raise EconomicsRefusal("invalid", "cash_direction")
        if self.status not in CASH_STATUSES:
            raise EconomicsRefusal("invalid", "cash_status")
        if self.category not in CASH_CATEGORIES:
            raise EconomicsRefusal("invalid", "cash_category")
        if self.amount is not None and type(self.amount) is not Money:
            raise EconomicsRefusal("invalid", "amount_not_money")
        _aware(self.paid_at, optional=True)
        if self.payment_event_id is not None:
            _text(self.payment_event_id, "payment_event_id")
        elif self.status in PAID_STATUSES:
            raise EconomicsRefusal("invalid", "payment_event_required")
        if type(self.recurring) is not bool:
            raise EconomicsRefusal("invalid", "recurring")


@dataclass(frozen=True, slots=True)
class CashReport:
    """Paid company cash per currency (each payment once), committed cash, paid-month cash
    (``YYYY-MM`` → currency → amount) split recurring/one-off, entries paid with no instant, the
    unknown entries, each view's allocation (view → key → currency → amount), the F201 ``C_all``
    categories whose actual spend no entry states, and the categories of the unknown entries."""

    company_paid: Mapping[str, Decimal]
    committed: Mapping[str, Decimal]
    paid_months: Mapping[str, Mapping[str, Mapping[str, Decimal]]]
    unplaced: tuple[str, ...]
    unknown_entries: tuple[str, ...]
    views: Mapping[str, Mapping[str, Mapping[str, Decimal]]]
    missing_categories: tuple[str, ...] = CASH_CATEGORIES
    unknown_categories: tuple[str, ...] = ()

    @property
    def whole_known(self) -> bool:
        return not self.unknown_entries and not self.missing_categories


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


def _once(entries: Sequence[CashEntry]) -> list[CashEntry]:
    """``entries``, each one line under one payment event once, and each event one payment."""
    lines: dict[str, set[str | None]] = {}
    payments: dict[str, tuple[set[str], set[str], set[datetime]]] = {}
    for entry in entries:
        if type(entry) is not CashEntry:
            raise EconomicsRefusal("invalid", "cash_entry")
        event = entry.payment_event_id
        events = lines.setdefault(entry.entry_id, set())
        if event in events or (events and (event is None or None in events)):
            # The same line and payment, or a line both unpaid and paid: one of them is a copy.
            raise EconomicsRefusal("invalid", "entry_repeated")
        events.add(event)
        if event is None:
            continue
        directions, currencies, instants = payments.setdefault(event, (set(), set(), set()))
        directions.add(entry.direction)
        if entry.amount is not None:
            currencies.add(entry.amount.currency)
        if entry.paid_at is not None:
            instants.add(entry.paid_at)
        if max(len(directions), len(currencies), len(instants)) > 1:
            raise EconomicsRefusal("conflict", "payment_conflict")  # one event is one payment
    return list(entries)


def _covered(entries: Sequence[CashEntry]) -> set[str]:
    """The categories whose actual spend ``entries`` state (module docstring, "Cash")."""
    paid: dict[str, dict[str, Fraction]] = {}
    refunded: dict[str, dict[str, Fraction]] = {}
    unspent: dict[str, bool] = {}
    for entry in entries:
        if entry.direction == "inflow" or entry.amount is None:
            continue
        amount = _fraction(entry.amount.amount, "amount")
        if entry.status in PAID_STATUSES:
            side = refunded if entry.direction == "refund" else paid
            _add(side.setdefault(entry.category, {}), entry.amount.currency, amount)
        elif entry.status == "committed":
            unspent[entry.category] = (
                unspent.get(entry.category, True) and entry.direction == "outflow" and amount == 0
            )
    covered = {
        category
        for category, spent in paid.items()
        if all(v <= spent.get(c, 0) for c, v in refunded.get(category, {}).items())
    }
    return covered | {c for c, zero in unspent.items() if zero and c not in paid | refunded}


def cash_report(entries: Sequence[CashEntry], *, views: Iterable[str] = ()) -> CashReport:
    """The paid-month and allocation views of ``entries`` (module docstring). Each name in
    ``views`` must be allocated by every paid entry (``allocation_missing``)."""
    required = tuple(views)
    kept = _once(entries)
    covered = _covered(kept)
    paid: dict[str, Fraction] = {}
    committed: dict[str, Fraction] = {}
    months: dict[str, dict[str, dict[str, Fraction]]] = {}
    view_totals: dict[str, dict[str, dict[str, Fraction]]] = {v: {} for v in required}
    unplaced, unknown = [], []
    unknown_categories: set[str] = set()
    for entry in kept:
        if entry.direction == "inflow":
            continue  # a receipt, not a cost
        if entry.amount is None or entry.status in ("estimated", "unknown", "disputed"):
            unknown.append(entry.entry_id)
            unknown_categories.add(entry.category)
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
        tuple(category for category in CASH_CATEGORIES if category not in covered),
        tuple(category for category in CASH_CATEGORIES if category in unknown_categories),
    )


@dataclass(frozen=True, slots=True)
class ConversionPolicy:
    """An explicit dated conversion of one currency into another, with its fee treatment: a
    positive rate effective from ``as_of`` (an aware instant) and a non-negative fee."""

    source: str
    target: str
    rate: Decimal | int
    as_of: datetime
    fee: Decimal | int

    def __post_init__(self) -> None:
        _text(self.source, "currency_required")
        _text(self.target, "currency_required")
        if self.source == self.target:
            raise EconomicsRefusal("invalid", "conversion_identity")
        if _fraction(self.rate, "rate") <= 0:
            raise EconomicsRefusal("invalid", "conversion_rate")
        if self.as_of is None:
            raise EconomicsRefusal("invalid", "conversion_undated")
        _aware(self.as_of)
        _fraction(self.fee, "fee")


@dataclass(frozen=True, slots=True)
class Converted:
    """A converted total (``None``: a currency had no policy effective at the conversion
    instant) and the policies it used."""

    target: str
    total: Decimal | None
    used: tuple[ConversionPolicy, ...]
    missing: tuple[str, ...]


def convert_subtotals(
    subtotals: Mapping[str, Decimal],
    target: str,
    policies: Sequence[ConversionPolicy],
    *,
    at: datetime,
) -> Converted:
    """One total in ``target`` only through an explicit policy per foreign currency, each the
    latest one effective at ``at`` (module docstring)."""
    _aware(at)
    total = Fraction(0)
    used, missing = [], []
    for currency, amount in sorted(subtotals.items()):
        if currency == target:
            total += _fraction(amount, "amount")
            continue
        found = [p for p in policies if p.source == currency and p.target == target]
        effective = [p for p in found if p.as_of <= at]
        if not effective:
            missing.append(currency)
            continue
        latest = max(p.as_of for p in effective)
        chosen = [p for p in effective if p.as_of == latest]
        if len(chosen) != 1:
            raise EconomicsRefusal("invalid", "conversion_ambiguous")
        policy = chosen[0]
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

    def __post_init__(self) -> None:
        _text(self.work_id, "work_id")
        _text(self.actor_id, "actor_id")
        if self.actor_kind not in ("person", "agent"):
            raise EconomicsRefusal("invalid", "actor_kind")
        _aware(self.start)
        _aware(self.end, optional=True)
        if type(self.paid) is not bool:
            raise EconomicsRefusal("invalid", "paid")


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
                total += elapsed_seconds(current_end - current_start)
            current_start, current_end = start, end
        elif end > current_end:
            current_end = end
    if current_start is not None and current_end is not None:
        total += elapsed_seconds(current_end - current_start)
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


@dataclass(frozen=True, slots=True)
class Valuation:
    """A separate hypothetical valuation of unpaid hours (never cash): its value (``None`` with
    its ``reason``: ``value_unstated``, ``hours_unknown`` or ``non_terminating_decimal``, the
    exact value having no finite decimal) in its currency."""

    value: Money | None
    reason: str | None = None


def noncash_valuation(seconds: Decimal | None, value_per_hour: Money | None) -> Valuation:
    """A separate hypothetical valuation of unpaid hours; never added to cash."""
    if value_per_hour is None:
        return Valuation(None, "value_unstated")
    if seconds is None:
        return Valuation(None, "hours_unknown")
    hours = _fraction(seconds, "seconds") / 3600
    found = exact_decimal(hours * _fraction(value_per_hour.amount, "value"))
    if found is None:
        return Valuation(None, "non_terminating_decimal")
    return Valuation(Money(found, value_per_hour.currency))


# --- whole cost and cost per useful result -----------------------------------------------------


@dataclass(frozen=True, slots=True)
class WholeCost:
    """The paid subtotal per currency, the ``C_all`` categories it excludes (uncovered or
    unknown), the whole (``None``: unknown) and the cash still only committed, which is never
    part of either."""

    known_subtotals: Mapping[str, Decimal]
    exclusions: tuple[str, ...]
    whole: Mapping[str, Decimal] | None
    committed: Mapping[str, Decimal]


def whole_cost(entries: Sequence[CashEntry]) -> WholeCost:
    """The whole paid cost of ``entries``: known only when they state every ``C_all`` category's
    actual spend. The exclusions are derived (``cash_report``), never the caller's word."""
    report = cash_report(entries)
    excluded = {*report.missing_categories, *report.unknown_categories}
    return WholeCost(
        report.company_paid,
        tuple(category for category in CASH_CATEGORIES if category in excluded),
        dict(report.company_paid) if report.whole_known else None,
        report.committed,
    )


@dataclass(frozen=True, slots=True)
class UsefulDenominator:
    """A correct-useful count and its declared basis: only ``independent``, with the reference of
    the evaluation owner's readout it comes from, counts; ``self_reported`` and ``unverified``
    never do. The basis is the caller's word and the reference is decoded, never resolved: nothing
    here reads the readout or checks that it holds this count (D-EVAL03-2)."""

    count: int | None
    basis: Literal["independent", "self_reported", "unverified"]
    readout_ref: Mapping[str, str] | None = None

    def __post_init__(self) -> None:
        if self.count is not None and (type(self.count) is not int or self.count < 0):
            raise EconomicsRefusal("invalid", "useful_count")
        if self.basis not in ("independent", "self_reported", "unverified"):
            raise EconomicsRefusal("invalid", "useful_basis")
        if self.readout_ref is not None:
            require_ref(self.readout_ref, "readout")


@dataclass(frozen=True, slots=True)
class PerUseful:
    """The value (``None`` with its ``reason``) and, whenever there is a value, the
    ``qualification`` that its denominator's readout was never resolved."""

    value: Decimal | None
    currency: str | None
    reason: str | None
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        unresolved = None if self.value is None else EVIDENCE_UNRESOLVED
        object.__setattr__(self, "qualification", unresolved)


def cost_per_correct_useful(
    entries: Sequence[CashEntry], useful: UsefulDenominator | None
) -> PerUseful:
    """The whole paid cost of ``entries`` per correct useful result, or ``None`` with its reason
    (module docstring)."""
    cost = whole_cost(entries)
    if useful is None or useful.count is None:
        return PerUseful(None, None, "denominator_unknown")
    if useful.basis != "independent" or useful.readout_ref is None:
        return PerUseful(None, None, "denominator_unverified")
    if useful.count == 0:
        return PerUseful(None, None, "zero_denominator")
    if cost.whole is None:
        return PerUseful(None, None, "whole_cost_unknown")
    if not cost.whole:
        return PerUseful(None, None, "no_paid_cash")
    if len(cost.whole) != 1:
        return PerUseful(None, None, "currencies_not_added")
    ((currency, amount),) = cost.whole.items()
    value = exact_decimal(_fraction(amount, "amount") / useful.count)
    if value is None:
        return PerUseful(None, currency, "inexact_ratio")
    return PerUseful(value, currency, None)


def elapsed_seconds(span: timedelta) -> Fraction:
    """A time span's exact seconds."""
    return Fraction(span.days * 86400 + span.seconds) + Fraction(span.microseconds, 10**6)
