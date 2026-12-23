"""What a run's coverage supports (C201 §9, I10, EX2; REQ-P2-DISC-0010): an unknown denominator
stays unknown; a complete mutable sweep supports only ``not_seen_during_sweep``; a partial run
supports no absence at all; only a complete immutable (validator-bound) frame supports
``not_observed_in_declared_view_only``, and a resumed sweep never inherits a stronger claim.
Isolated synthetic fixtures: fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime

from tests.support.acquisition import (
    EXPORT,
    AcquisitionWorld,
    RangeFile,
    Scripted,
    acquisition_world,
    ok,
    page,
)

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def test_a_complete_mutable_sweep_supports_only_not_seen_during_sweep(
    acquisition: AcquisitionWorld,
) -> None:
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(3, more=False))]
    run = world.plan()
    world.step(run.run_id)
    coverage = world.view(run.run_id).coverage
    assert coverage["denominator"] is None
    assert (coverage["completeness"], coverage["absence"]) == ("unknown", "not_seen_during_sweep")
    assert coverage["observed_rows"] == 3


def test_a_partial_run_supports_no_absence(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [Scripted(500, (), (b"",))]
    run = world.plan()
    world.step(run.run_id)
    coverage = world.view(run.run_id).coverage
    assert (coverage["completeness"], coverage["absence"]) == ("partial", "none")
    assert coverage["missing_partitions"] == [run.partitions[0]["id"]]


def test_only_a_complete_immutable_frame_supports_declared_view_absence() -> None:
    world = acquisition_world(
        T0,
        templates=(EXPORT,),
        capabilities=("bulk", "range_resume"),
        wire_bytes=64,
        decoded_bytes=64,
    )
    world.exchange.files["/exports/permits.json"] = RangeFile(b"y" * 100)
    run = world.plan()
    world.step(run.run_id)
    coverage = world.view(run.run_id).coverage
    assert (coverage["completeness"], coverage["absence"]) == (
        "complete_in_frame",
        "not_observed_in_declared_view_only",
    )
    assert coverage["denominator"] is None  # the source declared no count; none is inferred


def test_the_frame_keeps_its_denominator_unknown(acquisition: AcquisitionWorld) -> None:
    run = acquisition.plan()
    frame = run.plan["frame"]
    assert frame["expected_rows"]["value"] is None
    assert frame["expected_rows"]["unknown"] is not None
