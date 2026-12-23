"""Every per-act limit comes from the plan fetched for that request, and a run stays on the route
it was planned under (the 2026-11-17 amendment; ADR-151 §3; C201 §7.2; ADR-153 §§3-4).

The rows and retained-bytes ceilings are the minimum of the frozen plan's and the fresh plan's,
judged at the commit. A fresh plan that reaches another host, path or template than the run was
planned under (``route_digest``) is refused ``route_changed`` before any request: no cursor or
offset is ever sent elsewhere, and the run is suspended; no linked run continues it there.
Isolated synthetic fixtures: fixture-verified only.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from engine.acquisition import AcquisitionRefusal
from engine.egress import ParameterType, PathTemplate
from tests.support.acquisition import (
    FEED,
    FEED_FIRST,
    PAGE,
    AcquisitionWorld,
    acquisition_world,
    ok,
    page,
    route,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _admit(world: AcquisitionWorld, *templates: PathTemplate, **limits: int) -> None:
    """The route seam now answers another admitted route (as a route owner would)."""
    world.contracts.routes.routes[:] = [route(world.contracts, templates or (PAGE,), **limits)]


@pytest.mark.parametrize(
    ("limits", "state", "reason"),
    [
        pytest.param({"rows": 5}, "quarantined", "page_rows_exceeded", id="rows"),
        pytest.param(
            {"retained_bytes": 50}, "partial", "retained_bytes_exceeded", id="retained-bytes"
        ),
    ],
)
def test_a_tightened_admission_applies_at_the_act(
    limits: dict[str, int], state: str, reason: str
) -> None:
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(8, more=False))]
    run = world.plan()
    _admit(world, PAGE, **limits)  # after planning: the frozen plan admits 10 rows, 100,000 bytes
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == (state, reason)
    assert view.state != "staged" and world.runs.evidence_list(REALM, tenant_id=world.tenant) == ()


def test_a_widened_admission_never_raises_the_frozen_bound() -> None:
    world = acquisition_world(T0, rows=5)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(8, more=False))]
    run = world.plan()
    _admit(world, PAGE, rows=10)
    world.step(run.run_id)
    assert world.view(run.run_id).partition_states[0][1:] == ("quarantined", "page_rows_exceeded")


@pytest.mark.parametrize(
    "moved",
    [
        pytest.param("host", id="other-host"),
        pytest.param("path", id="other-path"),
    ],
)
def test_a_cursor_is_never_sent_to_another_route(moved: str) -> None:
    world = acquisition_world(T0, templates=(FEED_FIRST, FEED))
    world.exchange.script["/api/feed"] = [ok(page(5, following="secret-cursor", more=True))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    sent = list(world.exchange.sent)
    if moved == "host":
        admitted = route(world.contracts, (FEED_FIRST, FEED))
        world.contracts.routes.routes[:] = [
            type(admitted)(admitted.origin_policy_ref, admitted.deployment_ref,
                           "evil.example.invalid", admitted.templates, admitted.limits)
        ]  # fmt: skip
    else:
        other = PathTemplate(
            "feed", "/other/feed", ("cursor",), {"cursor": ParameterType("token", max_length=100)}
        )
        _admit(world, PathTemplate("feed_first", "/other/feed", (), {}), other)
    world.step(run.run_id, fence=2, holder="job-b")
    view = world.view(run.run_id)
    assert (view.state, view.reason) == ("suspended", "route_changed")
    assert world.exchange.sent == sent and world.resolver.calls == ["data.example.invalid"]
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.resume(
            REALM, run.run_id, view.ref(), None, "o", "c-r", world.now, tenant_id=world.tenant
        )
    assert refused.value.code == "route_changed"  # no linked run continues on the other route
    assert view.children == () and len(world.runs.runs(REALM, tenant_id=world.tenant)) == 1


def test_the_route_identity_ignores_limits_but_not_templates() -> None:
    world = acquisition_world(T0)
    collector = world.runs.collector
    from engine.acquisition import route_digest

    def plan_digest() -> str:
        plan = collector.plan(REALM, world.stream.ref.id, "bulk", world.now, world.tenant,
                              world.stream.ref)  # fmt: skip
        return route_digest(plan)

    first = plan_digest()
    _admit(world, PAGE, rows=3, retained_bytes=10)
    assert plan_digest() == first
    _admit(world, PathTemplate("page", "/api/other", ("offset",),
                               {"offset": ParameterType("integer", 9)}))  # fmt: skip
    assert plan_digest() != first
