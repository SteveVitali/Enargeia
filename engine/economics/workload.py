"""Coverage, latency, query and storage arithmetic (F201 ``/models/4``, ``/5``, ``/9``, ``/10``).

* ``opportunity_yield`` and ``discovery_recall``. Yield is correct useful outputs over every
  assigned opportunity. Recall is the supported expected sources found over the independently
  enumerated ones; without such a frame it is null. Sources of one mirror lineage are one cluster.
  A source found outside the frame is listed, never counted, and the frame's unsearched cells are
  reported with the ratio, which says nothing about the universe beyond the frame.
* ``latency_total`` sums the eight component clocks, each exact, an interval or unknown. It has a
  value only when every clock is exact; otherwise the bounds that are known are reported.
  ``latency_quantile`` ranks every eligible assigned attempt by nearest rank, failures, timeouts
  and censored attempts included. The caller states how many were assigned: the quantile is null
  while that count is unknown or exceeds the outcomes given, without outcomes, and wherever an
  unfinished attempt could change the answer. No quantile is derived from a total, a mean or
  another quantile.
* ``query_work`` sums ``count * (scan_rows * row_cost + join_edges * edge_cost + policy_checks +
  serialization)``. Policy checks and serialization stay enabled, so neither may be zero for a
  class that runs. The whole is null until the classes cover Q01 to Q17 and every path (cold, warm,
  current, historic, correction, restore); the subtotal of what was stated names what is missing.
  Burst and average concurrency are reported side by side and never stand in for one another.
* ``storage_byte_months`` integrates the observed physical bytes of all copies over the period,
  family by family, in months of the stated length. A period not covered by an observation is
  unknown, and nothing is credited for deduplication or compaction.

An unknown input leaves its total null and is named (``quantities``). See ADR-252 §5, ADR-253 §2.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Final

from .accounting import UsefulDenominator, elapsed_seconds
from .documents import (
    EconomicsRefusal,
    Number,
    decimal_of,
    exact_decimal,
    exact_value,
    maybe_value,
    require_ref,
)
from .quantities import NON_TERMINATING, Quantity, Tally, count, quantity
from .vocabulary import EVIDENCE_UNRESOLVED

LATENCY_COMPONENTS: Final = ("source_publication", "detection", "acquire", "queue",
                             "interpret_review", "commit", "publish", "delivery")  # fmt: skip
LATENCY_STATES: Final = ("completed", "failed", "timeout", "censored", "unknown")
QUERY_IDS: Final = tuple(f"Q{number:02}" for number in range(1, 18))
QUERY_PATHS: Final = ("cold", "warm", "current", "historic", "correction", "restore")
STORAGE_FAMILIES: Final = ("current", "history", "document", "index", "replicas", "backup", "temp",
                           "control", "logs", "eval")  # fmt: skip


# --- coverage ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Ratio:
    """A ratio (``None`` with its ``reason``; ``exact`` holds one no finite decimal equals). A
    known ratio rests on a reference nobody resolved, which ``qualification`` states."""

    value: Decimal | None
    reason: str | None = None
    exact: Fraction | None = None
    qualification: str | None = field(init=False)

    def __post_init__(self) -> None:
        unresolved = None if self.exact is None else EVIDENCE_UNRESOLVED
        object.__setattr__(self, "qualification", unresolved)


def _ratio(numerator: int, denominator: int) -> Ratio:
    if denominator == 0:
        return Ratio(None, "zero_denominator")
    exact = Fraction(numerator, denominator)
    found = exact_decimal(exact)
    return Ratio(found, NON_TERMINATING if found is None else None, exact)


def opportunity_yield(useful: UsefulDenominator | None, assigned: int | None) -> Ratio:
    """Correct useful outputs over all assigned opportunities (module docstring)."""
    total = count(assigned, "assigned")
    if useful is None or useful.count is None:
        return Ratio(None, "useful_unknown")
    if useful.basis != "independent" or useful.readout_ref is None:
        return Ratio(None, "useful_unverified")
    if total is None:
        return Ratio(None, "assigned_unknown")
    if useful.count > total:
        raise EconomicsRefusal("invalid", "useful_exceeds_assigned")
    return _ratio(useful.count, total)


@dataclass(frozen=True, slots=True)
class SourceFrame:
    """The independently enumerated expected sources (source → mirror lineage), the reference of
    that enumeration (decoded, never resolved) and the cells it did not search."""

    lineages: Mapping[str, str]
    frame_ref: Mapping[str, str]
    unsearched_cells: tuple[str, ...]

    def __post_init__(self) -> None:
        require_ref(self.frame_ref, "frame")


@dataclass(frozen=True, slots=True)
class DiscoveryRecall:
    """The recall within the frame, the lineages found and missed, the sources found outside the
    frame and the frame's unsearched cells."""

    recall: Ratio
    found: tuple[str, ...]
    missed: tuple[str, ...]
    outside_frame: tuple[str, ...]
    unsearched_cells: tuple[str, ...]


def discovery_recall(supported_found: Iterable[str], frame: SourceFrame | None) -> DiscoveryRecall:
    """Supported expected sources found over those the frame enumerates (module docstring)."""
    sources = set(supported_found)
    if frame is None:
        return DiscoveryRecall(Ratio(None, "no_frame"), (), (), tuple(sorted(sources)), ())
    expected = set(frame.lineages.values())
    found = {frame.lineages[source] for source in sources if source in frame.lineages}
    return DiscoveryRecall(
        _ratio(len(found), len(expected)),
        tuple(sorted(found)),
        tuple(sorted(expected - found)),
        tuple(sorted(sources - set(frame.lineages))),
        frame.unsearched_cells,
    )


# --- latency -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LatencyInterval:
    """A component clock known only to lie between ``low`` and ``high`` (``None``: no bound)."""

    low: Decimal | int
    high: Decimal | int | None

    def __post_init__(self) -> None:
        high = maybe_value(self.high, "seconds")
        if high is not None and high < exact_value(self.low, "seconds"):
            raise EconomicsRefusal("invalid", "interval_reversed")


@dataclass(frozen=True, slots=True)
class LatencyTotal:
    """The total (null unless every clock is exact), the sum of the known lower bounds and the
    upper bound (``None`` while any clock has none)."""

    total: Quantity
    at_least: Decimal
    at_most: Decimal | None


def latency_total(components: Mapping[str, Number | LatencyInterval | None]) -> LatencyTotal:
    """F201 ``L_total`` over the eight component clocks (module docstring)."""
    if set(components) != set(LATENCY_COMPONENTS):
        raise EconomicsRefusal("invalid", "latency_components_incomplete")
    low, high = Fraction(0), Fraction(0)
    inexact: list[str] = []
    unbounded = False
    for name in LATENCY_COMPONENTS:
        clock = components[name]
        if isinstance(clock, LatencyInterval):
            first = exact_value(clock.low, "seconds")
            last = maybe_value(clock.high, "seconds")
        else:
            last = maybe_value(clock, "seconds")
            first = Fraction(0) if last is None else last  # an unknown clock is at least zero
        if last is None or first != last:
            inexact.append(name)
        low += first
        if last is None:
            unbounded = True
        else:
            high += last
    return LatencyTotal(
        quantity(low, "second", inexact), decimal_of(low), None if unbounded else decimal_of(high)
    )


@dataclass(frozen=True, slots=True)
class LatencyOutcome:
    """One eligible assigned attempt: ``completed`` after ``seconds``; ``timeout`` or ``censored``
    while still unfinished after ``seconds`` (``None``: not recorded); ``failed`` (it never
    delivers); or ``unknown``."""

    attempt_id: str
    state: str
    seconds: Decimal | int | None = None

    def __post_init__(self) -> None:
        if self.state not in LATENCY_STATES:
            raise EconomicsRefusal("invalid", "latency_state")
        maybe_value(self.seconds, "seconds")
        if (self.state == "completed" and self.seconds is None) or (
            self.state in ("failed", "unknown") and self.seconds is not None
        ):
            raise EconomicsRefusal("invalid", "latency_seconds")


@dataclass(frozen=True, slots=True)
class LatencyQuantile:
    """The nearest-rank quantile (``None`` with its ``reason``), how many attempts were given and
    how many assigned (``None``: unknown), and how many ended in each state."""

    value: Decimal | None
    reason: str | None
    attempts: int
    assigned: int | None
    states: Mapping[str, int]
    method: str = "nearest_rank"


def latency_quantile(
    outcomes: Sequence[LatencyOutcome], q: Number, *, assigned: int | None
) -> LatencyQuantile:
    """The ``q`` quantile over all ``assigned`` eligible attempts (module docstring). Its reasons
    are ``assigned_unknown``, ``assigned_outcomes_missing`` (fewer outcomes given than attempts
    assigned; an attempt of unknown outcome is given as ``unknown``), ``no_observations``,
    ``quantile_never_delivered`` (its rank falls among failures) and
    ``quantile_unidentified`` (an unfinished or unknown attempt could change it)."""
    level = exact_value(q, "quantile")
    if not 0 < level <= 1:
        raise EconomicsRefusal("invalid", "quantile")
    if len({outcome.attempt_id for outcome in outcomes}) != len(outcomes):
        raise EconomicsRefusal("invalid", "attempt_repeated")
    total, given = count(assigned, "assigned"), len(outcomes)
    if total is not None and given > total:
        raise EconomicsRefusal("invalid", "outcomes_exceed_assigned")
    states = {state: sum(o.state == state for o in outcomes) for state in LATENCY_STATES}

    def null(reason: str) -> LatencyQuantile:
        return LatencyQuantile(None, reason, given, total, states)

    if total is None:
        return null("assigned_unknown")
    if given < total:
        return null("assigned_outcomes_missing")
    if not outcomes:
        return null("no_observations")
    # Every attempt's latency lies in [earliest, latest]; a failure is beyond every finite time.
    never = (1, Fraction(0))
    earliest, latest = [], []
    for outcome in outcomes:
        known = (0, maybe_value(outcome.seconds, "seconds") or Fraction(0))
        earliest.append(never if outcome.state == "failed" else known)
        latest.append(known if outcome.state == "completed" else never)
    rank = math.ceil(level * given) - 1
    low, high = sorted(earliest)[rank], sorted(latest)[rank]
    if low == never:
        return null("quantile_never_delivered")
    if low != high:
        return null("quantile_unidentified")
    return LatencyQuantile(decimal_of(low[1]), None, given, total, states)


# --- query -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class QueryClass:
    """One class of queries: its count, the B201 queries and the paths it exercises, and per query
    its scanned rows, joined edges, their unit costs, and its policy-check and serialization
    costs, all in CPU seconds (``None``: unknown)."""

    name: str
    count: int | None
    queries: frozenset[str]
    paths: frozenset[str]
    scan_rows: Decimal | int | None
    row_cost: Decimal | int | None
    join_edges: Decimal | int | None
    edge_cost: Decimal | int | None
    policy_checks: Decimal | int | None
    serialization: Decimal | int | None

    def __post_init__(self) -> None:
        runs = count(self.count, "query") != 0
        if not self.queries <= set(QUERY_IDS) or not self.paths <= set(QUERY_PATHS):
            raise EconomicsRefusal("invalid", "query_scope")
        for cost in (self.scan_rows, self.row_cost, self.join_edges, self.edge_cost,
                     self.policy_checks, self.serialization):  # fmt: skip
            maybe_value(cost, "query_cost")
        for step in (self.policy_checks, self.serialization):
            if step == 0 and runs:
                raise EconomicsRefusal("invalid", "query_step_disabled")


@dataclass(frozen=True, slots=True)
class QueryWork:
    """The whole mix's work (null while anything is missing or unknown), the stated classes'
    subtotal, what the mix lacks, and the two concurrencies, each as given."""

    work: Quantity
    stated: Quantity
    missing: tuple[str, ...]
    average_concurrency: Decimal | int | None
    burst_concurrency: Decimal | int | None


def query_work(
    classes: Sequence[QueryClass],
    *,
    average_concurrency: Number | None,
    burst_concurrency: Number | None,
) -> QueryWork:
    """F201 ``Q_work`` in CPU seconds (module docstring)."""
    if len({c.name for c in classes}) != len(classes):
        raise EconomicsRefusal("invalid", "query_class_repeated")
    for concurrency in (average_concurrency, burst_concurrency):
        maybe_value(concurrency, "concurrency")
    tally = Tally()
    for c in classes:
        tally.add(**{f"{c.name}:count": c.count, f"{c.name}:scan_rows": c.scan_rows,
                     f"{c.name}:row_cost": c.row_cost})  # fmt: skip
        tally.add(**{f"{c.name}:count": c.count, f"{c.name}:join_edges": c.join_edges,
                     f"{c.name}:edge_cost": c.edge_cost})  # fmt: skip
        tally.add(**{f"{c.name}:count": c.count, f"{c.name}:policy_checks": c.policy_checks})
        tally.add(**{f"{c.name}:count": c.count, f"{c.name}:serialization": c.serialization})
    run = [c for c in classes if c.count != 0]
    covered = {name for c in run for name in c.queries | c.paths}
    missing = tuple(name for name in (*QUERY_IDS, *QUERY_PATHS) if name not in covered)
    return QueryWork(
        quantity(tally.total, "CPU_second", [*tally.unknown, *missing]),
        tally.quantity("CPU_second"),
        missing,
        average_concurrency,
        burst_concurrency,
    )


# --- storage -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StorageLevel:
    """The physical bytes of all copies of a family from ``at`` until its next level (``None``:
    not observed)."""

    at: datetime
    physical_bytes: int | None

    def __post_init__(self) -> None:
        if self.at.utcoffset() is None:
            raise EconomicsRefusal("invalid", "instant_naive")
        count(self.physical_bytes, "physical_bytes")


@dataclass(frozen=True, slots=True)
class StorageUse:
    """Each family's byte-months, counted separately, and their total."""

    families: Mapping[str, Quantity]
    total: Quantity


def storage_byte_months(
    families: Mapping[str, Sequence[StorageLevel] | None],
    *,
    start: datetime,
    end: datetime,
    month_seconds: int,
) -> StorageUse:
    """F201 ``S`` from ``start`` to ``end`` (module docstring). The caller states the month's
    length; a family given as ``None`` or not observed over the whole period is unknown."""
    if set(families) != set(STORAGE_FAMILIES):
        raise EconomicsRefusal("invalid", "storage_families_incomplete")
    if start.utcoffset() is None or end.utcoffset() is None:
        raise EconomicsRefusal("invalid", "instant_naive")
    if end <= start:
        raise EconomicsRefusal("invalid", "period_reversed")
    if type(month_seconds) is not int or month_seconds < 1:
        raise EconomicsRefusal("invalid", "month_seconds")
    found: dict[str, Quantity] = {}
    total, unknown = Fraction(0), []
    for family in STORAGE_FAMILIES:
        levels = sorted(families[family] or (), key=lambda level: level.at)
        if len({level.at for level in levels}) != len(levels):
            raise EconomicsRefusal("invalid", "storage_level_repeated")
        known = bool(levels) and levels[0].at <= start
        area = Fraction(0)
        for index, level in enumerate(levels):
            until = levels[index + 1].at if index + 1 < len(levels) else end
            span = elapsed_seconds(min(until, end) - max(level.at, start))
            if span <= 0:
                continue
            if level.physical_bytes is None:
                known = False
            else:
                area += level.physical_bytes * span
        found[family] = quantity(area / month_seconds, "byte_month", [] if known else [family])
        total += area / month_seconds
        unknown += [] if known else [family]
    return StorageUse(found, quantity(total, "byte_month", unknown))
