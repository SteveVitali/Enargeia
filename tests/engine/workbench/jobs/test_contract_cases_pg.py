"""G4 contract cases over the mounted owner, worker and routes (the kernel's own cases are
``tests/engine/execution/``).

Each test is named by its case and drives it where the operator sees it: jobs admitted through the
kernel as a producer would, the one worker, and the mounted routes. Where the case needs an
authority the kernel does not hold, the test proves only the half named in its docstring and says
what is missing; nothing is simulated in its place.
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import timedelta

import pytest

from engine.execution import (
    Dependency,
    DependencyResult,
    ExecutionRefusal,
    Usage,
    claim,
    promote,
    register_job,
    renew,
)
from tests.engine.workbench.jobs.support import problem, refusal_of
from tests.support.execution import plan
from tests.support.work_items import WorkRows

pytestmark = pytest.mark.pg
DIGEST = "b" * 64


def _state(http, job_id):
    return http.job(job_id)["document"]["spec"]["state"]


def _register(world, job):
    with world.admin() as conn:
        return register_job(conn, job, world.authority, world.context(conn))


def test_g4_job_04_a_heartbeat_after_the_deadline_is_denied_and_the_effect_reconciled(jobs_http):
    """The holder keeps heartbeating under a one-minute lease; at the absolute deadline its
    renewal of the same fence is denied and its outcome is not recorded. The worker takes the
    claim back as unknown and only a reconciliation settles it: past the deadline an absent
    effect is a dead letter, never another attempt."""
    world = jobs_http.world
    job, root = f"job-04-{world.uid}", f"ledger-job-04-{world.uid}"
    now = world.value("SELECT clock_timestamp()")
    deadline = now + timedelta(seconds=10)
    world.admit(job, changes={"created_at": now, "not_before": now, "deadline_at": deadline})
    world.adopt(root)
    world.handler.script[job] = ["block"]
    (dispatch,) = world.worker.run_once().dispatched
    assert (dispatch.job_id, dispatch.state) == (job, None)
    assert world.value("SELECT clock_timestamp()") >= deadline
    with world.admin() as conn, pytest.raises(ExecutionRefusal, match=r"^lease_expired"):
        renew(conn, job, dispatch.fence, world.context(conn))
    assert world.worker.run_once().reclaimed == (job,)
    held = jobs_http.job(job)["document"]
    assert held["spec"]["state"] == "reconciliation_hold" and held["lease"] is None
    assert len(held["budget"]["unknown_reservations"]) == 1
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert json.loads(response.content)["producer_state"] == "dead_letter"
    document = jobs_http.job(job)["document"]
    failure = document["operation"]["failure"]
    assert document["operation"]["state"] == "failed" and failure["retryable"] is False
    assert len(document["attempts"]) == 1 and world.worker.run_once().dispatched == ()


def test_g4_job_09_a_changed_request_under_one_effect_key_conflicts(jobs_http):
    """The same key with another payload is a conflict, before and after the effect: no job, root
    or second effect exists for it. The identical request is the original job."""
    world = jobs_http.world
    name = f"job-09-{world.uid}"
    original = world.admit(name)
    second = replace(
        plan(
            f"{name}-second",
            scope_id=world.scope_id,
            tenant_id=world.tenant_id,
            effect_key=original.effect_key,
            lease_key="lease-second",
            payload_digest=DIGEST,
        ),
        payload_ref=original.payload_ref,
    )
    for _ in range(2):  # unaccepted, then accepted
        with pytest.raises(ExecutionRefusal, match=r"^effect_conflict"):
            _register(world, second)
        same = _register(world, replace(original, job_id=f"{name}-again"))
        assert (same.job_id, same.created) == (name, False)
        world.adopt(f"ledger-{name}", revision=len(world.handler.runs))
        world.worker.run_once()
    assert [run[0] for run in world.handler.runs] == [name]
    page = jobs_http.json("arch_c11_1")
    assert [
        (i["spec"]["job_id"], e["effect_key"], e["state"])
        for i in page["items"]
        for e in i["effects"]
    ] == [(name, original.effect_key, "committed")]
    for missing in (f"{name}-second", f"{name}-again"):
        assert problem(jobs_http.get("arch_c11_2", missing)) == (404, "absent")
    assert problem(jobs_http.get("arch_c12_2", f"ledger-{name}-second")) == (404, "absent")


def test_g4_job_09_a_changed_command_under_one_key_conflicts(jobs_http):
    """The HTTP leg: the same Idempotency-Key with another body is 409, and the first command's
    effect stays the only one."""
    world = jobs_http.world
    name = f"job-09c-{world.uid}"
    world.admit(name)
    root, body = f"ledger-{name}", jobs_http.target(name)
    response, if_match, key = jobs_http.command("arch_c11_6", body, name, budget_root=root)
    assert response.status_code == 202, response.content
    changed = {**body, "basis_refs": [body["target_ref"]]}
    again, _, _ = jobs_http.command(
        "arch_c11_6", changed, name, budget_root=root, key=key, if_match=if_match
    )
    assert problem(again) == (409, "conflict")
    assert jobs_http.job(name)["state"]["ref"]["version"].endswith(".g1")


def test_g4_job_10_a_predicate_short_of_the_required_one_waits_or_blocks(jobs_http):
    """A job needing a *published* result waits while only *captured* is recorded: the worker
    never claims it and a retry is refused. Once its dependency is finished without publishing
    it is blocked, and presented as such with no retry. (The results are passed as the
    dependency's owner would record them: no installed producer promotes jobs yet.)"""
    world = jobs_http.world
    base = f"job-10-{world.uid}"
    name = f"{base}-next"
    world.admit(base)
    world.admit(name, changes={"dependencies": (Dependency(base, True, "published"),)})
    for root in (base, name):
        world.adopt(f"ledger-{root}")
    assert [d.job_id for d in world.worker.run_once().dispatched] == [base]

    def promoted(finished):
        captured = {base: DependencyResult({"captured": DIGEST}, finished)}
        with world.admin() as conn:
            return promote(conn, name, captured, world.context(conn))

    assert promoted(False) == "waiting" == _state(jobs_http, name)
    assert world.worker.run_once().dispatched == ()
    assert refusal_of(jobs_http, "arch_c11_7", jobs_http.target(name), name,
                      budget_root=f"ledger-{name}") == (409, "not_retryable")  # fmt: skip
    assert promoted(True) == "blocked_dependency"
    operation = jobs_http.job(name)["document"]["operation"]
    assert (operation["state"], operation["producer_state"]) == ("blocked", "blocked_dependency")
    assert operation["failure"]["code"] == "dependency_unavailable"
    assert operation["failure"]["retryable"] is False
    assert world.worker.run_once().dispatched == ()


def test_g4_job_10_a_cyclic_or_unknown_dependency_is_never_admitted(jobs_http):
    """A plan depending on itself or on no known job is rejected whole: no job, no root."""
    world = jobs_http.world
    for target in ("self", "unknown"):
        name = f"job-10-{target}-{world.uid}"
        needed = name if target == "self" else f"job-none-{world.uid}"
        with pytest.raises(ExecutionRefusal, match=r"^plan_rejected"):
            world.admit(name, changes={"dependencies": (Dependency(needed, True, "captured"),)})
        assert problem(jobs_http.get("arch_c11_2", name)) == (404, "absent")
        assert problem(jobs_http.get("arch_c12_2", f"ledger-{name}")) == (404, "absent")


def test_g4_job_20_nothing_new_is_admitted_under_a_cancelled_token(jobs_http):
    """The refusal half: after a cancellation through the route, a new child and a new root under
    the same cancellation scope are both refused and the worker dispatches nothing. The other
    half, an exact correction admitted by its matching obligation, operation, principal and
    digest, needs the correction lane's authority, which no installed record or kernel
    operation holds (its owner is the correction lane, G3)."""
    world = jobs_http.world
    name = f"job-20-{world.uid}"
    root = f"ledger-{name}"
    world.admit(name)
    world.adopt(root)
    response, _, _ = jobs_http.command("arch_c11_6", jobs_http.target(name), name, budget_root=root)
    assert json.loads(response.content)["state"] == "cancelled"
    with pytest.raises(ExecutionRefusal, match=r"^cancelled"):
        world.admit(f"{name}-child", parent=name)
    with pytest.raises(ExecutionRefusal, match=r"^cancellation_exists"):
        world.admit(f"{name}-new", changes={"cancellation_scope_id": f"cancel-{name}"})
    assert world.worker.run_once().dispatched == ()
    assert [i["spec"]["job_id"] for i in jobs_http.json("arch_c11_1")["items"]] == [name]


def test_g4_job_21_exhausted_allowance_leaves_a_pending_duty_and_no_charge(jobs_http):
    """The general half: a required duty whose effect stopped with nothing left in its original
    root stays unresolved at its original age, offers no close, and an attempt to complete it is
    refused with the ledger and the observation unchanged. The separate corrective reserve
    of the case has no installed dimension or owner (D-FUND06-6, OPS04)."""
    world = jobs_http.world
    name = f"job-21-{world.uid}"
    root, work = f"ledger-{name}", f"work-{name}"
    world.admit(name, attempts=1)
    world.adopt(root)
    world.handler.script[name] = ["transient"]
    world.worker.run_once()
    rows = WorkRows(world)
    rows.item(work, name)
    owner = rows.principal(f"owner-{world.uid}")
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    (before,) = jobs_http.json("c201_ui16_5", query=f"filter_ref={work}")["items"]
    assert before["close_allowed"] is False
    assert [e["job_id"] for e in before["unresolved_required_effects"]] == [name]
    completion = {
        "obligation_ref": before["evidence_refs"][0],
        "owner_id": owner,
        "next_due_at": "2999-01-01T00:00:00Z",
        "disposition": "completed_with_evidence",
        "effect_receipt_refs": [],
        "remaining_children": [],
    }
    assert refusal_of(jobs_http, "c201_ui16_7", completion, budget_root=root) == (
        429,
        "budget_exhausted",
    )
    (after,) = jobs_http.json("c201_ui16_5", query=f"filter_ref={work}")["items"]
    assert after["work"] == before["work"] and after["close_allowed"] is False
    assert jobs_http.json("arch_c12_2", root)["document"] == ledger


def test_g4_job_22_a_possible_effect_is_only_ever_looked_up_under_its_own_key(jobs_http):
    """The kernel half: lookups that never answer, however many, keep the one job, attempt and
    effect key; nothing is dispatched, retried or given another identity. The case's dedup
    window belongs to the provider command's billing reconciler (D-FUND06-7): no installed
    row of the job kernel carries one, so its expiry cannot change this answer."""
    world = jobs_http.world
    name = f"job-22-{world.uid}"
    root = f"ledger-{name}"
    world.admit(name)
    world.adopt(root)
    world.handler.script[name] = ["unknown"]
    world.worker.run_once()
    asked = []

    def silent(job):
        asked.append((job.job_id, job.effect_key))
        raise TimeoutError

    world.reconciler.lookup = silent
    for _ in range(2):
        jobs_http.command("arch_c11_8", jobs_http.target(name), name, budget_root=root)
        assert world.worker.run_once().dispatched == ()
    assert asked == [(name, f"effect-{name}")] * 2
    assert refusal_of(jobs_http, "arch_c11_7", jobs_http.target(name), name,
                      budget_root=root) == (409, "reconcile_first")  # fmt: skip
    document = jobs_http.job(name)["document"]
    assert len(document["attempts"]) == 1 and document["effects"][0]["state"] == "unknown"
    assert [run[0] for run in world.handler.runs] == [name]


def test_g4_job_27_an_exhausted_reconciliation_allowance_is_an_owned_hold(jobs_http):
    """Every request of the root goes to unanswered lookups; the next reconciliation is an
    operator's command charged past the limit and recorded (B70, ADR-128 §2), never one the
    worker makes: ticks change nothing, and the whole reservation stays unknown: no retry loop
    and no guessed no-effect."""
    world = jobs_http.world
    name = f"job-27-{world.uid}"
    root = f"ledger-{name}"
    world.admit(name, requests=2)
    world.adopt(root)
    world.handler.script[name] = ["unknown"]
    world.worker.run_once()
    world.reconciler.findings[name] = "unknown"
    jobs_http.command("arch_c11_8", jobs_http.target(name), name, budget_root=root)
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(name), name, budget_root=root)
    assert json.loads(response.content)["state"] == "outcome_unknown"
    assert world.reconciler.lookups == [name, name]
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["spent"]["requests"] + ledger["reserved"]["requests"] == 3  # 1 past the 2
    for _ in range(2):
        tick = world.worker.run_once()
        assert (tick.dispatched, tick.reclaimed) == ((), ())
    document = jobs_http.job(name)["document"]
    assert document["spec"]["state"] == "reconciliation_hold"
    assert (
        document["budget"]["unknown_reservations"]
        and "charged past its limit" in (document["operation"]["failure"]["detail"])
    )
    assert document["effects"][0]["state"] == "unknown"


def test_g4_job_28_an_unobserved_lease_end_stays_unknown(jobs_http):
    """The visibility half: a claim that ran out with nothing observed is shown with an unknown
    clock basis, an unknown effect and no result, never as a bounded or successful outcome.
    Suspending a lease on measured clock ambiguity needs the control service's clock
    measurement (D-FUND06-2): the kernel uses the one database clock and has no such input."""
    world = jobs_http.world
    name = f"job-28-{world.uid}"
    world.admit(name)
    with world.admin() as conn:
        claim(conn, name, "a1", Usage.of(attempts=1), world.context(conn), lease_seconds=1)
    time.sleep(1.2)
    assert world.worker.run_once().reclaimed == (name,)
    (attempt,) = jobs_http.json("arch_c11_9", name)["items"]
    assert (attempt["observed_clock_basis"], attempt["effect_state"], attempt["result_ref"]) == (
        "unknown",
        "handoff_unknown",
        None,
    )
    operation = jobs_http.job(name)["document"]["operation"]
    assert (operation["state"], operation["result_refs"]) == ("outcome_unknown", [])
