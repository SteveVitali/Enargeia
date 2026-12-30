"""The G6 control-demand planning fixture, reproduced from its own drivers (ADR-252 §5)."""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.economics import EconomicsRefusal, RetainedObjects, control_demand
from engine.economics.control_demand import INTERPRETATION
from tests.support.economics import g6_contract

# The drivers that are not plain counts are passed apart.
_APART = {"retained_objects", "provider_GB_per_head"}


def _fixture() -> dict[str, Any]:
    found: dict[str, Any] = g6_contract()["control_demand"]
    return found


def _demand(changes: dict[str, Any] | None = None, **objects: dict[str, Any]) -> Any:
    raw = _fixture()["drivers"]
    drivers = {name: value for name, value in raw.items() if name not in _APART} | (changes or {})
    retained = []
    for row in raw["retained_objects"]:
        fields = {
            "family": row["family"], "driver": row["driver"],
            "objects_per_driver": row["objects_per_driver"], "copies": row["copies"],
            "ttl_days": row["ttl_days"], "gb_per_object": Decimal(row["provider_GB_per_object"]),
            "writes_per_object": row.get("writes_per_object", 1),
        }  # fmt: skip
        retained.append(RetainedObjects(**(fields | objects.get(row["family"], {}))))
    return control_demand(drivers, retained, gb_per_head=Decimal(raw["provider_GB_per_head"]))


def test_the_fixture_reproduces_its_requests_and_retained_storage() -> None:
    fixture, demand = _fixture()["fixture"], _demand()
    assert demand.transitions.value == fixture["control_mutations"] == 1582
    assert demand.gates.value == 45000  # G6 section 3: 10,000 + 200 x 160 + 3,000
    assert (demand.class_a.value, demand.class_b.value) == (4174, 93344)
    # 20 + 7 + 1 + 0.000022 + 7/300000 GB-month has no finite decimal, so the exact fraction is
    # kept. The packet writes it to 28 digits, which is what it rounds to.
    total = demand.physical_gb_month
    assert (total.value, total.reason) == (None, "non_terminating_decimal")
    assert total.exact == 28 + Fraction(22, 10**6) + Fraction(7, 300000)
    to_28_digits = Context(prec=28, rounding=ROUND_HALF_EVEN).divide(
        Decimal(total.exact.numerator), Decimal(total.exact.denominator)
    )
    assert to_28_digits == Decimal(fixture["physical_GB_month"])
    assert str(to_28_digits).startswith("28.00004533")
    families = {name: found.exact for name, found in demand.retained.items()}
    assert families == {"source": 20, "backup": 7, "export": 1,
                        "effect-witness": Fraction(7, 300000)}  # fmt: skip
    assert demand.database_heads_gb.value == Decimal("0.000022")  # separate, not in the total
    assert demand.interpretation == INTERPRETATION


def _added(more: Any, base: Any) -> tuple[Any, ...]:
    return tuple(
        getattr(more, name).exact - getattr(base, name).exact
        for name in ("transitions", "class_a", "class_b", "physical_gb_month")
    )


def test_the_packets_marginal_costs_hold() -> None:
    # G6 section 3: one more source run, a third source copy, one more effect reservation.
    base = _demand()
    assert _added(_demand({"source_runs": 31}), base) == (2, 24, 4, Fraction(2, 3))
    assert _added(_demand(source={"copies": 3}), base) == (0, 300, 0, 10)
    effect = _added(_demand({"effect_reservations": 101}), base)
    assert effect[:3] == (1, 4, 3) and effect[3] > 0


def test_the_head_copies_of_each_store_are_their_own() -> None:
    # The fixture has one copy of each, so it cannot tell which count was read.
    base, more = _demand(), _demand({"PG_copies_per_head": 3})
    assert more.database_heads_gb.value == 3 * base.database_heads_gb.value
    assert more.physical_gb_month.exact == base.physical_gb_month.exact
    objects = _demand({"R2_copies_per_head": 2})
    assert objects.database_heads_gb.value == base.database_heads_gb.value
    assert objects.physical_gb_month.exact - base.physical_gb_month.exact == Fraction(22, 10**6)


@pytest.mark.parametrize(("size", "chunks"), [(0, 1), (1, 1), (65536, 1), (65537, 2)])
def test_an_empty_response_still_gates_and_one_more_byte_adds_a_gate(
    size: int, chunks: int
) -> None:
    base = _demand({"ordinary_responses": 0}).gates.value
    assert _demand({"ordinary_response_bytes": size}).gates.value - base == 10000 * chunks


@pytest.mark.parametrize(("seconds", "renewals"), [(180, 8), (181, 9), (20, 0), (0, 0)])
def test_renewals_stop_before_the_job_completes(seconds: int, renewals: int) -> None:
    base = _demand({"jobs": 0}).transitions.value
    found = _demand({"job_seconds": seconds}).transitions.value
    assert found - base == 100 * (2 + renewals)


def test_an_unknown_driver_leaves_what_needs_it_null_and_named() -> None:
    demand = _demand({"job_seconds": None})
    assert (demand.transitions.value, demand.transitions.unknown) == (None, ("job_seconds",))
    assert demand.class_a.unknown == demand.class_b.unknown == ("job_seconds",)
    assert demand.gates.value == 45000 and demand.physical_gb_month.exact is not None
    unsized = _demand(source={"gb_per_object": None})
    assert unsized.physical_gb_month.reason == "inputs_unknown"
    assert unsized.physical_gb_month.unknown == ("gb_per_object",)
    assert unsized.retained["backup"].value == 7 and unsized.class_a.value == 4174
    undated = _demand({"days": None})
    assert undated.physical_gb_month.unknown == ("days",)
    unchecked = _demand({"verification_reads_per_mutation": None})
    assert unchecked.class_b.unknown == ("verification_reads_per_mutation",)


@pytest.mark.parametrize(
    ("act", "code"),
    [
        (lambda: control_demand({}, [], gb_per_head=1), "control_drivers_incomplete"),
        (lambda: _demand({"jobs": -1}), "driver_count"),
        (lambda: _demand({"jobs": True}), "driver_count"),
        (lambda: _demand({"days": 0}), "driver_period"),
        (lambda: _demand({"renew_every_seconds": 0}), "driver_period"),
        (lambda: _demand(source={"driver": "invented"}), "retained_driver"),
        (lambda: _demand(source={"writes_per_object": 0}), "retained_writes"),
        (lambda: _demand(source={"family": "backup"}), "retained_family_repeated"),
    ],
)
def test_a_malformed_driver_is_refused(act: Any, code: str) -> None:
    with pytest.raises(EconomicsRefusal) as refused:
        act()
    assert refused.value.code == code
