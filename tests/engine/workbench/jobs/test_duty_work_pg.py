"""The work of each inherited duty, read for the duty register (``JobsOwner.duty_work``).

Each duty's rows are exactly the work read's (``c201_ui16_5``) rows of that duty, re-resolved at
their owners in the same frame; past the per-duty bound the duty says ``work_items_truncated``
and a duty with no work is an empty list, never absent (ADR-212 §5).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from tests.support.work_items import WorkRows

pytestmark = pytest.mark.pg
READ = "c201_ui16_5"


def test_each_duty_shows_exactly_its_work_items_as_the_work_read_does(jobs_http):
    world = jobs_http.world
    rows = WorkRows(world)
    jobs = [f"job-{name}-{world.uid}" for name in "ABC"]
    for job in jobs:
        world.admit(job)
    rows.item(f"owed-a-{world.uid}", jobs[0], manual_duty_id="M04")
    rows.item(f"owed-b-{world.uid}", jobs[1], manual_duty_id="M04")
    rows.item(f"owed-c-{world.uid}", jobs[2], manual_duty_id="M22")
    shown = {item["work"]["work_id"]: item for item in jobs_http.json(READ)["items"]}
    found = world.owner.duty_work(jobs_http.grant, ["M04", "M22", "M01"], 1)
    assert set(found) == {"M04", "M22", "M01"}
    (first,), omitted = found["M04"]
    assert first["work"]["work_id"] == f"owed-a-{world.uid}" and "work_items_truncated" in omitted
    for key in ("work", "origin_current_state", "handler_operation_id", "close_allowed"):
        assert first[key] == shown[f"owed-a-{world.uid}"][key]
    (only,), none = found["M22"]
    assert only["work"]["work_id"] == f"owed-c-{world.uid}" and "work_items_truncated" not in none
    assert found["M01"] == ([], frozenset())
    both, _ = world.owner.duty_work(jobs_http.grant, ["M04"], 1000)["M04"]
    assert [row["work"]["work_id"] for row in both] == [f"owed-{n}-{world.uid}" for n in "ab"]


def test_another_tenants_work_is_never_a_duty_row(jobs_http):
    world = jobs_http.world
    job = f"job-A-{world.uid}"
    world.admit(job)
    work_id = f"owed-{world.uid}"
    WorkRows(world).item(work_id, job, manual_duty_id="M04")
    other_tenant = replace(jobs_http.grant, tenant_id="another-tenant")
    assert world.owner.duty_work(other_tenant, ["M04"], 1000)["M04"] == ([], frozenset())
    (mine,), _ = world.owner.duty_work(jobs_http.grant, ["M04"], 1000)["M04"]
    assert mine["work"]["work_id"] == work_id
