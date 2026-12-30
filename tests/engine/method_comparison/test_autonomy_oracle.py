"""The pinned AUTO01 comparison: ten identical opportunities, three arms, no promotion."""

from __future__ import annotations

import json
from decimal import Decimal
from fractions import Fraction
from typing import Any

import pytest

from engine.evaluation_runs import Observation
from tests.support.evaluation_design import opportunity, split_body, study_bodies
from tests.support.evaluation_runs import claim
from tests.support.method_comparison import ComparisonWorld, comparison_world, cost_pair, refused
from tests.support.paths import DESIGN

ROWS = tuple(f"o{n:02}" for n in range(1, 11))
ARMS = {"arm-baseline": "baseline", "arm-fixed": "model", "arm-agent": "agent"}


def _case() -> dict[str, Any]:
    cases = json.loads((DESIGN / "engine-phase2/F201-oracles.json").read_bytes())
    found: dict[str, Any] = next(
        c for c in cases["semantic_discovery_identity_autonomy_cases"] if c.get("id") == "AUTO01"
    )
    return found


def _world() -> ComparisonWorld:
    """Ten held-out opportunities; each arm emits the oracle's supported and wrong counts."""
    entries = [
        opportunity(o, family_id="H3", jurisdiction="synthetic", time_window="2026-01",
                    entity_cluster=None, task_kind="fixture accuracy")
        for o in ROWS
    ]  # fmt: skip
    world = comparison_world(
        None,
        manifest=study_bodies()["manifest"] | {"opportunities": entries},
        split=split_body(
            grouping_dimensions=["source"],
            assignments=[{"opportunity_id": o, "partition": "heldout", "group_key": f"g-{o}"}
                         for o in ROWS],
        ),
    )  # fmt: skip
    supported = {"arm-baseline": 8, "arm-fixed": 9, "arm-agent": 1}
    reports = world.base.observations.reports
    for arm, count in supported.items():
        for index, row in enumerate(ROWS):
            released = index < count or (arm == "arm-fixed" and index == 9)
            status = Observation("emitted", claim(row)) if released else Observation("abstained")
            reports[(arm, row)] = status
    for arm, cash in zip(ARMS, (1, 2, Decimal("0.2")), strict=True):
        world.costs.answers[arm] = [cost_pair(arm, cash)]
    return world


def _truth() -> dict[str, str]:
    return {row: "contradicted" if row == "o10" else "supported" for row in ROWS}


def test_the_oracle_case_is_the_pinned_one() -> None:
    assert _case()["id"] == "AUTO01"
    text = json.dumps(_case())
    assert "none_from_synthetic_evidence" in text


def test_auto01_counts_costs_and_yields_stay_apart() -> None:
    """The model's one wrong release and the agent's nine abstentions are visible beside costs
    that never change any of them."""
    world = _world()
    comparison = world.compared(world.reviewed(_truth()))
    arms = {a["arm_ref"]["id"]: a for a in comparison.document["arms"]}
    counts = {name: (a["outcome_counts"]["correct"], a["outcome_counts"]["incorrect"],
                     a["outcome_counts"]["abstained"]) for name, a in arms.items()}  # fmt: skip
    assert counts == {"arm-baseline": (8, 0, 2), "arm-fixed": (9, 1, 0), "arm-agent": (1, 0, 9)}
    for name, yielded, error in (
        ("arm-baseline", 8, Fraction(0)), ("arm-fixed", 9, Fraction(1, 10)),
        ("arm-agent", 1, Fraction(0)),
    ):  # fmt: skip
        metrics = {m["metric_id"]: m for m in reversed(arms[name]["metrics"])}
        assert (metrics["useful_yield"]["numerator"], metrics["useful_yield"]["denominator"]) == (
            yielded, 10)  # fmt: skip
        assert float(metrics["material_error"]["estimate"]) == float(error)
        assert len(arms[name]["cost_readout_refs"]) == 1
    assert comparison.eligibility == "inconclusive"


@pytest.mark.parametrize("index", [0, 1, 2])
def test_auto01_promotes_no_arm(index: int) -> None:
    """Neither the cheapest arm, the highest yield nor the clean baseline is approved from
    synthetic evidence; each rejection is recorded."""
    world = _world()
    run = world.reviewed(_truth())
    with refused("invalid", "claim_blocked:study_protocol_absent"):
        world.propose(run, index=index, decision="approve")
    assert world.propose(run, index=index).decision == "reject"
