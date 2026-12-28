"""Metric policies keep an undefined gating threshold as a draft (never a default); split policies
derive their own assignment, partition and contamination refs and keep a failed check."""

from __future__ import annotations

import copy

from engine.codec import JsonNumber, parse
from engine.evaluation_design import METRIC_KIND, SPLIT_KIND, derive_split
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    DesignWorld,
    ext_ref,
    metric,
    metric_policy_body,
    split_body,
)


def _authored(world: DesignWorld) -> dict[str, dict[str, str]]:
    world.build()
    return {
        "MinimumSamplePolicy": world.refs["minimum"],
        "ConfidenceMethod": world.refs["confidence"],
        "PromotionPredicate": world.refs["promotion"],
    }


def test_a_gating_metric_without_a_threshold_keeps_the_policy_a_draft(world: DesignWorld) -> None:
    authored = _authored(world)
    gating = metric(direction="at_least", threshold=None)
    draft = world.create(METRIC_KIND, metric_policy_body(authored, metrics=[gating]))
    assert draft.lifecycle == "draft"
    assert draft.head.body()["metrics"][0]["threshold"] is None
    adopted = world.create(
        METRIC_KIND,
        metric_policy_body(authored, metrics=[metric(direction="at_least", threshold=0.9)]),
    )
    assert adopted.lifecycle == "proposed"
    reported = world.create(METRIC_KIND, metric_policy_body(authored, metrics=[metric()]))
    assert reported.lifecycle == "proposed"


def test_a_threshold_is_kept_as_its_exact_decimal(world: DesignWorld) -> None:
    authored = _authored(world)
    written = parse(b'{"t": 0.1}')["t"]
    assert type(written) is JsonNumber
    for threshold, exact in ((written, "0.1"), (0.25, "0.25"), (3, "3")):
        body = metric_policy_body(authored, metrics=[metric(direction="at_most", threshold=0)])
        body["metrics"][0]["threshold"] = threshold
        state = world.create(METRIC_KIND, body)
        assert str(state.head.body()["metrics"][0]["threshold"]) == exact


def test_a_metric_policy_cites_exact_recorded_versions(world: DesignWorld) -> None:
    authored = _authored(world)
    forged = copy.deepcopy(authored)
    forged["ConfidenceMethod"]["digest"] = "0" * 64
    unresolved = refusal(lambda: world.create(METRIC_KIND, metric_policy_body(forged)))
    assert (unresolved.kind, unresolved.code, unresolved.pointer) == (
        "invalid",
        "reference_unresolved",
        "/confidence_method_ref",
    )
    swapped = authored | {"ConfidenceMethod": authored["MinimumSamplePolicy"]}
    wrong = refusal(lambda: world.create(METRIC_KIND, metric_policy_body(swapped)))
    assert wrong.code == "reference_not_exact"
    foreign = authored | {"PromotionPredicate": ext_ref("PromotionPredicate", "p")}
    outside = refusal(lambda: world.create(METRIC_KIND, metric_policy_body(foreign)))
    assert outside.code == "reference_not_exact"


def test_the_split_derivation_is_the_servers_and_deterministic(world: DesignWorld) -> None:
    state = world.create(SPLIT_KIND, split_body())
    derived = state.derived_document()
    assert derived is not None
    assert derived["contamination_state"] == "passed"
    assert derived["violating_group_keys"] == []
    assert derive_split(state.record_id, "1", split_body()) == derived
    refs = [derived[m] for m in derived if m.endswith("_ref")]
    assert len({r["digest"] for r in refs}) == len(refs) == 5
    other = derive_split(state.record_id, "1", split_body(grouping_dimensions=["source"]))
    assert other["assignment_manifest_ref"] == derived["assignment_manifest_ref"]
    moved = split_body()
    moved["assignments"][0]["partition"] = "heldout"
    assert (
        derive_split(state.record_id, "1", moved)["heldout_partition_ref"]
        != derived["heldout_partition_ref"]
    )


def test_a_group_in_two_partitions_is_recorded_as_a_failed_check(world: DesignWorld) -> None:
    body = split_body()
    body["assignments"][1]["group_key"] = body["assignments"][0]["group_key"]
    state = world.create(SPLIT_KIND, body)
    derived = state.derived_document() or {}
    assert state.lifecycle == "failed"
    assert derived["contamination_state"] == "failed"
    assert derived["violating_group_keys"] == ["g-o1"]


def test_an_opportunity_assigned_twice_is_refused(world: DesignWorld) -> None:
    body = split_body()
    body["assignments"].append(dict(body["assignments"][0], partition="heldout"))
    twice = refusal(lambda: world.create(SPLIT_KIND, body))
    assert (twice.code, twice.pointer) == ("assignment_duplicated", "/assignments/4/opportunity_id")
