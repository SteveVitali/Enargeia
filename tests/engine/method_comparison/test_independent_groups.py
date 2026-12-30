"""A stratum is sufficient by its independent untouched groups, never by its rows (ADR-261 §1)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.evaluation_design import UNTOUCHED, untouched_groups
from engine.method_comparison import Comparison
from tests.support.evaluation_design import binomial_protocol, ext_ref, http_protocol, study_bodies
from tests.support.method_comparison import (
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    refused,
)


def _strata(minimum: int, *more: tuple[dict[str, Any], int]) -> dict[str, Any]:
    bodies = study_bodies()
    first = bodies["strata"]["cells"][0]
    cells = [first | {"minimum_count": minimum}, *(first | cell for cell, _ in more)]
    per = [
        {"stratum_id": c["cell_id"], "minimum_count": n, "on_shortfall": "inconclusive"}
        for c, n in zip(cells, (minimum, *(n for _, n in more)), strict=True)
    ]
    return {
        "strata": bodies["strata"] | {"cells": cells},
        "minimum": bodies["minimum"] | {"per_stratum": per},
    }


def _judged(world: ComparisonWorld) -> tuple[Any, Comparison]:
    run = world.lock_all(world.reviewed(SUPPORTED))
    return run, world.compared(run)


def test_rows_of_every_role_never_reach_a_minimum_of_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Five rows of all five roles hold two untouched groups: a minimum of five is not met,
    although the frozen cell counts its five rows as sufficient."""
    world = claimable_world(monkeypatch, **_strata(5))
    assert world.base.frame is not None
    (frozen,) = world.base.frame.frozen["strata"]
    assert (frozen["count"], frozen["state"]) == (5, "sufficient")
    run, comparison = _judged(world)
    assert comparison.blockers == ("stratum_insufficient:S",)
    assert "stratum_independent_groups:S:2_of_5" in comparison.omissions
    with refused("invalid", "claim_blocked:stratum_insufficient:S"):
        world.propose(run, decision="approve")


def test_exactly_the_minimum_of_groups_is_sufficient(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _judged(claimable_world(monkeypatch, **_strata(2)))[1].blockers == ()


def test_a_stratum_of_development_rows_holds_no_group(monkeypatch: pytest.MonkeyPatch) -> None:
    """A required stratum whose only row is a development row supports nothing."""
    bodies = study_bodies()
    rows = [dict(o) for o in bodies["manifest"]["opportunities"]]
    next(o for o in rows if o["opportunity_id"] == "dev")["jurisdiction"] = "elsewhere"
    place = {"dimension": "jurisdiction", "value": "elsewhere"}
    elsewhere = {"cell_id": "T", "minimum_count": 1, "dimension_values": [place]}

    def protocol(refs: Any) -> Any:
        body = binomial_protocol(http_protocol(refs))
        next(o for o in body["opportunities"] if o["opportunity_id"] == "dev")["stratum_id"] = "T"
        return body

    world = claimable_world(
        monkeypatch, manifest=bodies["manifest"] | {"opportunities": rows}, protocol=protocol,
        **_strata(1, (elsewhere, 1)),
    )  # fmt: skip
    comparison = _judged(world)[1]
    assert "stratum_insufficient:T" in comparison.blockers
    assert "stratum_independent_groups:T:0_of_1" in comparison.omissions


def _row(name: str, role: str = UNTOUCHED, state: str = "unexposed") -> dict[str, Any]:
    return {"opportunity_id": name, "analytic_role": role, "exposure": {"state": state},
            "dependence_group_id": f"g-{name}"}  # fmt: skip


_ROWS = [
    _row("a"), _row("b"), _row("c", state="exposed"), _row("d", "development"),
    _row("e", "calibration"), _row("f", "purposive_challenge"),
]  # fmt: skip


def _source(name: str) -> list[dict[str, Any]]:
    return [ext_ref("Source", name)]


def _count(rows: list[dict[str, Any]], **changes: dict[str, Any]) -> int:
    bodies = study_bodies()
    first = bodies["manifest"]["opportunities"][0]
    held = {
        r["opportunity_id"]: first
        | {"opportunity_id": r["opportunity_id"], "source_refs": _source(r["opportunity_id"])}
        | changes.get(r["opportunity_id"], {})
        for r in rows
    }
    return untouched_groups(bodies["strata"]["cells"][0], rows, held, ["source"])


def test_only_unexposed_untouched_groups_are_counted() -> None:
    assert _count(_ROWS) == 2
    assert _count(_ROWS[2:]) == 0


def test_rows_that_share_a_group_or_a_grouping_value_are_one_group() -> None:
    one = [dict(_ROWS[0]), _ROWS[1] | {"dependence_group_id": "g-a"}]
    assert _count(one) == 1
    assert _count(_ROWS[:2], b={"source_refs": _source("a")}) == 1


def test_a_chain_of_shared_values_is_one_group() -> None:
    """a and b share nothing, and c shares one value with each: the three are one group."""
    rows = [_ROWS[0], _ROWS[1], _ROWS[0] | {"opportunity_id": "z", "dependence_group_id": "g-b"}]
    assert _count(rows, z={"source_refs": _source("a")}) == 1
