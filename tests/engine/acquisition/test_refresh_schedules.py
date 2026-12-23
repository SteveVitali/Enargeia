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


def _control(world: AcquisitionWorld, version: Any, action: str, command: str) -> Any:
    key = (version.schedule_id, version.version, version.digest)
    return world.schedules.control(
        REALM, version.schedule_id, action, key, "operator", command, world.now,
        tenant_id=world.tenant,
    )  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        pytest.param({"interval_seconds": 10**400}, "interval_out_of_range", id="huge-interval"),
        pytest.param({"interval_seconds": 59}, "interval_out_of_range", id="short-interval"),
        pytest.param({"max_lag_seconds": 10**30}, "max_lag_out_of_range", id="huge-lag"),
    ],
)
def test_every_schedule_integer_is_bounded(
    acquisition: AcquisitionWorld, changes: dict[str, Any], code: str
) -> None:
    with pytest.raises(AcquisitionRefusal) as refused:
        _create(acquisition, **changes)
    assert refused.value.code == code


def test_the_longest_cadence_reads_and_ticks_without_raising(
    acquisition: AcquisitionWorld,
) -> None:
    from engine.acquisition import MAX_SCHEDULE_SECONDS

    world = acquisition
    version = _create(world, interval_seconds=MAX_SCHEDULE_SECONDS, max_lag_seconds=0)
    world.tick(86400)
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None and state.lag_seconds(world.now) == 86400
    assert [s.index for s in world.schedules.tick(REALM, world.now, _start(world),
                                                  tenant_id=world.tenant)] == [0]  # fmt: skip


def test_run_now_on_a_paused_schedule_is_refused(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    version = _create(world)
    _control(world, version, "pause", "c-p")
    with pytest.raises(AcquisitionRefusal) as refused:
        world.schedules.run_now(
            REALM, version.schedule_id, (version.schedule_id, "1", version.digest),
            _start(world), "operator", "c-n", world.now, tenant_id=world.tenant,
        )  # fmt: skip
    assert refused.value.code == "schedule_paused"
    assert world.runs.runs(REALM, tenant_id=world.tenant) == ()


def test_a_pause_or_resume_names_the_exact_head(acquisition: AcquisitionWorld) -> None:
    world = acquisition
    version = _create(world)
    head = (version.schedule_id, version.version, version.digest)
    world.schedules.revise(
        REALM, version.schedule_id, world.schedule_input(expected_previous=head),
        "o", "c-r", world.now, tenant_id=world.tenant,
    )  # fmt: skip
    with pytest.raises(AcquisitionRefusal) as refused:
        _control(world, version, "pause", "c-p")
    assert refused.value.code == "schedule_not_head"


def test_slots_due_before_a_pause_are_never_recorded_as_missed_while_paused(
    acquisition: AcquisitionWorld,
) -> None:
    """Slots 1-3 come due while active (no tick), 4-5 while paused: at the pause 1-2 are
    coalesced into 3 and 3 is missed (it came due and never ran); at the resume only 4-5, due
    from the stored pause time on, are recorded missed while paused."""
    world = acquisition
    version = _create(world)
    world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)  # slot 0
    world.tick(3 * 3600 + 600)
    paused_at = world.now
    _control(world, version, "pause", "c-p")
    world.tick(2 * 3600)
    state = _control(world, version, "resume", "c-q")
    records = sorted((s.index, s.state, s.into, s.recorded_at) for s in state.slots)
    assert records == [
        (0, "triggered", None, version.recorded_at),
        (1, "coalesced", 3, paused_at),
        (2, "coalesced", 3, paused_at),
        (3, "missed", None, paused_at),
        (4, "missed", None, world.now),
        (5, "missed", None, world.now),
    ]


def test_a_revision_never_retriggers_or_back_dates_a_slot(acquisition: AcquisitionWorld) -> None:
    """A revision changing only the lag bound owns only the slots due from its own recording:
    the slot its predecessor just ran is not run again and no earlier slot is recorded for it."""
    world = acquisition
    version = _create(world)
    world.tick(5 * 3600 + 60)
    assert [s.index for s in world.schedules.tick(REALM, world.now, _start(world),
                                                  tenant_id=world.tenant)] == [5]  # fmt: skip
    head = (version.schedule_id, version.version, version.digest)
    world.schedules.revise(
        REALM, version.schedule_id,
        world.schedule_input(
            expected_previous=head, max_lag_seconds=700, start_at=version.given.start_at
        ),
        "o", "c-r", world.now, tenant_id=world.tenant,
    )  # fmt: skip
    world.tick(1)
    assert world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant) == ()
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None and [s for s in state.slots if s.version == "2"] == []
    world.tick(3600)
    (slot,) = world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    assert (slot.version, slot.index) == ("2", 6)
    assert len(world.runs.runs(REALM, tenant_id=world.tenant)) == 2


def test_a_pass_beyond_the_record_cap_names_what_it_left_unrecorded(
    acquisition: AcquisitionWorld,
) -> None:
    from engine.acquisition.schedules import SLOT_RECORD_CAP

    world = acquisition
    version = _create(world, interval_seconds=60)
    world.tick(60 * (SLOT_RECORD_CAP + 500) + 5)
    (slot,) = world.schedules.tick(REALM, world.now, _start(world), tenant_id=world.tenant)
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None and slot.index == SLOT_RECORD_CAP + 500
    assert sum(1 for s in state.slots if s.state == "coalesced") == SLOT_RECORD_CAP
    assert [e.action for e in state.events][
        -1
    ] == "slots unrecorded (coalesced): 0..499 (500 slots)"


def test_a_slot_the_kernel_refuses_stays_pending_with_no_run(acquisition: AcquisitionWorld) -> None:
    """The kernel refusing the first attempt leaves no run, no slot record and the lag visible;
    the next tick that is admitted triggers the slot."""
    world = acquisition
    version = _create(world)
    world.tick(700)
    refusing = [True]

    def start(found: Any, slot: Any) -> str:
        def admit(_view: Any) -> str:
            if refusing[0]:
                raise AcquisitionRefusal("exhausted", "budget_exhausted")
            return "job-1"

        return str(
            world.runs.plan_run(
                REALM, world.stream.ref.id, tenant_id=world.tenant, budget_root_id="root",
                actor="refresh", command_id="tick", now=world.now, trigger=slot.identity,
                schedule_id=found.schedule_id, admit=admit,
            ).run_id
        )  # fmt: skip

    assert world.schedules.tick(REALM, world.now, start, tenant_id=world.tenant) == ()
    state = world.schedules.schedule(REALM, version.schedule_id, tenant_id=world.tenant)
    assert state is not None and state.slots == () and state.lag_seconds(world.now) == 700
    assert world.runs.runs(REALM, tenant_id=world.tenant) == ()
    refusing[0] = False
    assert [s.index for s in world.schedules.tick(REALM, world.now, start,
                                                  tenant_id=world.tenant)] == [0]  # fmt: skip
