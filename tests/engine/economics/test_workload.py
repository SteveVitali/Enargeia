"""Coverage, latency, query and storage arithmetic (F201 /models/4, /5, /9, /10; ADR-252 §5).

The packet gives equations and stipulated P/G volumes, and no measured latency, unit cost or stored
byte. The expected values are worked out from the equations over the packet's volumes or the tests'
own small inputs; no expected p95 is taken from the packet, because it has none.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.economics import (
    EVIDENCE_UNRESOLVED,
    LATENCY_COMPONENTS,
    QUERY_IDS,
    QUERY_PATHS,
    STORAGE_FAMILIES,
    EconomicsRefusal,
    LatencyInterval,
    LatencyOutcome,
    LatencyQuantile,
    QueryClass,
    SourceFrame,
    StorageLevel,
    UsefulDenominator,
    discovery_recall,
    latency_quantile,
    latency_total,
    opportunity_yield,
    query_work,
    storage_byte_months,
)
from tests.support.economics import E201, f201

T0 = datetime(2026, 3, 1, tzinfo=UTC)
DAY = timedelta(days=1)
MONTH = 30 * 86400
REF = {"schema_uri": E201, "kind": "EvaluationReadout", "id": "r1"}


# --- coverage ----------------------------------------------------------------------------------


def test_yield_is_over_every_assigned_opportunity() -> None:
    found = opportunity_yield(UsefulDenominator(3, "independent", REF), 8)
    assert (found.value, found.qualification) == (Decimal("0.375"), EVIDENCE_UNRESOLVED)
    third = opportunity_yield(UsefulDenominator(1, "independent", REF), 3)
    assert (third.value, third.reason, third.exact) == (
        None, "non_terminating_decimal", Fraction(1, 3)
    )  # fmt: skip
    # Every assigned opportunity useful is a yield of exactly 1, not an excess.
    whole = opportunity_yield(UsefulDenominator(8, "independent", REF), 8)
    assert (whole.value, whole.reason, whole.exact) == (1, None, 1)
    for useful, assigned, reason in (
        (UsefulDenominator(3, "self_reported", REF), 8, "useful_unverified"),
        (UsefulDenominator(3, "independent", None), 8, "useful_unverified"),
        (None, 8, "useful_unknown"),
        (UsefulDenominator(0, "independent", REF), 0, "zero_denominator"),
        (UsefulDenominator(3, "independent", REF), None, "assigned_unknown"),
    ):
        null = opportunity_yield(useful, assigned)
        assert (null.value, null.reason, null.qualification) == (None, reason, None)


def test_recall_needs_a_frame_and_counts_a_mirror_lineage_once() -> None:
    unframed = discovery_recall(["s1"], None)
    assert (unframed.recall.value, unframed.recall.reason) == (None, "no_frame")
    lineages = {"s1": "L1", "s1-mirror": "L1", "s2": "L2", "s3": "L3", "s4": "L4"}
    frame = SourceFrame(lineages, REF, ("cell-9",))
    found = discovery_recall(["s1", "s1-mirror", "s3", "elsewhere"], frame)
    assert found.recall.value == Decimal("0.5")  # two of four lineages; the mirror adds none
    assert (found.found, found.missed) == (("L1", "L3"), ("L2", "L4"))
    assert (found.outside_frame, found.unsearched_cells) == (("elsewhere",), ("cell-9",))
    assert discovery_recall([], SourceFrame({}, REF, ())).recall.reason == "zero_denominator"


# --- latency -----------------------------------------------------------------------------------


def test_a_total_latency_needs_every_clock_exact() -> None:
    model = next(m for m in f201()["models"] if m["id"] == "latency")
    named = [term.removeprefix("L_") for term in model["equation"].split(";")[0]
             .split("=")[1].split("+")]  # fmt: skip
    assert tuple(named) == LATENCY_COMPONENTS
    clocks: dict[str, Any] = dict.fromkeys(LATENCY_COMPONENTS, Decimal("1.5"))
    exact = latency_total(clocks)
    assert exact.total.value == exact.at_least == exact.at_most == 12
    ranged = latency_total(clocks | {"queue": LatencyInterval(1, 4)})
    assert (ranged.total.value, ranged.total.unknown) == (None, ("queue",))
    assert (ranged.at_least, ranged.at_most) == (Decimal("11.5"), Decimal("14.5"))
    unknown = latency_total(clocks | {"detection": None, "queue": LatencyInterval(1, None)})
    assert unknown.total.unknown == ("detection", "queue")
    assert (unknown.at_least, unknown.at_most) == (10, None)


def _outcomes(*seconds: int, **others: int) -> list[LatencyOutcome]:
    done = [LatencyOutcome(f"c{i}", "completed", s) for i, s in enumerate(seconds)]
    return done + [LatencyOutcome(f"{state}{i}", state) for state, n in others.items()
                   for i in range(n)]  # fmt: skip


def _quantile(outcomes: list[LatencyOutcome], q: Any) -> LatencyQuantile:
    """The quantile of every assigned attempt: each one's outcome is given."""
    return latency_quantile(outcomes, q, assigned=len(outcomes))


def test_a_quantile_needs_the_outcome_of_every_assigned_attempt() -> None:
    # The second re-review's MINOR-2: one completed attempt of 7 s, the other assigned attempts
    # left out, gave p95 = 7 with no reason.
    p95, one = Decimal("0.95"), _outcomes(7)
    short = latency_quantile(one, p95, assigned=4)
    assert (short.value, short.reason) == (None, "assigned_outcomes_missing")
    assert (short.attempts, short.assigned) == (1, 4)
    unstated = latency_quantile(one, p95, assigned=None)
    assert (unstated.value, unstated.reason, unstated.assigned) == (None, "assigned_unknown", None)
    assert latency_quantile([], p95, assigned=4).reason == "assigned_outcomes_missing"
    whole = latency_quantile(one, p95, assigned=1)
    assert (whole.value, whole.reason, whole.assigned) == (7, None, 1)
    # The same attempts given as unknown leave the quantile unidentified, never 7.
    assert _quantile(_outcomes(7, unknown=3), p95).reason == "quantile_unidentified"


def test_a_quantile_is_never_fabricated() -> None:
    p95 = Decimal("0.95")
    empty = _quantile([], p95)
    assert (empty.value, empty.reason, empty.attempts) == (None, "no_observations", 0)
    assert _quantile(_outcomes(*range(1, 101)), p95).value == 95
    assert _quantile(_outcomes(7), p95).value == 7
    # Rank 9.5 of ten is the tenth: nearest rank never reports a quantile below the asked one.
    assert _quantile(_outcomes(*range(1, 11)), p95).value == 10
    # Ten failures among 100 attempts: the p95 attempt never delivered; the p50 one did.
    failed = _outcomes(*range(1, 91), failed=10)
    beyond = _quantile(failed, p95)
    assert (beyond.value, beyond.reason) == (None, "quantile_never_delivered")
    assert beyond.states["failed"] == 10 and beyond.attempts == 100
    assert _quantile(failed, Decimal("0.5")).value == 50
    # One unknown attempt could be the slowest or the fastest: the median is not identified.
    unknown = _quantile(_outcomes(1, 2, 3, unknown=1), Decimal("0.5"))
    assert (unknown.value, unknown.reason) == (None, "quantile_unidentified")


def test_an_unfinished_attempt_counts_from_the_time_it_had_waited() -> None:
    waited = [*_outcomes(1, 2, 3), LatencyOutcome("t", "timeout", 60)]
    assert _quantile(waited, Decimal("0.75")).value == 3  # it is slower than all three
    assert _quantile(waited, 1).reason == "quantile_unidentified"
    early = [*_outcomes(1, 2, 3), LatencyOutcome("t", "censored", 2)]
    assert _quantile(early, Decimal("0.75")).reason == "quantile_unidentified"


# --- query -------------------------------------------------------------------------------------


def _class(name: str, count: Any, **changes: Any) -> QueryClass:
    base: dict[str, Any] = {
        "queries": frozenset(QUERY_IDS), "paths": frozenset(QUERY_PATHS), "scan_rows": 10,
        "row_cost": Decimal("0.001"), "join_edges": 5, "edge_cost": Decimal("0.002"),
        "policy_checks": Decimal("0.01"), "serialization": Decimal("0.02"),
    }  # fmt: skip
    return QueryClass(name, count, **(base | changes))


def _work(*classes: QueryClass, average: Any = 5, burst: Any = None) -> Any:
    return query_work(classes, average_concurrency=average, burst_concurrency=burst)


def test_query_work_sums_the_whole_mix_with_its_policy_checks() -> None:
    oracle = f201()
    day = oracle["scenarios"]["P"]["query_day"]
    counts = {name: int(day * share) for name, share in oracle["query_mix"].items()}
    assert sum(counts.values()) == day == 1000
    found = _work(*(_class(name, n) for name, n in counts.items()))
    # Each query: 10 x 0.001 + 5 x 0.002 + 0.01 + 0.02 = 0.05 CPU seconds.
    assert (found.work.value, found.work.unit, found.missing) == (50, "CPU_second", ())
    # An unstated burst stays unknown; the average never stands in for it.
    assert (found.average_concurrency, found.burst_concurrency) == (5, None)


def test_a_partial_mix_is_a_named_subtotal() -> None:
    warm = _class("warm", 100, queries=frozenset(QUERY_IDS[:16]),
                  paths=frozenset(QUERY_PATHS) - {"correction", "restore"})  # fmt: skip
    never = _class("never run", 0)  # a class that does not run covers nothing
    found = _work(warm, never)
    assert found.missing == ("Q17", "correction", "restore")
    assert (found.work.value, found.work.unknown) == (None, found.missing)
    assert found.stated.value == 5
    unmeasured = _work(_class("all", 100, row_cost=None))
    assert unmeasured.work.unknown == ("all:row_cost",) == unmeasured.stated.unknown


# --- storage -----------------------------------------------------------------------------------


def _storage(**changes: Any) -> Any:
    families: dict[str, Any] = {name: [StorageLevel(T0, 0)] for name in STORAGE_FAMILIES}
    return storage_byte_months(families | changes, start=T0, end=T0 + 30 * DAY,
                               month_seconds=MONTH)  # fmt: skip


def test_storage_integrates_physical_bytes_over_time_per_family() -> None:
    model = next(m for m in f201()["models"] if m["id"] == "storage")
    listed = model["equation"].split("; ")[1].removesuffix(" counted separately")
    assert tuple(listed.split("+")) == STORAGE_FAMILIES
    documents = f201()["scenarios"]["P"]["document_bytes_retained"]
    found = _storage(document=[StorageLevel(T0, documents)],
                     backup=[StorageLevel(T0 + 10 * DAY, 600), StorageLevel(T0 - DAY, 0),
                             StorageLevel(T0 + 25 * DAY, 0)])  # fmt: skip
    assert found.families["document"].value == documents  # held all month
    assert found.families["backup"].value == 300  # 600 bytes for 15 of 30 days
    assert found.total.value == documents + 300


def test_an_unobserved_span_or_family_is_unknown() -> None:
    late = _storage(index=[StorageLevel(T0 + DAY, 5)])
    assert (late.total.value, late.total.unknown) == (None, ("index",))
    gap = _storage(temp=[StorageLevel(T0, 5), StorageLevel(T0 + DAY, None)], logs=None)
    assert gap.total.unknown == ("temp", "logs") and gap.families["current"].value == 0
    # A gap wholly outside the period is not part of it.
    before = _storage(temp=[StorageLevel(T0 - 2 * DAY, None), StorageLevel(T0, 5)])
    after = _storage(temp=[StorageLevel(T0, 5), StorageLevel(T0 + 30 * DAY, None)])
    assert before.total.value == after.total.value == 5


@pytest.mark.parametrize(
    ("act", "code"),
    [
        (lambda: opportunity_yield(UsefulDenominator(9, "independent", REF), 8),
         "useful_exceeds_assigned"),
        (lambda: SourceFrame({}, {}, ()), "frame_ref_invalid"),
        (lambda: latency_total({}), "latency_components_incomplete"),
        (lambda: LatencyInterval(3, 2), "interval_reversed"),
        (lambda: LatencyOutcome("a", "lost"), "latency_state"),
        (lambda: LatencyOutcome("a", "completed"), "latency_seconds"),
        (lambda: LatencyOutcome("a", "failed", 3), "latency_seconds"),
        (lambda: _quantile([], 0), "quantile"),
        (lambda: _quantile([], 0.95), "quantile_not_exact"),
        (lambda: _quantile([LatencyOutcome("a", "failed")] * 2, 1), "attempt_repeated"),
        (lambda: latency_quantile(_outcomes(1, 2), 1, assigned=1), "outcomes_exceed_assigned"),
        (lambda: latency_quantile([], 1, assigned=-1), "assigned_count"),
        (lambda: _class("a", 1, policy_checks=0), "query_step_disabled"),
        (lambda: _class("a", 1, serialization=0), "query_step_disabled"),
        (lambda: _class("a", 1, scan_rows=-1), "negative_query_cost"),
        (lambda: _class("a", 1, queries=frozenset({"Q18"})), "query_scope"),
        (lambda: _work(_class("a", 1), _class("a", 1)), "query_class_repeated"),
        (lambda: _work(burst=-1), "negative_concurrency"),
        (lambda: storage_byte_months({}, start=T0, end=T0 + DAY, month_seconds=MONTH),
         "storage_families_incomplete"),
        (lambda: storage_byte_months(dict.fromkeys(STORAGE_FAMILIES), start=T0, end=T0,
                                     month_seconds=MONTH), "period_reversed"),
        (lambda: storage_byte_months(dict.fromkeys(STORAGE_FAMILIES), start=T0, end=T0 + DAY,
                                     month_seconds=0), "month_seconds"),
        (lambda: storage_byte_months(dict.fromkeys(STORAGE_FAMILIES), start=datetime(2026, 1, 1),
                                     end=T0, month_seconds=MONTH), "instant_naive"),
        (lambda: StorageLevel(datetime(2026, 1, 1), 5), "instant_naive"),
        (lambda: _storage(temp=[StorageLevel(T0, 5), StorageLevel(T0, 6)]),
         "storage_level_repeated"),
    ],
)  # fmt: skip
def test_a_malformed_workload_is_refused(act: Any, code: str) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        act()
    assert refused.value.code == code
