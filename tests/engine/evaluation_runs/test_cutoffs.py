"""A study protocol's declared cutoffs at production (x-study-enforcement SP-RUN: "features/
evidence/labels obey exact declared cutoffs"; ADR-247 §5): only labels recorded by the
``label_cutoff`` count, an output whose latest feature is after the ``feature_cutoff`` or not
reported is ``unknown_truth`` (never relabeled and never dropped from the denominator), and a run
with no protocol has no cutoff to apply."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from tests.support.evaluation_runs import RunWorld, run_world


def _instant(world: RunWorld, name: str) -> datetime:
    assert world.protocol is not None
    return datetime.fromisoformat(str(world.protocol.head.body()[name]).replace("Z", "+00:00"))


def _rows(run: Any, arm: int = 0) -> dict[str, dict[str, Any]]:
    return {r["opportunity_id"]: r for r in run.outcomes[arm].accounting["rows"]}


def test_a_label_recorded_after_the_label_cutoff_is_no_truth(world: RunWorld) -> None:
    run = world.admit(world.charter())
    world.design.clock = _instant(world, "label_cutoff")  # the next record is one second later
    world.label_truth("u1", "supported")
    rows = _rows(world.produce(run))
    assert (rows["u1"]["bucket"], rows["u1"]["reason"]) == (
        "unknown_truth",
        "truth_after_label_cutoff",
    )
    counts = world.runs.run(world.design.realm, run.run_id, tenant_id=run.tenant_id)
    assert counts is not None
    assert sum(counts.outcomes[0].accounting["buckets"].values()) == len(rows)


def test_a_late_label_never_disputes_a_timely_one(world: RunWorld) -> None:
    world.label_truth("u1", "supported")
    run = world.admit(world.charter())
    world.design.clock = _instant(world, "label_cutoff")
    world.label_truth("u1", "contradicted", actor="principal-late-labeler")
    assert _rows(world.produce(run))["u1"]["bucket"] == "correct"


def test_a_label_at_the_cutoff_counts(world: RunWorld) -> None:
    run = world.admit(world.charter())
    world.design.clock = _instant(world, "label_cutoff") - timedelta(seconds=1)
    world.label_truth("u1", "supported")  # recorded exactly at the cutoff
    assert _rows(world.produce(run))["u1"]["bucket"] == "correct"


def test_a_feature_after_the_feature_cutoff_is_unknown(world: RunWorld) -> None:
    world.label_truth("u1", "supported")
    world.observations.features_at = _instant(world, "feature_cutoff") + timedelta(microseconds=1)
    rows = _rows(world.produce(world.admit(world.charter())))
    assert (rows["u1"]["bucket"], rows["u1"]["reason"]) == ("unknown_truth", "feature_after_cutoff")


def test_an_unreported_feature_time_is_unknown(world: RunWorld) -> None:
    world.label_truth("u1", "supported")
    world.observations.features_at = None
    rows = _rows(world.produce(world.admit(world.charter())))
    assert (rows["u1"]["bucket"], rows["u1"]["reason"]) == (
        "unknown_truth",
        "feature_time_unreported",
    )


def test_the_current_read_applies_the_same_cutoffs() -> None:
    """A label recorded after the cutoff never changes a stored readout's truth at the read."""
    world = run_world("A")
    world.label_truth("u1", "supported")
    world.label_truth("u2", "contradicted")
    run = world.produce(world.admit(world.charter()))
    world.design.clock = _instant(world, "label_cutoff")
    world.label_truth("u1", "contradicted", actor="principal-late-labeler")
    outcome = run.outcomes[0]
    _, reasons = world.runs.current_readout(
        world.design.realm, run.tenant_id, run, outcome, world.design.tick()
    )
    assert not [r for r in reasons if r.startswith("invalidated:truth_changed")], reasons


def test_a_run_without_a_protocol_has_no_cutoff() -> None:
    world = run_world(None)
    world.observations.features_at = None
    world.label_truth("u1", "supported")
    assert _rows(world.produce(world.admit(world.charter())))["u1"]["bucket"] == "correct"
