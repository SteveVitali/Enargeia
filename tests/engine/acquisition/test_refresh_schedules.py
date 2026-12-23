"""Known-stream refresh schedules, separate from discovery (C201 §§3, 7.3; AC2): a schedule names
the exact current version of a live stream of the tenant; a slot triggers at most one run; earlier
pending slots are coalesced into the latest and recorded (never observed); slots passed while
paused are recorded ``missed`` and never triggered; run-now is outside the cadence; revisions are
compare-and-set at the exact head. Isolated synthetic fixtures: fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.acquisition import AcquisitionRefusal, RefreshSchedules
from engine.discovery import DiscoveryCampaigns
from tests.support.acquisition import AcquisitionWorld, ok, page
from tests.support.native_contracts import REALM


def _create(world: AcquisitionWorld, **changes: Any) -> Any:
    return world.schedules.create(
        REALM, world.schedule_input(**changes), "operator", "c-s", world.now, tenant_id=world.tenant
    )


def _start(world: AcquisitionWorld) -> Any:
    def start(version: Any, slot: Any) -> str:
        return str(
            world.runs.plan_run(
                REALM,
                world.stream.ref.id,
                tenant_id=world.tenant,
                budget_root_id="root",
                actor="refresh",
                command_id="tick",
                now=world.now,
                trigger=slot.identity,
                schedule_id=version.schedule_id,
            ).run_id
        )

    return start


def test_refresh_schedules_are_not_discovery_campaigns() -> None:
    """The schedule registry is its own type and shares no state with discovery; a refresh
    names an existing stream and plans only its qualified route (no endpoint is discovered)."""
    assert not issubclass(RefreshSchedules, DiscoveryCampaigns)
    assert set(vars(RefreshSchedules)).isdisjoint({"add_seed", "start_iteration", "frontier"})


def test_a_slot_triggers_one_run_and_earlier_pending_slots_are_coalesced(
    acquisition: AcquisitionWorld,
) -> None:
    """Three hours later only the latest slot triggers; slots 0-2 are recorded coalesced into
    slot 3, and ticking again in the same hour triggers nothing."""
    world = acquisition
    version = _create(world)
    world.tick(3 * 3600 + 5)
    triggered = world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    assert [s.index for s in triggered] == [3]
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None
    states = sorted((s.index, s.state, s.into) for s in state.slots)
    assert states == [
        (0, "coalesced", 3),
        (1, "coalesced", 3),
        (2, "coalesced", 3),
        (3, "triggered", None),
    ]
    assert world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant) == ()
    assert len(world.runs.runs(REALM, tenant_id=world.tenant)) == 1


def test_slots_passed_while_paused_are_missed_never_triggered(
    acquisition: AcquisitionWorld,
) -> None:
    world = acquisition
    version = _create(world)
    key = (version.schedule_id, version.version, version.digest)
    world.schedules.control(
        REALM,
        version.schedule_id,
        "pause",
        key,
        "operator",
        "c-p",
        world.now,
        tenant_id=world.tenant,
    )
    world.tick(2 * 3600 + 5)
    assert world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant) == ()
    state = world.schedules.control(
        REALM,
        version.schedule_id,
        "resume",
        key,
        "operator",
        "c-r",
        world.now,
        tenant_id=world.tenant,
    )
    assert sorted((s.index, s.state) for s in state.slots) == [
        (0, "missed"),
        (1, "missed"),
        (2, "missed"),
    ]
    assert world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant) == ()
    world.tick(3600)
    assert [
        s.index
        for s in world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    ] == [3]


def test_run_now_is_outside_the_cadence_and_idempotent(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    version = _create(world)
    key = (version.schedule_id, version.version, version.digest)
    first = world.schedules.run_now(
        REALM,
        version.schedule_id,
        key,
        _start(world),
        "operator",
        "cmd-1",
        world.now,
        tenant_id=world.tenant,
    )
    again = world.schedules.run_now(
        REALM,
        version.schedule_id,
        key,
        _start(world),
        "operator",
        "cmd-1",
        world.now,
        tenant_id=world.tenant,
    )
    assert first.run_id == again.run_id and first.index is None
    world.tick(5)
    assert [
        s.index
        for s in world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    ] == [0]


def test_a_revision_is_compare_and_set_at_the_exact_head(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    version = _create(world)
    stale = (version.schedule_id, "0", version.digest)
    with pytest.raises(AcquisitionRefusal) as refused:
        world.schedules.revise(
            REALM,
            version.schedule_id,
            world.schedule_input(expected_previous=stale),
            "o",
            "c",
            world.now,
            tenant_id=world.tenant,
        )
    assert refused.value.code == "expected_previous_stale"
    head = (version.schedule_id, version.version, version.digest)
    revised = world.schedules.revise(
        REALM,
        version.schedule_id,
        world.schedule_input(expected_previous=head, interval_seconds=7200),
        "o",
        "c2",
        world.now,
        tenant_id=world.tenant,
    )
    assert revised.version == "2" and revised.digest != version.digest


@pytest.mark.parametrize(
    ("stream", "code"),
    [
        pytest.param({"version": "0"}, "stream_not_head", id="stale-stream"),
        pytest.param({"id": "acquisition_stream-absent"}, "stream_absent", id="absent"),
        pytest.param({"kind": "dataset"}, "stream_ref_not_a_stream", id="wrong-kind"),
    ],
)
def test_a_schedule_names_the_exact_current_stream(
    acquisition: AcquisitionWorld, stream: dict[str, Any], code: str
) -> None:
    world = acquisition
    given = world.schedule_input()
    named = dict(given.stream) | stream
    with pytest.raises(AcquisitionRefusal) as refused:
        _create(world, stream=named)
    assert refused.value.code == code


def test_a_lagging_schedule_shows_its_lag(acquisition: AcquisitionWorld) -> None:
    """The latest due slot waiting beyond ``max_lag_seconds`` is visible, never hidden."""
    world = acquisition
    version = _create(world)
    world.tick(3600 + 700)
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None and state.lag_seconds(world.now) == 700


def test_another_tenants_schedule_is_absent(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    version = _create(world)
    assert world.schedules.schedule(REALM, version.schedule_id, tenant_id="tenant-b") is None
    assert (
        world.schedules.tick(
            REALM, world.now + timedelta(hours=1), _start(world), tenant_id="tenant-b"
        )
        == ()
    )


def test_a_triggered_run_fetches_only_the_streams_admitted_route(
    acquisition: AcquisitionWorld,
) -> None:
    """A refresh run requests only the admitted host and template."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(page(1, more=False))]
    _create(world)
    world.tick(5)
    (slot,) = world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    world.step(str(slot.run_id))
    assert [u for u, _ in world.exchange.sent] == [
        "https://data.example.invalid/api/permits?offset=0"
    ]


def test_a_refused_slot_stays_pending_and_other_schedules_still_trigger(
    acquisition: AcquisitionWorld,
) -> None:
    """A slot whose run cannot be planned now is not recorded as triggered (nothing is
    pretended) and does not stop another schedule's slot."""
    world = acquisition
    first, second = _create(world), _create(world)
    world.tick(5)
    planned = _start(world)

    def start(version: Any, slot: Any) -> str:
        if version.schedule_id == first.schedule_id:
            raise AcquisitionRefusal("forbidden", "use_deny")
        return planned(version, slot)

    triggered = world.schedules.tick(REALM, world.now, start, tenant_id=world.tenant)
    assert [s.schedule_id for s in triggered] == [second.schedule_id]
    state = world.schedules.schedule(REALM, first.schedule_id, tenant_id=world.tenant)
    assert state is not None and not [s for s in state.slots if s.state == "triggered"]
    assert [s.index for s in world.schedules.tick(REALM, world.now, planned,
                                                  tenant_id=world.tenant)] == [0]  # fmt: skip


def test_retry_needs_something_to_retry(acquisition: AcquisitionWorld) -> None:
    """A run with nothing failed and nothing waiting for a retry refuses a retry."""
    world = acquisition
    run = world.plan()
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.retry(REALM, run.run_id, run.ref(), "o", "c", world.now,
                         tenant_id=world.tenant)  # fmt: skip
    assert refused.value.code == "run_planned"
