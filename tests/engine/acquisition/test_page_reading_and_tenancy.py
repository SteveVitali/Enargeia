"""What the page reader returns is checked, a source cursor the plan cannot request ends only its
partition, and nothing of one tenant is reachable or shared by another (ADR-133 §5, ADR-139 §1;
ADR-153 §12).

A reading that is not a non-negative count, a tri-state flag and text cursors is quarantined (a
negative count never reaches the counters or the kernel usage). A next cursor the plan's typed
parameter refuses ends that partition ``partial: cursor_invalid`` with nothing sent, and the run
does not loop on it. Triggers, evidence objects and retained bytes are keyed by tenant: another
tenant naming the same trigger is never handed the first tenant's run, reads no evidence object
of it, and
identical bytes of two tenants are never one shared copy. Isolated synthetic fixtures:
fixture-verified only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from engine.acquisition import AcquisitionRefusal, PageReading
from tests.support.acquisition import (
    FEED,
    FEED_FIRST,
    ROOT,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


@dataclass
class _Reading:
    reading: object

    def read(self, body: bytes, media_type: str | None, encoding: str | None) -> PageReading:
        return self.reading  # type: ignore[return-value]


@pytest.mark.parametrize(
    "reading",
    [
        pytest.param(PageReading(-5, None, None, False), id="negative-rows"),
        pytest.param(PageReading(True, None, None, False), id="boolean-rows"),  # type: ignore[arg-type]
        pytest.param(PageReading(2, None, None, "yes"), id="text-flag"),  # type: ignore[arg-type]
        pytest.param(PageReading(2, None, 7, True), id="numeric-cursor"),  # type: ignore[arg-type]
        pytest.param(PageReading(2, None, "", True), id="empty-cursor"),
        pytest.param({"rows": 2}, id="not-a-reading"),
    ],
)
def test_a_reading_that_is_not_a_count_and_cursors_is_quarantined(reading: object) -> None:
    world = acquisition_world(T0)
    world.runs.reader = _Reading(reading)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(2, more=False))]
    run = world.plan()
    report = world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "page_reading_invalid")
    assert report.usage["records"] == 0 and view.coverage["observed_rows"] == 0


def test_a_cursor_the_plan_cannot_request_ends_its_partition_without_a_loop() -> None:
    world = acquisition_world(T0, templates=(FEED_FIRST, FEED))
    world.exchange.script["/api/feed"] = [ok(page(5, following="a/b?c=d", more=True))]
    run = world.plan()
    report = world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("partial", "cursor_invalid")
    assert view.state == "failed" and report.stopped_reason == "no_work"
    assert [u for u, _ in world.exchange.sent] == ["https://data.example.invalid/api/feed"]


def test_another_tenants_same_trigger_never_reaches_the_first_tenants_run() -> None:
    """The trigger index is keyed by tenant: another tenant naming the same trigger is judged
    as its own planning (here it holds no such stream), never handed the first tenant's run."""
    world = acquisition_world(T0)
    world.plan("slot:shared")
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.plan_run(
            REALM, world.stream.ref.id, tenant_id="tenant-other", budget_root_id=ROOT,
            actor="o", command_id="slot:shared", now=T0, trigger="slot:shared",
        )  # fmt: skip
    assert refused.value.code == "stream_absent"
    assert world.runs.runs(REALM, tenant_id="tenant-other") == ()


def test_evidence_and_retained_bytes_belong_to_their_tenant() -> None:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(2, more=False))]
    run = world.plan()
    world.step(run.run_id)
    (mine,) = world.runs.evidence_list(REALM, tenant_id=world.tenant)
    assert world.runs.evidence(REALM, mine.evidence_id, tenant_id="tenant-other") is None
    assert world.runs.evidence_list(REALM, tenant_id="tenant-other") == ()
    from dataclasses import replace

    foreign = replace(mine, tenant_id="tenant-other")  # the same bytes, another tenant
    assert world.runs.retained_bytes(mine) is not None
    assert world.runs.retained_bytes(foreign) is None  # bytes are never shared across tenants
