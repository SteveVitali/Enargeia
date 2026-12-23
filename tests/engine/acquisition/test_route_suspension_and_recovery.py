"""A denied route is suspended, and terminal runs recover only as linked runs (owner-sections §57,
REQ-POL-0008; F2 ``state_machines.run``; C201 I05; ADR-153 §§2, 10).

A 401, 403 or challenge suspends the route: the run is ``suspended`` before any other partition of
the origin is fetched, and it continues only by an operator's resume once current authority
qualifies the stream again (a resume of a run whose authority is not restored is refused). A
suspended, partial or failed run is terminal and never re-entered: recovery plans a linked run
(``parent_run_id``) of the same stream version, root and route, and the parent links it. A
suspended run can be cancelled; a recovered one is controlled through its successor. A hold that
lands while a page is in flight is judged at the commit: the page is never committed. Isolated
synthetic fixtures: fixture-verified only.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from engine.acquisition import AcquisitionRefusal
from engine.use_policy import SourceHold
from tests.support.acquisition import (
    EXPORT,
    PAGE,
    AcquisitionWorld,
    Scripted,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import R1, REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)
PAGE_0 = "https://data.example.invalid/api/permits?offset=0"
EXPORT_URL = "https://data.example.invalid/exports/permits.json"


def _denied(status: int = 401) -> tuple[AcquisitionWorld, Any]:
    world = acquisition_world(T0, templates=(PAGE, EXPORT))
    world.exchange.script["/api/permits?offset=0"] = [
        Scripted(status, (), (b"",)),
        ok(page(2, more=False)),
    ]
    world.exchange.script["/exports/permits.json"] = [ok(page(3, more=False))]
    run = world.plan()
    world.step(run.run_id)
    return world, run


def _resume(world: AcquisitionWorld, run_id: str, command: str = "c-resume") -> Any:
    view = world.view(run_id)
    return world.runs.resume(
        REALM, run_id, view.ref(), None, "operator", command, world.now, tenant_id=world.tenant
    )


def test_a_denied_route_continues_only_as_a_linked_run_after_a_resume() -> None:
    world, run = _denied()
    assert world.view(run.run_id).state == "suspended"
    linked = _resume(world, run.run_id)
    assert (linked.parent_run_id, linked.state) == (run.run_id, "planned")
    parent = world.view(run.run_id)
    assert (parent.state, parent.children) == ("suspended", (linked.run_id,))
    world.step(linked.run_id, fence=2, holder="job-b")
    assert world.view(linked.run_id).state == "staged"
    assert world.view(run.run_id).state == "suspended"  # the terminal parent is never re-entered
    assert [u for u, _ in world.exchange.sent] == [PAGE_0, PAGE_0, EXPORT_URL]


def test_a_suspended_run_resumes_only_once_its_authority_is_restored() -> None:
    """Withdrawn authority (the capability claim expired) suspends the run; while it stays
    withdrawn a resume is refused and plans nothing; once the stream qualifies again it is a
    linked run."""
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(1, more=False, start=10))]
    run = world.plan()
    world.step(run.run_id, pages=1)
    world.clock_at[0] = T0 + timedelta(days=8)  # the fixture claim expired (seven days)
    world.step(run.run_id, fence=2, holder="job-b")
    assert world.view(run.run_id).state == "suspended"
    with pytest.raises(AcquisitionRefusal) as refused:
        _resume(world, run.run_id)
    assert (refused.value.kind, refused.value.code) == ("forbidden", "authority_not_restored")
    assert world.view(run.run_id).children == ()
    assert len(world.runs.runs(REALM, tenant_id=world.tenant)) == 1
    world.clock_at[0] = T0 + timedelta(days=1)  # the claim is current again
    linked = _resume(world, run.run_id)
    world.step(linked.run_id, fence=3, holder="job-c")
    assert world.view(linked.run_id).state == "staged"


def test_a_suspended_run_can_be_cancelled() -> None:
    world, run = _denied(403)
    cancelled = world.runs.cancel(
        REALM, run.run_id, run.ref(), "operator", "c-cancel", world.now, tenant_id=world.tenant
    )
    assert cancelled.state == "cancelled"
    assert {state for _, state, _ in cancelled.partition_states} == {"cancelled"}
    with pytest.raises(AcquisitionRefusal) as refused:
        _resume(world, run.run_id)
    assert refused.value.code == "run_finished"


def test_a_recovered_run_is_controlled_through_its_successor() -> None:
    """The same recovery command returns the same linked run; any other recovery or a cancel of
    the parent is refused (``run_recovered``)."""
    world, run = _denied()
    linked = _resume(world, run.run_id)
    assert _resume(world, run.run_id).run_id == linked.run_id
    with pytest.raises(AcquisitionRefusal) as again:
        _resume(world, run.run_id, "c-other")
    with pytest.raises(AcquisitionRefusal) as cancel:
        world.runs.cancel(
            REALM, run.run_id, run.ref(), "operator", "c-x", world.now, tenant_id=world.tenant
        )
    assert again.value.code == cancel.value.code == "run_recovered"
    assert len(world.runs.runs(REALM, tenant_id=world.tenant)) == 2


def test_a_refused_admission_plans_no_linked_run_and_changes_nothing() -> None:
    world, run = _denied()

    def refuse(_view: Any) -> str:
        raise AcquisitionRefusal("exhausted", "budget_exhausted")

    view = world.view(run.run_id)
    with pytest.raises(AcquisitionRefusal):
        world.runs.resume(
            REALM, run.run_id, view.ref(), None, "o", "c-r", world.now,
            tenant_id=world.tenant, admit=refuse,
        )  # fmt: skip
    after = world.view(run.run_id)
    assert (after.state, after.children, after.revision) == ("suspended", (), view.revision)
    assert len(world.runs.runs(REALM, tenant_id=world.tenant)) == 1
    linked = _resume(world, run.run_id, "c-r")  # the same command, once the kernel admits
    assert linked.parent_run_id == run.run_id


def test_a_hold_that_lands_during_a_read_is_never_committed() -> None:
    """Current authority is judged again at the commit: a source hold installed while the page
    was in flight leaves no evidence and no checkpoint, records the attempt failed with the
    evaluator's answer and suspends the run."""
    world = acquisition_world(T0)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(3, more=False))]
    run = world.plan()
    held: list[str] = []

    def hold(boundary: str) -> None:
        if boundary == "after_fetch" and not held:
            held.append(boundary)
            source_hold = SourceHold(
                "H1", frozenset({R1}), frozenset(), "synthetic", False, "collector", world.now
            )
            world.contracts.registry.install_hold(source_hold, now=world.now)

    world.crashes.hook = hold
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.state == "suspended" and str(view.reason).startswith("use_")
    assert world.runs.evidence_list(REALM, tenant_id=world.tenant) == ()
    assert view.checkpoints == ()
    assert [(a["status"], a["error_code"]) for a in view.attempts] == [("failed", view.reason)]
