"""Correction, deletion and backfill work (F201 ``/models/6`` to ``/models/8``, §19.1).

* ``correction_work``: the distinct impacted dependency edges, replayed assertions, rebuilt
  projections and recipient obligations (each counted once by its ID), the cost of compute, reads,
  writes, review, support and notice per currency, and the critical propagation time, which is
  the longest causal path, not the sum of every step. No step given leaves it unknown, unless the
  work is stated to be none (every count given and zero). The fan-out of each changed assertion is
  reported beside the total. The release barrier must precede repair completion;
  ``barrier_first`` says whether it did, and is ``None`` while either instant is unknown.
* ``deletion_work``: the bytes of every physical copy permitted to be deleted, across every layer
  F201 names, and the five duties' time. Every layer is enumerated or the total is unknown. A
  copy that is retained by policy or whose body is unavailable is listed, never counted as
  deleted. Copies held by recipients are outside these layers: notifying them is a duty here and
  their erasure is never claimed.
* ``backfill_work``: ``partitions * attempt_factor * parse_map_cost + versions *
  assertions_per_version * write_cost + review + coverage_reconciliation``, all in one work unit,
  and its peak, the current load plus that work spread over the window. The packet gives no actual
  window or paid history fee, so both stay unknown until a caller states them; a fee is cash
  (``cash_report``, category ``backfill``), never work.

An unknown input leaves its total null and is named (``quantities``). See ADR-252 §5, ADR-253 §2.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Final

from .accounting import Money
from .documents import EconomicsRefusal, Number, decimal_of, exact_value, maybe_value
from .quantities import Quantity, Tally, count, quantity

CORRECTION_COSTS: Final = ("compute", "reads", "writes", "review", "support", "notice")
COPY_LAYERS: Final = ("raw", "staging", "canonical", "index", "cache", "export", "backup",
                      "evaluation_model_evidence")  # fmt: skip
COPY_DISPOSITIONS: Final = ("delete", "retained_by_policy", "unavailable")
DELETION_DUTIES: Final = ("enumeration", "barrier", "delete_or_cryptoerase", "verify",
                          "recipient_notification")  # fmt: skip


@dataclass(frozen=True, slots=True)
class CausalStep:
    """One step of a repair: its seconds (``None``: unknown) and the steps it waits for."""

    step_id: str
    seconds: Decimal | int | None
    after: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CorrectionWork:
    """The work count, each changed assertion's fan-out (``None``: edges unknown), the known cost
    per currency with the cost components still unknown, the critical propagation time and
    whether the release barrier came first."""

    work: Quantity
    fanout: Mapping[str, int] | None
    known_cost: Mapping[str, Decimal]
    unknown_costs: tuple[str, ...]
    critical_propagation: Quantity
    barrier_first: bool | None

    @property
    def cost(self) -> Mapping[str, Decimal] | None:
        """The whole correction cost per currency, unknown while any component is."""
        return None if self.unknown_costs else self.known_cost


def _longest_path(steps: Sequence[CausalStep]) -> Quantity:
    """The longest causal path; unknown while any step's time is, since that step could be on
    it. A missing predecessor or a cycle is refused."""
    waiting: dict[str, CausalStep] = {}
    for step in steps:
        if step.step_id in waiting:
            raise EconomicsRefusal("invalid", "causal_step_repeated")
        waiting[step.step_id] = step
    if any(name not in waiting for step in steps for name in step.after):
        raise EconomicsRefusal("invalid", "causal_step_missing")
    followers: dict[str, list[str]] = {name: [] for name in waiting}
    pending = {step.step_id: len(set(step.after)) for step in steps}
    for step in steps:
        for name in set(step.after):
            followers[name].append(step.step_id)
    ready = [name for name, left in pending.items() if left == 0]
    ends: dict[str, Fraction] = {}
    unknown: list[str] = []
    while ready:
        step = waiting[ready.pop()]
        seconds = maybe_value(step.seconds, "seconds")
        if seconds is None:
            unknown.append(step.step_id)
        started = max((ends[name] for name in step.after), default=Fraction(0))
        ends[step.step_id] = started + (seconds or 0)
        for name in followers[step.step_id]:
            pending[name] -= 1
            if pending[name] == 0:
                ready.append(name)
    if len(ends) != len(waiting):
        raise EconomicsRefusal("invalid", "causal_cycle")
    return quantity(max(ends.values(), default=Fraction(0)), "second", sorted(unknown))


def correction_work(
    *,
    edges: Iterable[tuple[str, str]] | None,
    replayed_assertions: Iterable[str] | None,
    rebuilt_projections: Iterable[str] | None,
    recipient_obligations: Iterable[str] | None,
    costs: Mapping[str, Money | None],
    steps: Sequence[CausalStep] | None,
    barrier_at: datetime | None,
    completed_at: datetime | None,
) -> CorrectionWork:
    """One correction's work, cost and critical propagation (module docstring). ``edges`` are
    (changed assertion, dependent) pairs; ``None`` anywhere is unknown, never none. Empty
    ``steps`` are unknown too, except for a correction whose every work count is zero."""
    if set(costs) != set(CORRECTION_COSTS):
        raise EconomicsRefusal("invalid", "correction_costs_incomplete")
    distinct = None if edges is None else set(edges)
    tally = Tally()
    tally.add(edges=None if distinct is None else len(distinct))
    for name, found in (("replayed_assertions", replayed_assertions),
                        ("rebuilt_projections", rebuilt_projections),
                        ("recipient_obligations", recipient_obligations)):  # fmt: skip
        tally.add(**{name: None if found is None else len(set(found))})
    fanout: dict[str, int] | None = None
    if distinct is not None:
        fanout = {}
        for assertion, _ in sorted(distinct):
            fanout[assertion] = fanout.get(assertion, 0) + 1
    sums: dict[str, Fraction] = {}
    for name in CORRECTION_COSTS:
        money = costs[name]
        if money is not None:
            amount = exact_value(money.amount, "amount")
            sums[money.currency] = sums.get(money.currency, Fraction(0)) + amount
    for moment in (barrier_at, completed_at):
        if moment is not None and moment.utcoffset() is None:
            raise EconomicsRefusal("invalid", "instant_naive")
    first = None if barrier_at is None or completed_at is None else barrier_at < completed_at
    work = tally.quantity("work_item")
    if steps is None or (not steps and work.value != 0):
        # Work with no step, or of unknown amount, has a duration nobody stated (ADR-253 §2).
        critical = quantity(Fraction(0), "second", ["steps"])
    else:
        critical = _longest_path(steps)
    return CorrectionWork(
        work,
        fanout,
        {currency: decimal_of(total) for currency, total in sorted(sums.items())},
        tuple(name for name in CORRECTION_COSTS if costs[name] is None),
        critical,
        first,
    )


@dataclass(frozen=True, slots=True)
class PhysicalCopy:
    """One physical copy: its bytes (``None``: unmeasured) and whether it is to be deleted, is
    retained by policy, or has no available body to delete."""

    copy_id: str
    size_bytes: int | None
    disposition: str = "delete"

    def __post_init__(self) -> None:
        count(self.size_bytes, "copy_bytes")
        if self.disposition not in COPY_DISPOSITIONS:
            raise EconomicsRefusal("invalid", "copy_disposition")


@dataclass(frozen=True, slots=True)
class DeletionWork:
    """The bytes to delete in all and per layer, every copy that is not deleted with why (``layer``,
    ``copy_id``, ``disposition``), and the duties' time."""

    copy_bytes: Quantity
    layer_bytes: Mapping[str, Quantity]
    not_deleted: tuple[tuple[str, str, str], ...]
    work_seconds: Quantity


def deletion_work(
    copies: Mapping[str, Sequence[PhysicalCopy] | None],
    duty_seconds: Mapping[str, Number | None],
) -> DeletionWork:
    """One deletion's bytes and work (module docstring). A layer given as ``None`` was not
    enumerated; an empty one was, and holds no copy."""
    if set(copies) != set(COPY_LAYERS):
        raise EconomicsRefusal("invalid", "copy_layers_incomplete")
    if set(duty_seconds) != set(DELETION_DUTIES):
        raise EconomicsRefusal("invalid", "deletion_duties_incomplete")
    seen: set[str] = set()
    layers: dict[str, Quantity] = {}
    kept: list[tuple[str, str, str]] = []
    total, unknown = Fraction(0), []
    for layer in COPY_LAYERS:
        found = copies[layer]
        missing = [layer] if found is None else []
        size = Fraction(0)
        for copy in found or ():
            if copy.copy_id in seen:
                raise EconomicsRefusal("invalid", "copy_repeated")
            seen.add(copy.copy_id)
            if copy.disposition != "delete":
                kept.append((layer, copy.copy_id, copy.disposition))
            elif copy.size_bytes is None:
                missing.append(f"{layer}:{copy.copy_id}")
            else:
                size += copy.size_bytes
        layers[layer] = quantity(size, "byte_copy", missing)
        total += size
        unknown += missing
    duties = Tally()
    for duty in DELETION_DUTIES:
        duties.add(**{duty: duty_seconds[duty]})
    return DeletionWork(
        quantity(total, "byte_copy", unknown), layers, tuple(kept), duties.quantity("second")
    )


@dataclass(frozen=True, slots=True)
class BackfillWork:
    """The backfill's work and ``B_peak``, the current load plus the work over the window."""

    work: Quantity
    peak: Quantity


def backfill_work(
    *,
    unit: str,
    partitions: int | None,
    attempt_factor: Number | None,
    parse_map_cost: Number | None,
    versions: int | None,
    assertions_per_version: Number | None,
    write_cost: Number | None,
    review: Number | None,
    coverage_reconciliation: Number | None,
    current_work_per_second: Number | None,
    window_seconds: Number | None,
) -> BackfillWork:
    """F201 ``B_work`` in ``unit`` and ``B_peak`` in ``unit`` per second (module docstring). The
    two unit costs, the review and the reconciliation are in ``unit``; every partition is
    attempted at least once (``attempt_factor``)."""
    if type(unit) is not str or not unit:
        raise EconomicsRefusal("invalid", "work_unit")
    if attempt_factor is not None and exact_value(attempt_factor, "attempt_factor") < 1:
        raise EconomicsRefusal("invalid", "attempt_factor")
    window = maybe_value(window_seconds, "window_seconds")
    if window == 0:
        raise EconomicsRefusal("invalid", "window_seconds")
    tally = Tally()
    tally.add(partitions=count(partitions, "partitions"), attempt_factor=attempt_factor,
              parse_map_cost=parse_map_cost)  # fmt: skip
    tally.add(versions=count(versions, "versions"), assertions_per_version=assertions_per_version,
              write_cost=write_cost)  # fmt: skip
    tally.add(review=review)
    tally.add(coverage_reconciliation=coverage_reconciliation)
    work = tally.quantity(unit)
    peak = Tally()
    peak.add(current_work_per_second=current_work_per_second)
    peak.unknown += tally.unknown
    if window is None:
        peak.unknown.append("window_seconds")
    else:
        peak.total += tally.total / window
    return BackfillWork(work, peak.quantity(f"{unit}/second"))
