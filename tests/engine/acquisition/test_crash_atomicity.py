"""Crash, retry, fence and cancellation safety of acquisition runs (C201 §§3 D, 7.2-7.3, EX5;
REQ-ACQ-0001; AC2): a checkpoint, its counters, the evidence manifest and the attempt are
committed together or not at all, at every durable boundary; a holder behind the run's fence
never commits; a cancellation moves the generation before the commit and wins; a retry resumes
from the last checkpoint under the same effect identity and a duplicate fetch keeps its distinct
observation. Isolated synthetic fixtures: fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.acquisition import BOUNDARIES, AcquisitionRefusal, Crash
from tests.support.acquisition import AcquisitionWorld, Scripted, acquisition_world, ok, page
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _world(crash_at: str | None = None) -> AcquisitionWorld:
    world = acquisition_world(T0, crash_at=crash_at)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(10, more=True, start=10))]
    world.exchange.script["/api/permits?offset=20"] = [ok(page(1, more=False, start=20))]
    return world


def _state(world: AcquisitionWorld, run_id: str) -> tuple[Any, ...]:
    view = world.view(run_id)
    evidence = world.runs.evidence_list(REALM, tenant_id=world.tenant)
    return (
        len(view.attempts),
        len(view.checkpoints),
        len(evidence),
        view.checkpoints[-1]["counters"] if view.checkpoints else None,
    )


@pytest.mark.parametrize("boundary", BOUNDARIES)
def test_a_crash_at_any_boundary_leaves_checkpoint_and_counters_consistent(boundary: str) -> None:
    """Killed at a boundary of the second page, the run holds either all of that page's
    attempt, evidence, counters and checkpoint or none of them; the next attempt continues
    from the last durable checkpoint and the run stages with every row counted once."""
    world = _world()
    run = world.plan()
    world.step(run.run_id, pages=1)
    before = _state(world, run.run_id)
    world.crashes.at = boundary
    with pytest.raises(Crash):
        world.step(run.run_id, fence=2, holder="job-b")
    after = _state(world, run.run_id)
    if boundary == "after_commit":
        assert after[:3] == (before[0] + 1, before[1] + 1, before[2] + 1)
    else:
        assert after == before  # nothing of the second page is recorded
    world.step(run.run_id, fence=3, holder="job-c")
    view = world.view(run.run_id)
    assert view.state == "staged"
    counters = {c["name"]: c["spent"] for c in view.checkpoints[-1]["counters"]}
    assert counters["rows"] == 21 and counters["pages"] == 3


def test_a_holder_behind_the_fence_never_commits() -> None:
    """EX5: after B claims the next fence, A's step is refused before any read, and A's
    in-flight read cannot commit (``stale_fence``)."""
    world = _world()
    run = world.plan()
    world.step(run.run_id, fence=2, holder="job-b", pages=1)
    with pytest.raises(AcquisitionRefusal) as refused:
        world.step(run.run_id, fence=1, holder="job-a")
    assert refused.value.code == "stale_fence"
    with pytest.raises(AcquisitionRefusal):
        world.step(run.run_id, fence=2, holder="job-z")  # same fence, another holder
    assert len(world.view(run.run_id).attempts) == 1


def test_a_reclaim_mid_read_refuses_the_old_holders_commit() -> None:
    """A holder whose claim was taken over while its read was in flight commits nothing."""
    world = _world()
    run = world.plan()

    def takeover(boundary: str) -> None:
        if boundary == "after_fetch":
            world.runs.run_step(
                REALM, run.run_id, "job-b", 2, world.clock, world.clock, reservation={"requests": 0}
            )

    world.crashes.hook = takeover  # the boundary seam (BOUNDARIES)
    report = world.step(run.run_id, fence=1, holder="job-a")
    assert report.stopped_reason == "stale_fence" and report.usage["requests"] == 1
    assert world.view(run.run_id).attempts == ()


def test_cancellation_wins_before_the_commit() -> None:
    """A cancel landing while a read is in flight moves the generation: the read is not
    committed, the unfinished partition stays listed ``cancelled``."""
    world = _world()
    run = world.plan()

    def cancel(boundary: str) -> None:
        if boundary == "after_fetch":
            world.runs.cancel(
                REALM,
                run.run_id,
                run.ref(),
                "operator",
                "c-cancel",
                world.now,
                tenant_id=world.tenant,
            )

    world.crashes.hook = cancel
    report = world.step(run.run_id)
    assert report.stopped_reason == "cancelled"
    view = world.view(run.run_id)
    assert view.state == "cancelled" and view.attempts == () and view.generation == 1
    assert view.partition_states[0][1] == "cancelled"
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.cancel(
            REALM, run.run_id, run.ref(), "operator", "c-2", world.now, tenant_id=world.tenant
        )
    assert refused.value.code == "run_finished"


def test_a_retry_resumes_from_the_last_checkpoint_under_the_same_identity() -> None:
    """A failed partition (a transient status) is reopened at its checkpoint: the run keeps its
    plan digest and identity, earlier pages are not fetched again."""
    world = _world()
    world.exchange.script["/api/permits?offset=10"] = [
        Scripted(503, (), (b"",)),
        ok(page(1, more=False, start=10)),
    ]
    run = world.plan()
    world.step(run.run_id)
    failed = world.view(run.run_id)
    assert failed.state == "failed" and failed.partition_states[0][2] == "status:status"
    retried = world.runs.retry(
        REALM, run.run_id, run.ref(), "operator", "c-retry", world.now, tenant_id=world.tenant
    )
    assert retried.digest == run.digest and retried.state == "fetching"
    world.step(run.run_id, fence=2, holder="job-b")
    view = world.view(run.run_id)
    assert view.state == "staged"
    urls = [u for u, _ in world.exchange.sent]
    assert urls.count("https://data.example.invalid/api/permits?offset=0") == 1


@pytest.mark.parametrize(
    ("reason_page", "code"),
    [
        pytest.param(ok(page(11, more=True, start=10)), "incompatible_checkpoint", id="quarantine"),
    ],
)
def test_a_final_stop_cannot_be_retried(reason_page: Scripted, code: str) -> None:
    """A quarantined partition is final for its run: a retry is refused."""
    world = _world()
    world.exchange.script["/api/permits?offset=10"] = [reason_page]
    run = world.plan()
    world.step(run.run_id)
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.retry(
            REALM, run.run_id, run.ref(), "operator", "c", world.now, tenant_id=world.tenant
        )
    assert refused.value.code == code


def test_an_unknown_attempt_outcome_blocks_resume_and_retry() -> None:
    """While a kernel attempt of the run is held with an unknown outcome, neither a resume nor
    a retry is admitted (``outcome_unknown``): unknown is never mistaken for absent."""
    world = _world()
    run = world.plan()
    world.step(run.run_id, pages=1)
    world.runs.mark_open(REALM, run.run_id, "attempt-held", True)
    with pytest.raises(AcquisitionRefusal) as resumed:
        world.runs.resume(
            REALM, run.run_id, run.ref(), None, "o", "c", world.now, tenant_id=world.tenant
        )
    with pytest.raises(AcquisitionRefusal) as retried:
        world.runs.retry(REALM, run.run_id, run.ref(), "o", "c", world.now, tenant_id=world.tenant)
    assert resumed.value.code == retried.value.code == "outcome_unknown"
    world.runs.mark_open(REALM, run.run_id, "attempt-held", False)
    assert (
        world.runs.resume(
            REALM, run.run_id, run.ref(), None, "o", "c", world.now, tenant_id=world.tenant
        ).state
        == "fetching"
    )


def test_a_duplicate_fetch_keeps_its_own_observation() -> None:
    """A page fetched again after a crash before its commit is a new attempt and a new
    evidence object; identical bytes are stored once (object dedup never erases a fetch)."""
    world = _world(crash_at="after_fetch")
    run = world.plan()
    with pytest.raises(Crash):
        world.step(run.run_id)
    world.step(run.run_id, fence=2, holder="job-b")
    evidence = world.runs.evidence_list(REALM, tenant_id=world.tenant)
    assert len(evidence) == 3  # the crashed read was never committed: one per durable page
    world2 = _world()
    run2 = world2.plan("slot:a")
    run3 = world2.plan("slot:b")
    world2.step(run2.run_id)
    world2.step(run3.run_id, fence=2, holder="job-b")
    found = world2.runs.evidence_list(REALM, tenant_id=world2.tenant)
    assert len(found) == 6 and len({e.sha256 for e in found}) == 3
    by_digest: dict[str, list[Any]] = {}
    for item in found:
        by_digest.setdefault(item.sha256, []).append(world2.runs.retained_bytes(item))
    # bytes deduplicated (one stored object per digest); observations never
    assert all(len(v) == 2 and v[0] is v[1] for v in by_digest.values())


def test_a_resumed_mutable_sweep_widens_its_interval() -> None:
    """A resumed mutable sweep claims nothing it did before (``widened``)."""
    world = _world()
    run = world.plan()
    world.step(run.run_id, pages=1)
    resumed = world.runs.resume(
        REALM, run.run_id, run.ref(), None, "o", "c", world.now, tenant_id=world.tenant
    )
    assert resumed.widened is True
