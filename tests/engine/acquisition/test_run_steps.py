"""Acquisition run steps (F2 §§4-5, C201 §§7.1-7.3; REQ-ACQ-0001, REQ-POL-0008): every planned
required partition stays in the manifest; a failed, quarantined or partial required partition
makes the run partial, never staged; page rows above the plan's ``json_page_rows`` bound
quarantine with safe counts (never truncated); retained bytes are bounded; a repeated cursor or a
page without progress is partial; a denial suspends the run (no fallback); a ``Retry-After`` is
charged to the partition's retries. Isolated synthetic fixtures: fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from engine.acquisition import AcquisitionRefusal
from tests.support.acquisition import (
    EXPORT,
    FEED,
    FEED_FIRST,
    PAGE,
    AcquisitionWorld,
    Scripted,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def test_an_offset_paged_partition_reads_until_the_source_says_no_more(
    acquisition: AcquisitionWorld,
) -> None:
    """Pages follow the rows consumed; a full page with ``more`` continues; the run stages only
    once its one required partition validated, with one checkpoint per durable page."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(4, more=False, start=10))]
    run = world.plan()
    assert run.state == "planned" and run.capability == "bulk"
    report = world.step(run.run_id)
    assert report.stopped_reason == "no_work" and report.usage["requests"] == 2
    view = world.view(run.run_id)
    assert view.state == "staged"
    assert [c["last_durable_unit"] for c in view.checkpoints] == ["page:1", "page:2"]
    rows = {c["name"]: c["spent"] for c in view.checkpoints[-1]["counters"]}
    assert rows["rows"] == 14 and rows["pages"] == 2 and rows["requests"] == 2


def test_a_short_page_never_ends_a_partition_while_the_source_says_more(
    acquisition: AcquisitionWorld,
) -> None:
    """A short page whose source says ``more`` is not the end; only ``more: false`` (or an
    empty page when it says nothing) ends it."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(3, more=True))]
    world.exchange.script["/api/permits?offset=3"] = [ok(page(0, more=None, start=3))]
    run = world.plan()
    world.step(run.run_id)
    assert [a["request_fingerprint"] for a in world.view(run.run_id).attempts].__len__() == 2
    assert world.view(run.run_id).state == "staged"


@pytest.mark.parametrize(
    ("second", "reason"),
    [
        pytest.param(ok(page(0, more=True, start=10)), "zero_progress", id="zero-progress"),
        pytest.param(ok(page(11, more=True, start=10)), "page_rows_exceeded", id="rows-bound"),
    ],
)
def test_a_page_that_breaks_a_rule_ends_the_required_partition_and_the_run_is_partial(
    acquisition: AcquisitionWorld, second: Scripted, reason: str
) -> None:
    """A required partition that cannot complete keeps its place in the manifest and the run is
    never staged from the rest (no retrospective narrowing)."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [second]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][2] == reason
    assert view.state == "failed"  # its only required partition did not validate
    assert view.coverage["missing_partitions"] == [run.partitions[0]["id"]]
    assert len(view.partitions) == 1  # still listed


def test_rows_above_the_page_bound_are_counted_never_truncated(
    acquisition: AcquisitionWorld,
) -> None:
    """A quarantined page keeps safe counts only: no evidence object, no checkpoint, no rows."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(11, more=True))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "page_rows_exceeded")
    assert view.attempts[0]["evidence_object_refs"] == [] and view.checkpoints == ()
    assert world.runs.evidence_list(REALM, tenant_id=world.tenant) == ()


def test_retained_bytes_are_bounded_by_the_plan() -> None:
    """The plan's retained-byte bound stops the partition ``partial`` before the page that
    would cross it is retained."""
    world = acquisition_world(T0, retained_bytes=300)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(10, more=True, start=10))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("partial", "retained_bytes_exceeded")
    kept = sum(
        len(world.runs.retained_bytes(e) or b"")
        for e in world.runs.evidence_list(REALM, tenant_id=world.tenant)
    )
    assert kept <= 300


def test_retained_bytes_bound_the_whole_run_not_each_partition() -> None:
    """Two partitions of one run share the plan's retained-byte bound: the second partition's
    page that would cross the run's total is not retained."""
    body = page(3, more=False)
    world = acquisition_world(T0, templates=(PAGE, EXPORT), retained_bytes=len(body) + 10)
    world.exchange.script["/api/permits?offset=0"] = [ok(body)]
    world.exchange.script["/exports/permits.json"] = [ok(body)]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert [s[1:] for s in view.partition_states] == [
        ("validated", None),
        ("partial", "retained_bytes_exceeded"),
    ]
    assert len(world.runs.evidence_list(REALM, tenant_id=world.tenant)) == 1


def test_a_repeated_cursor_is_partial_never_a_loop() -> None:
    """A source returning a cursor already followed stops the partition ``partial``."""
    world = acquisition_world(T0, templates=(FEED_FIRST, FEED))
    world.exchange.script["/api/feed"] = [ok(page(5, following="k1", more=True))]
    world.exchange.script["/api/feed?cursor=k1"] = [ok(page(5, cursor="k1", following="k2"))]
    world.exchange.script["/api/feed?cursor=k2"] = [ok(page(5, cursor="k2", following="k1"))]
    run = world.plan()
    world.step(run.run_id)
    assert world.view(run.run_id).partition_states[0][1:] == ("partial", "cursor_repeated")


@pytest.mark.parametrize("status", [401, 403])
def test_a_denial_suspends_the_route_with_no_fallback(status: int) -> None:
    """A 401 or 403 suspends that route (owner-sections §57): the run is ``suspended`` (not
    ``failed``) before any other partition of the same origin is fetched, the denied partition
    stays open at its checkpoint, and no other host, credential or route is tried (exactly one
    request). Corrected in ADR-153: this test asserted ``failed`` on a one-partition run."""
    world = acquisition_world(T0, templates=(PAGE, EXPORT))
    world.exchange.script["/api/permits?offset=0"] = [Scripted(status, (), (b"",))]
    world.exchange.script["/exports/permits.json"] = [ok(page(3, more=False))]
    run = world.plan()
    report = world.step(run.run_id)
    view = world.view(run.run_id)
    assert (view.state, view.reason) == ("suspended", f"route_denied:status_{status}")
    assert report.stopped_reason == f"route_denied:status_{status}"
    assert [state for _, state, _ in view.partition_states] == ["planned", "planned"]
    assert [a["status"] for a in view.attempts] == ["failed"]
    assert len(world.exchange.sent) == 1 and world.resolver.calls == ["data.example.invalid"]
    # A suspended run does nothing on another attempt, and never continues by itself.
    assert world.step(run.run_id, fence=2, holder="job-b").stopped_reason == "suspended"
    assert world.runs.continuations(REALM, tenant_id=world.tenant, now=world.tick(3600)) == ()
    assert len(world.exchange.sent) == 1


def test_a_retry_after_is_charged_to_the_partitions_retries(
    acquisition: AcquisitionWorld,
) -> None:
    """A 429 with a valid ``Retry-After`` within the plan ends the step and spends one of the
    partition's retries; the partition stays open (its checkpoint is unchanged), and no request
    of the run is sent before the wait has passed (G3: never an earlier retry)."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(429, (("Retry-After", "30"),), (b"",)),
        ok(page(2, more=False)),
    ]
    run = world.plan()
    report = world.step(run.run_id)
    assert report.stopped_reason == "retry_after"
    assert world.view(run.run_id).partition_states[0][1] == "planned"
    assert world.view(run.run_id).not_before == T0 + timedelta(seconds=30)
    world.tick(29)
    assert world.step(run.run_id).stopped_reason == "retry_after_pending"
    assert len(world.exchange.sent) == 1
    world.tick(1)
    world.step(run.run_id)
    assert world.view(run.run_id).state == "staged"


def test_retries_are_bounded_by_the_plan() -> None:
    """Once the partition's retries are spent, a 429 is a failure (``no_retry_budget``)."""
    world = acquisition_world(T0, retries=1)
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(429, (("Retry-After", "1"),), (b"",))
    ]
    run = world.plan()
    world.step(run.run_id)
    world.tick(1)
    world.step(run.run_id)
    assert world.view(run.run_id).partition_states[0][1:] == ("failed", "status:no_retry_budget")


def test_a_withdrawn_use_review_suspends_the_run_before_any_request(
    acquisition: AcquisitionWorld,
) -> None:
    """Current authority is judged at every request: once the stream no longer qualifies (its
    capability claim expired here), the next step sends nothing and the run is suspended."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    world.clock_at[0] = T0.replace(month=2)  # the fixture claim expired (seven days)
    sent = len(world.exchange.sent)
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.state == "suspended" and view.reason == "capability_expired"
    assert len(world.exchange.sent) == sent


def test_a_stream_qualifying_no_run_capability_plans_nothing() -> None:
    """Planning refuses a stream whose claims are documentation only (no run, no partition)."""
    world = acquisition_world(T0, templates=(PAGE,))
    body = world.stream.body() | {"capabilities": [world.contracts.capability("bulk")]}
    world.contracts.contracts.revise_stream(
        REALM, world.stream.ref.id, body, "engineer", "c-doc", world.now, tenant_id=world.tenant
    )
    with pytest.raises(AcquisitionRefusal) as refused:
        world.plan()
    assert refused.value.code.startswith("stream_not_qualified")
    assert world.runs.runs(REALM, tenant_id=world.tenant) == ()


def test_the_same_trigger_plans_one_run(acquisition: AcquisitionWorld) -> None:
    """A slot or command asked twice returns the same run (one effect identity)."""
    first = acquisition.plan("slot:a")
    assert acquisition.plan("slot:a").run_id == first.run_id
    assert acquisition.plan("slot:b").run_id != first.run_id


def test_another_tenants_run_is_absent(acquisition: AcquisitionWorld) -> None:
    run = acquisition.plan()
    assert acquisition.runs.run(REALM, run.run_id, tenant_id="tenant-b") is None
    with pytest.raises(AcquisitionRefusal) as refused:
        acquisition.runs.cancel(
            REALM, run.run_id, run.ref(), "x", "c", acquisition.now, tenant_id="tenant-b"
        )
    assert refused.value.code == "run_absent"
