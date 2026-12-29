"""A study protocol's current reliance and its join with frames EVAL01A freezes (ADR-231 §1, §4).

``runnable_protocol`` is the protocol's own part of SP-RUN at the run's ``now``: a superseded
version and an expired protocol are conflicts (409), never runnable. The frozen frame's included
opportunities are the protocol's rows: an excluded opportunity is kept by the frame and refused as
a row of any role (so it never counts toward a power ``n``), a frame whose included opportunity
lies outside every stratum is refused with a named reason, a draft version of a since-frozen frame
is never joined, and a protocol is never frozen before its frame was.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support.evaluation_design import DesignWorld

Doc = dict[str, Any]
U1 = 2


def _a(refs: Doc, change: Callable[[Doc], None] | None = None) -> Doc:
    body = s.fixture_protocol("A", refs)
    if change is not None:
        change(body)
    return body


def _runnable(world: DesignWorld, ref: Any, now: datetime | None = None) -> Any:
    return world.designs.runnable_protocol(
        s.REALM, ref, tenant_id=world.tenant, now=now or world.clock
    )


def _frame_with_x(world: DesignWorld, *, task_kind: str, jurisdiction: str, assigned: bool) -> Doc:
    """The study frame plus one opportunity ``x`` (excluded by the inclusion rule unless its task
    kind is the fixture's; outside the one stratum unless its jurisdiction is ``synthetic``),
    with or without a held-out split assignment."""
    bodies = s.study_bodies()
    bodies["manifest"]["opportunities"].append(
        s.opportunity(
            "x", family_id="H3", jurisdiction=jurisdiction, time_window="2026-01",
            entity_cluster=None, task_kind=task_kind,
        )
    )  # fmt: skip
    if assigned:
        bodies["split"]["assignments"].append(
            {"opportunity_id": "x", "partition": "heldout", "group_key": "g-x"}
        )
    return world.study(**bodies)


def _x_row(body: Doc) -> Doc:
    u1 = next(o for o in body["opportunities"] if o["opportunity_id"] == "u1")
    x = copy.deepcopy(u1)
    x.update(
        opportunity_id="x", dependence_group_id="g-x", sampling_unit_id="unit-x",
        publisher_lineage_id="publisher-x",
    )  # fmt: skip
    return x


# --- current reliance (M1) ---------------------------------------------------------------------


def test_a_superseded_version_is_not_runnable(world: DesignWorld, study_refs: Doc) -> None:
    first = world.protocol(_a(study_refs))
    revised = _a(study_refs, lambda b: b.update(version="2", question="a revised question"))
    revised["expected_previous"] = s.plain_ref(first.head.ref)
    second = world.protocol(revised)
    found = refusal(lambda: _runnable(world, first.head.ref))
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "protocol_superseded",
        "/study_protocol_ref",
    )
    assert _runnable(world, second.head.ref).ref == second.head.ref


def test_an_expired_protocol_is_not_runnable(world: DesignWorld, study_refs: Doc) -> None:
    state = world.protocol(_a(study_refs, lambda b: b.update(expires_at="2026-01-03T00:00:00Z")))
    assert state.lifecycle == "proposed"  # saving is not reliance
    expiry = datetime(2026, 1, 3, tzinfo=UTC)
    for now in (expiry, world.clock):
        found = refusal(lambda n=now: _runnable(world, state.head.ref, n))
        assert (found.kind, found.code, found.pointer) == (
            "conflict",
            "protocol_expired",
            "/expires_at",
        )
    before = _runnable(world, state.head.ref, expiry - timedelta(microseconds=1))
    assert before.ref == state.head.ref


def test_expiry_is_judged_at_full_precision(world: DesignWorld, study_refs: Doc) -> None:
    state = world.protocol(
        _a(study_refs, lambda b: b.update(expires_at="2026-01-03T00:00:00.0000001Z"))
    )
    # one tenth of a microsecond after the instant: still runnable (never truncated to it)
    assert _runnable(world, state.head.ref, datetime(2026, 1, 3, tzinfo=UTC)).ref == state.head.ref


def _blocked(body: Doc) -> None:
    # an undecided bootstrap seed: a draft whose first blocker is ``undefined``
    body["interval_plans"][0]["bootstrap_seed"] = None


def test_expiry_is_judged_before_any_blocker(world: DesignWorld, study_refs: Doc) -> None:
    """ADR-231 §1 and D-EVAL01B-4: superseded and expired are the protocol's reliance, judged
    before what it leaves undecided (re-review MINOR-4, mutant F)."""

    def expiring_draft(body: Doc) -> None:
        _blocked(body)
        body["expires_at"] = "2026-01-03T00:00:00Z"

    state = world.protocol(_a(study_refs, expiring_draft))
    assert state.lifecycle == "draft"
    expiry = datetime(2026, 1, 3, tzinfo=UTC)
    before = refusal(lambda: _runnable(world, state.head.ref, expiry - timedelta(microseconds=1)))
    assert (before.code, before.pointer) == (
        "protocol_blocked:undefined",
        "/interval_plans/0/bootstrap_seed",
    )
    found = refusal(lambda: _runnable(world, state.head.ref, expiry))
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "protocol_expired",
        "/expires_at",
    )


def test_supersession_is_judged_before_any_blocker(world: DesignWorld, study_refs: Doc) -> None:
    first = world.protocol(_a(study_refs, _blocked))
    assert first.lifecycle == "draft"
    revised = _a(study_refs, lambda b: b.update(version="2", question="a revised question"))
    revised["expected_previous"] = s.plain_ref(first.head.ref)
    world.protocol(revised)
    found = refusal(lambda: _runnable(world, first.head.ref))
    assert (found.kind, found.code, found.pointer) == (
        "conflict",
        "protocol_superseded",
        "/study_protocol_ref",
    )


# --- excluded opportunities (M2, M3) -----------------------------------------------------------


def test_an_excluded_unassigned_opportunity_leaves_the_frame_joinable(world: DesignWorld) -> None:
    refs = _frame_with_x(world, task_kind="other", jurisdiction="synthetic", assigned=False)
    frame = world.designs.record(s.REALM, refs["frame"]["id"], tenant_id=world.tenant)
    assert frame is not None and frame.frozen is not None
    entry = next(e for e in frame.frozen["opportunities"] if e["opportunity_id"] == "x")
    assert (entry["disposition"], entry["partition"]) == ("excluded", None)
    state = world.protocol(s.fixture_protocol("A", refs))
    assert state.lifecycle == "proposed"
    assert _runnable(world, state.head.ref).ref == state.head.ref
    listed = s.fixture_protocol("A", refs)
    listed["opportunities"].append(_x_row(listed))
    found = refusal(lambda: world.protocol(listed))
    assert (found.code, found.pointer) == (
        "opportunity_excluded_by_frame",
        "/opportunities/5/opportunity_id",
    )


@pytest.mark.parametrize("role_of", ["u1", "dev"])
def test_an_excluded_opportunity_is_no_row_of_any_role(world: DesignWorld, role_of: str) -> None:
    refs = _frame_with_x(world, task_kind="other", jurisdiction="synthetic", assigned=True)
    body = s.fixture_protocol("A", refs)
    template = next(o for o in body["opportunities"] if o["opportunity_id"] == role_of)
    x = copy.deepcopy(template)
    x.update(opportunity_id="x", dependence_group_id="g-x", sampling_unit_id="unit-x",
             publisher_lineage_id="publisher-x", physical_partition="heldout")  # fmt: skip
    body["opportunities"].append(x)
    found = refusal(lambda: world.protocol(body))
    assert (found.code, found.pointer) == (
        "opportunity_excluded_by_frame",
        "/opportunities/5/opportunity_id",
    )


def test_an_excluded_opportunity_never_counts_toward_a_power_n(world: DesignWorld) -> None:
    """The n = 3 attack: an excluded but assigned ``x`` placed as a third untouched unit of an
    exact-binomial plan that two eligible groups cannot support."""
    refs = _frame_with_x(world, task_kind="other", jurisdiction="synthetic", assigned=True)
    body = s.binomial_protocol(s.fixture_protocol("A", refs))
    body["opportunities"].append(_x_row(body))
    body["stopping"]["planned_units"] = 3
    body["stopping"]["looks"][0]["after_units"] = 3
    body["power"][0].update(
        planned_independent_n=3, rejection_counts=[3], achieved_type_i_error=0.125,
        achieved_power=0.669921875, target_power=0.5,
    )  # fmt: skip
    found = refusal(lambda: world.protocol(body))
    assert (found.kind, found.code, found.pointer) == (
        "invalid",
        "opportunity_excluded_by_frame",
        "/opportunities/5/opportunity_id",
    )
    assert world.designs.records(s.REALM, s.PROTOCOL_KIND, tenant_id=world.tenant) == ()


def test_a_frame_with_an_unstratified_opportunity_is_refused_by_name(world: DesignWorld) -> None:
    refs = _frame_with_x(
        world, task_kind="fixture accuracy", jurisdiction="elsewhere", assigned=True
    )
    frame = world.designs.record(s.REALM, refs["frame"]["id"], tenant_id=world.tenant)
    assert frame is not None and frame.frozen is not None and frame.frozen["unstratified"] == 1
    omitted = s.fixture_protocol("A", refs)
    listed = s.fixture_protocol("A", refs)
    listed["opportunities"].append(_x_row(listed))
    for body in (omitted, listed):
        found = refusal(lambda b=body: world.protocol(b))
        assert (found.kind, found.code, found.pointer) == (
            "invalid",
            "frame_opportunity_unstratified",
            "/frame_ref",
        )


def test_an_excluded_unstratified_opportunity_leaves_the_frame_joinable(
    world: DesignWorld,
) -> None:
    """Only an included opportunity needs a stratum a row can name: one the frozen eligibility
    excluded, outside every strata cell, keeps the frame joinable (re-review MINOR-4, mutant C)."""
    refs = _frame_with_x(world, task_kind="other", jurisdiction="elsewhere", assigned=False)
    frame = world.designs.record(s.REALM, refs["frame"]["id"], tenant_id=world.tenant)
    assert frame is not None and frame.frozen is not None
    entry = next(e for e in frame.frozen["opportunities"] if e["opportunity_id"] == "x")
    assert entry["disposition"] == "excluded"
    state = world.protocol(s.fixture_protocol("A", refs))
    assert state.lifecycle == "proposed"
    assert _runnable(world, state.head.ref).ref == state.head.ref


# --- the frozen frame version and its freeze time ----------------------------------------------


def test_the_draft_version_of_a_since_frozen_frame_is_not_joined(
    world: DesignWorld, study_refs: Doc
) -> None:
    frame = world.designs.record(s.REALM, study_refs["frame"]["id"], tenant_id=world.tenant)
    assert frame is not None and frame.frozen is not None
    draft = s.plain_ref(frame.frozen["frame_draft_ref"])
    assert draft["id"] == study_refs["frame"]["id"] and draft["version"] != "frozen"
    body = s.rebind(_a(study_refs), {**study_refs, "frame": draft})
    found = refusal(lambda: world.protocol(body))
    assert (found.kind, found.code, found.pointer) == ("invalid", "frame_not_frozen", "/frame_ref")


def test_a_protocol_is_not_frozen_before_its_frame(world: DesignWorld, study_refs: Doc) -> None:
    frame = world.designs.record(s.REALM, study_refs["frame"]["id"], tenant_id=world.tenant)
    assert frame is not None and frame.frozen is not None
    frame_frozen_at = datetime.fromisoformat(frame.frozen["frozen_at"])
    at_freeze = world.protocol(s.retime(_a(study_refs), frame_frozen_at))
    assert at_freeze.lifecycle == "proposed"
    earlier = s.retime(_a(study_refs), frame_frozen_at - timedelta(microseconds=1))
    found = refusal(lambda: world.protocol(earlier))
    assert (found.kind, found.code, found.pointer) == (
        "invalid",
        "frozen_before_frame",
        "/frozen_at",
    )
    # declared frozen 26 years before it is recorded, long before its frame was frozen
    ancient = s.retime(_a(study_refs), datetime(2000, 1, 1, tzinfo=UTC))
    assert refusal(lambda: world.protocol(ancient)).code == "frozen_before_frame"
