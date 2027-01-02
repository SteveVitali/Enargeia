"""Correction, deletion and backfill work (F201 /models/6 to /models/8; ADR-252 §5).

The packet gives these models as equations and sensitivity axes, with no worked result. The numbers
here are the tests' own small inputs, each expected value worked out from the equation beside it.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.economics import (
    COPY_LAYERS,
    CORRECTION_COSTS,
    DELETION_DUTIES,
    CausalStep,
    EconomicsRefusal,
    Money,
    PhysicalCopy,
    backfill_work,
    correction_work,
    deletion_work,
)
from tests.support.economics import f201

T0 = datetime(2026, 3, 1, tzinfo=UTC)


def _model(name: str) -> dict[str, Any]:
    found: dict[str, Any] = next(m for m in f201()["models"] if m["id"] == name)
    return found


def _correction(**changes: Any) -> Any:
    base: dict[str, Any] = {
        "edges": [("a1", "d1"), ("a1", "d2"), ("a2", "d2"), ("a1", "d1")],
        "replayed_assertions": ["a1", "a2", "a1"], "rebuilt_projections": ["p1"],
        "recipient_obligations": ["r1", "r2"],
        "costs": {name: Money(Decimal("0.5"), "USD") for name in CORRECTION_COSTS},
        "steps": [CausalStep("detect", 5), CausalStep("replay", 10, ("detect",)),
                  CausalStep("notice", 2, ("detect",)),
                  CausalStep("publish", 1, ("replay", "notice"))],
        "barrier_at": T0, "completed_at": T0 + timedelta(hours=1),
    }  # fmt: skip
    return correction_work(**(base | changes))


def test_a_correction_counts_each_affected_thing_once() -> None:
    found = _correction()
    assert found.work.value == 3 + 2 + 1 + 2  # distinct edges, assertions, projections, recipients
    assert found.fanout == {"a1": 2, "a2": 1}
    assert found.cost == {"USD": 3} and found.unknown_costs == ()
    # The longest causal path (5 + 10 + 1), not the 18 seconds of every step.
    assert found.critical_propagation.value == 16
    assert found.barrier_first is True


def test_a_corrections_unknowns_are_named_never_zero() -> None:
    found = _correction(
        recipient_obligations=None, edges=None,
        costs={name: None if name == "review" else Money(1, "USD") for name in CORRECTION_COSTS},
        steps=[CausalStep("detect", 5), CausalStep("replay", None, ("detect",))],
        barrier_at=None,
    )  # fmt: skip
    assert found.work.value is None and found.fanout is None
    assert found.work.unknown == ("edges", "recipient_obligations")
    assert found.cost is None and found.known_cost == {"USD": 5}
    assert found.unknown_costs == ("review",)
    assert (found.critical_propagation.value, found.critical_propagation.unknown) == (
        None, ("replay",)
    )  # fmt: skip
    assert found.barrier_first is None
    assert _correction(steps=None).critical_propagation.unknown == ("steps",)
    assert _correction(edges=[], replayed_assertions=[]).work.value == 3  # none is not unknown


def test_no_step_given_is_an_unknown_duration_unless_there_is_no_work() -> None:
    # The second re-review's MINOR-2: steps=[] beside real work was a known 0 seconds.
    nothing: dict[str, Any] = {"edges": [], "replayed_assertions": [], "rebuilt_projections": [],
                               "recipient_obligations": []}  # fmt: skip
    for changes in ({}, nothing | {"recipient_obligations": ["r1"]}, nothing | {"edges": None}):
        critical = _correction(steps=[], **changes).critical_propagation
        assert (critical.value, critical.reason, critical.unknown) == (
            None, "inputs_unknown", ("steps",)
        )  # fmt: skip
    none = _correction(steps=[], **nothing)
    assert (none.work.value, none.critical_propagation.value) == (0, 0)
    assert _correction(steps=None, **nothing).critical_propagation.unknown == ("steps",)


def test_a_barrier_at_or_after_completion_did_not_come_first() -> None:
    assert _correction(completed_at=T0).barrier_first is False


def test_the_packets_fanout_axis_is_a_count_of_distinct_edges() -> None:
    for fanout in f201()["sensitivity_axes"]["correction_fanout"]:
        found = _correction(edges=[("a", str(i)) for i in range(fanout)])
        assert found.fanout == {"a": fanout} and found.work.value == fanout + 5


def _copies(**changes: Any) -> dict[str, Any]:
    return {layer: [PhysicalCopy(f"{layer}-1", 10)] for layer in COPY_LAYERS} | changes


def _duties(**changes: Any) -> dict[str, Any]:
    return dict.fromkeys(DELETION_DUTIES, 3) | changes


def test_a_deletion_covers_every_layer_and_lists_what_it_leaves() -> None:
    equation = _model("deletion")["equation"]
    layers = equation.split("copies incl ")[1].split(")")[0]
    assert (*layers.split(",")[:-1], "evaluation_model_evidence") == COPY_LAYERS
    assert layers.endswith(",eval/model evidence")
    duties = equation.split("D_work=")[1].replace(" ", "_")
    assert tuple(duties.split("+")) == DELETION_DUTIES
    kept = [PhysicalCopy("b1", 10), PhysicalCopy("b2", 99, "retained_by_policy"),
            PhysicalCopy("b3", None, "unavailable")]  # fmt: skip
    found = deletion_work(_copies(backup=kept, cache=[]), _duties())
    assert found.copy_bytes.value == 7 * 10 and found.work_seconds.value == 15
    assert found.not_deleted == (("backup", "b2", "retained_by_policy"),
                                 ("backup", "b3", "unavailable"))  # fmt: skip
    assert found.layer_bytes["cache"].value == 0 and found.layer_bytes["backup"].value == 10


def test_an_unenumerated_layer_or_unmeasured_copy_leaves_the_bytes_unknown() -> None:
    found = deletion_work(_copies(index=None, raw=[PhysicalCopy("r1", None)]), _duties(verify=None))
    assert (found.copy_bytes.value, found.copy_bytes.unknown) == (None, ("raw:r1", "index"))
    assert found.layer_bytes["export"].value == 10
    assert (found.work_seconds.value, found.work_seconds.unknown) == (None, ("verify",))


def _backfill(**changes: Any) -> Any:
    base: dict[str, Any] = {
        "unit": "CPU_second", "partitions": 100, "attempt_factor": Decimal("1.2"),
        "parse_map_cost": 2, "versions": 1000, "assertions_per_version": 15,
        "write_cost": Decimal("0.01"), "review": 40, "coverage_reconciliation": 20,
        "current_work_per_second": Decimal("0.5"), "window_seconds": 900,
    }  # fmt: skip
    return backfill_work(**(base | changes))


def test_a_backfill_adds_its_work_and_its_peak_overlaps_the_current_load() -> None:
    found = _backfill()
    # 100 x 1.2 x 2 + 1000 x 15 x 0.01 + 40 + 20 = 450; 0.5 + 450/900 = 1.
    assert (found.work.value, found.work.unit) == (450, "CPU_second")
    assert (found.peak.value, found.peak.unit) == (1, "CPU_second/second")
    thirds = _backfill(window_seconds=1350)
    assert (thirds.peak.value, thirds.peak.reason) == (None, "non_terminating_decimal")
    assert thirds.peak.exact == Fraction(1, 2) + Fraction(1, 3)


def test_a_backfills_unknown_window_or_input_is_named() -> None:
    assert "window unknown" in _model("backfill")["constraints"]
    unknown_window = _backfill(window_seconds=None)
    assert unknown_window.work.value == 450
    assert (unknown_window.peak.value, unknown_window.peak.unknown) == (None, ("window_seconds",))
    unread = _backfill(review=None, current_work_per_second=None)
    assert (unread.work.value, unread.work.unknown) == (None, ("review",))
    assert unread.peak.unknown == ("current_work_per_second", "review")
    # No version costs nothing to write, whatever a write costs.
    assert _backfill(versions=0, write_cost=None).work.value == 300


@pytest.mark.parametrize(
    ("act", "code"),
    [
        (lambda: _correction(costs={}), "correction_costs_incomplete"),
        (lambda: _correction(barrier_at=datetime(2026, 3, 1)), "instant_naive"),
        (lambda: _correction(steps=[CausalStep("a", 1), CausalStep("a", 1)]),
         "causal_step_repeated"),
        (lambda: _correction(steps=[CausalStep("a", 1, ("b",))]), "causal_step_missing"),
        (lambda: _correction(steps=[CausalStep("a", 1, ("b",)), CausalStep("b", 1, ("a",))]),
         "causal_cycle"),
        (lambda: deletion_work({}, _duties()), "copy_layers_incomplete"),
        (lambda: deletion_work(_copies(), {}), "deletion_duties_incomplete"),
        (lambda: deletion_work(_copies(raw=[PhysicalCopy("x", 1)] * 2), _duties()),
         "copy_repeated"),
        # One physical copy listed under two layers would be two copies' bytes.
        (lambda: deletion_work(_copies(raw=[PhysicalCopy("x", 1)], cache=[PhysicalCopy("x", 1)]),
                               _duties()), "copy_repeated"),
        (lambda: PhysicalCopy("x", -1), "copy_bytes_count"),
        (lambda: PhysicalCopy("x", 1, "erased_remotely"), "copy_disposition"),
        (lambda: _backfill(attempt_factor=Decimal("0.9")), "attempt_factor"),
        (lambda: _backfill(window_seconds=0), "window_seconds"),
        (lambda: _backfill(unit=""), "work_unit"),
        (lambda: _backfill(partitions=1.5), "partitions_count"),
    ],
)  # fmt: skip
def test_a_malformed_burden_is_refused(act: Any, code: str) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        act()
    assert refused.value.code == code
