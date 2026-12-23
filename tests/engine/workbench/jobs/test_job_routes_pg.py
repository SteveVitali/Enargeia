"""The job routes over the mounted kernel: reads, the worker's attempts and every job command
through the shared HTTP command protocol, against a real PostgreSQL installation.

Each command is sent exactly as a client sends it (precondition read, then the POST with its key
and ``If-Match``) and reaches the one job owner, which calls the kernel (``engine.execution``)
with a context bound to its own connection and scope. Isolated synthetic fixtures only: the
witness, grants and budget owner are fixture stand-ins (ADR-125), never runtime evidence.
"""

from __future__ import annotations

import json

import pytest

from engine.execution import Usage, claim
from tests.engine.workbench.jobs.support import problem, refusal_of

pytestmark = pytest.mark.pg


def _ids(page):
    return [item["spec"]["job_id"] for item in page["items"]]


def test_an_empty_scope_lists_no_jobs_in_its_frame(jobs_http):
    """A scope with no job answers an empty page that is complete only in its declared frame."""
    page = jobs_http.json("arch_c11_1")
    assert page["items"] == [] and page["completeness"] == "complete_in_frame"
    assert page["next_cursor"] is None and page["policy_epoch"] == "7"


def test_admitted_jobs_are_inspected_with_their_original_root(jobs_http):
    """A root and its child share one root ledger: the child's admission is charged one
    ``child_jobs`` unit there, and both inspections show that same original ledger."""
    world = jobs_http.world
    world.admit("job-root")
    world.admit("job-child", parent="job-root")
    page = jobs_http.json("arch_c11_1")
    assert _ids(page) == ["job-child", "job-root"]
    child = jobs_http.job("job-child")
    document = child["document"]
    assert document["spec"]["state"] == "ready" and document["lease"] is None
    assert document["budget"]["ledger_id"] == "ledger-job-root"
    assert document["budget"]["spent"]["child_jobs"] == 1
    assert document["budget"]["authority_to_increase"] is False
    assert document["effects"] == [
        {"effect_key": "effect-job-child", "fingerprint": document["effects"][0]["fingerprint"],
         "state": "absent", "receipt_refs": []}
    ]  # fmt: skip
    assert document["operation"]["state"] == "waiting"
    assert document["operation"]["producer_state"] == "ready"
    assert document["operation"]["budget_root_id"] == "ledger-job-root"
    assert child["state"]["etag"] == document["operation"]["etag"]
    links = {link["rel"]: link["resource_id"] for link in child["state"]["links"]}
    assert links == {"history": "job-child", "attempts": "job-child", "effects": "job-child",
                     "budget": "ledger-job-root", "parent": "job-root"}  # fmt: skip


def test_the_worker_dispatches_only_adopted_roots(jobs_http):
    """The one scheduler claims a due job only when its root ledger is adopted by an appointed
    budget owner's decision; an unadopted root is skipped with nothing reserved (D-FUND06-5)."""
    world = jobs_http.world
    world.admit("job-a")
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == (("job-a", "budget_unadopted"),)
    ledger = jobs_http.json("arch_c12_2", "ledger-job-a")["document"]
    assert ledger["reserved"]["attempts"] == 0 and ledger["spent"]["attempts"] == 0
    world.adopt("ledger-job-a")
    tick = world.worker.run_once()
    assert [(d.job_id, d.state) for d in tick.dispatched] == [("job-a", "succeeded")]
    document = jobs_http.job("job-a")["document"]
    assert document["spec"]["state"] == "succeeded"
    assert document["budget"]["spent"]["attempts"] == 1
    assert document["budget"]["spent"]["requests"] == 1
    assert document["effects"][0]["state"] == "committed"
    assert [a["effect_state"] for a in document["attempts"]] == ["committed"]
    assert document["operation"]["result_refs"][0]["id"] == "result-job-a"
    history = jobs_http.json("arch_c11_3", "job-a")["items"]
    assert [h["action"] for h in history][-2:] == [
        "attempt 1 claimed at fence 1",
        "attempt 1 finished: committed",
    ]


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        pytest.param({"expires": "-1 second"}, "budget_unadopted", id="expired-decision"),
        pytest.param(
            {"authority": "principal-unappointed"}, "budget_unadopted", id="unappointed-authority"
        ),
        pytest.param({"limits_ref": "limits:other"}, "budget_unadopted", id="other-limits"),
    ],
)
def test_an_invalid_budget_decision_never_adopts_a_root(jobs_http, kwargs, reason):
    """An expired decision, one by an unappointed authority (a revoked appointment) or one
    adopting other limits leaves the root unadopted: nothing is dispatched."""
    world = jobs_http.world
    job = f"job-b{world.uid}"
    world.admit(job)
    world.adopt(f"ledger-{job}", **kwargs)
    tick = world.worker.run_once()
    assert tick.dispatched == () and tick.skipped == ((job, reason),)


def test_cancel_stops_the_whole_cancellation_scope_through_the_shared_protocol(jobs_http):
    """Cancelling a child cancels its whole cancellation scope (root and child) through the
    kernel; the receipt names every job and the new cancellation snapshot, and the job history
    shows the reader's own command."""
    world = jobs_http.world
    world.admit("job-r")
    world.admit("job-c", parent="job-r")
    response, _, _ = jobs_http.command(
        "arch_c11_6", jobs_http.target("job-c"), "job-c", budget_root="ledger-job-r"
    )
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert receipt["state"] == "cancelled" and receipt["job_id"] == "job-c"
    unit = "job in the cancellation scope"
    assert receipt["progress"] == {"completed": 2, "total": 2, "unit": unit, "basis_ref": None}
    assert receipt["audit_ref"]["id"] == "cancellation:cancel-job-r:1"
    assert {r["id"] for r in receipt["result_refs"]} == {"job-r", "job-c"}
    assert jobs_http.job("job-r")["document"]["spec"]["state"] == "cancelled"
    history = jobs_http.json("arch_c11_3", "job-c")["items"]
    cancelled = [h for h in history if h["action"].startswith("cancellation scope cancelled")]
    own = [("you", receipt["operation_id"])]
    assert [(h["actor_display"], h["operation_id"]) for h in cancelled] == own
    assert refusal_of(jobs_http, "arch_c11_6", jobs_http.target("job-c"), "job-c",
                      budget_root="ledger-job-r") == (409, "job_terminal")  # fmt: skip


def test_an_unknown_outcome_holds_until_its_effect_owner_reconciles(jobs_http):
    """A lost hand-off holds the job with its whole reservation unknown; reconciliation asks the
    effect owner (never the request) and charges one lookup to the same original root, whose
    attempts are never refunded or reset (G4-JOB-05, G4-JOB-08)."""
    world = jobs_http.world
    world.admit("job-u")
    world.adopt("ledger-job-u")
    world.handler.script["job-u"] = ["unknown", "complete"]
    world.worker.run_once()
    held = jobs_http.job("job-u")["document"]
    assert held["operation"]["state"] == "outcome_unknown"
    assert held["effects"][0]["state"] == "unknown"
    assert held["budget"]["effect_certainty"] == "unresolved"
    assert len(held["budget"]["unknown_reservations"]) == 1
    assert held["budget"]["reserved"]["attempts"] == 1
    assert refusal_of(jobs_http, "arch_c11_7", jobs_http.target("job-u"), "job-u",
                      budget_root="ledger-job-u") == (409, "reconcile_first")  # fmt: skip
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-u"), "job-u", budget_root="ledger-job-u"
    )
    assert response.status_code == 202, response.content
    # ``absent`` with attempts, time and budget left is a transient no-effect: the kernel's
    # bounded full-jitter retry decides ``retry_wait`` (never ``ready``), the deadline a day away.
    assert json.loads(response.content)["producer_state"] == "retry_wait"
    assert world.reconciler.lookups == ["job-u"]
    ledger = jobs_http.json("arch_c12_2", "ledger-job-u")["document"]
    assert ledger["unknown_reservations"] == [] and ledger["effect_certainty"] == "known"
    assert ledger["spent"]["attempts"] == 1  # charged at dispatch, never refunded
    assert ledger["spent"]["requests"] == 2  # the attempt's request and the one lookup


def test_a_completed_lookup_settles_the_hold_as_success(jobs_http):
    """When the effect owner finds the effect completed, the held job succeeds once: no second
    attempt is dispatched for the same effect key."""
    world = jobs_http.world
    world.admit("job-v")
    world.adopt("ledger-job-v")
    world.handler.script["job-v"] = ["raise"]  # a handler failure is an unknown effect
    world.worker.run_once()
    assert jobs_http.job("job-v")["document"]["spec"]["state"] == "reconciliation_hold"
    world.reconciler.findings["job-v"] = "completed"
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-v"), "job-v", budget_root="ledger-job-v"
    )
    assert json.loads(response.content)["state"] == "succeeded"
    assert len(world.handler.runs) == 1
    assert world.worker.run_once().dispatched == ()


def test_pause_and_resume_are_refused_after_resolving_the_job(jobs_http):
    """The approved G4 table has no operator pause or resume transition: both are refused
    (422) after the job and its head resolve; a stale head is a conflict first."""
    world = jobs_http.world
    world.admit("job-p")
    target = jobs_http.target("job-p")
    for op in ("arch_c11_4", "arch_c11_5"):
        assert refusal_of(jobs_http, op, target, "job-p", budget_root="ledger-job-p") == (
            422,
            "g4_transition_unapproved",
        )
    stale = {**target, "target_ref": {**target["target_ref"], "version": "ready.f0.a9.g0"}}
    assert refusal_of(jobs_http, "arch_c11_4", stale, "job-p", budget_root="ledger-job-p") == (
        409,
        "job_head_differs",
    )
    actions = {a["operation_id"]: a for a in jobs_http.job("job-p")["state"]["actions"]}
    assert actions["arch_c11_4"]["state"] == "unsupported"
    assert actions["arch_c11_4"]["reason_code"] == "g4_transition_unapproved"


def test_retry_dispatches_a_due_job_and_never_one_early(jobs_http):
    """Retry wakes the one scheduler for a due queued job; a job waiting for its back-off is
    refused, and the attempt and budget counts never change."""
    world = jobs_http.world
    world.admit("job-t")
    world.adopt("ledger-job-t")
    world.handler.script["job-t"] = ["throttled", "complete"]
    world.worker.run_once()
    waiting = jobs_http.job("job-t")["document"]
    assert waiting["spec"]["state"] == "retry_wait"
    assert refusal_of(jobs_http, "arch_c11_7", jobs_http.target("job-t"), "job-t",
                      budget_root="ledger-job-t") == (409, "not_due")  # fmt: skip
    world.admit("job-q")
    world.adopt("ledger-job-q")
    response, _, _ = jobs_http.command(
        "arch_c11_7", jobs_http.target("job-q"), "job-q", budget_root="ledger-job-q"
    )
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert (receipt["state"], receipt["producer_state"]) == ("waiting", "ready")
    assert world.worker._wakeup.is_set()


def test_a_head_changed_after_the_precondition_is_stale(jobs_http):
    """The admission binds the job's head: a transition after the precondition read makes the
    command stale (412) before any effect."""
    world = jobs_http.world
    world.admit("job-s")
    world.adopt("ledger-job-s")
    pre = jobs_http.precondition("arch_c11_6", "job-s")
    if_match = json.loads(pre.content)["admission_etag"]
    target = jobs_http.target("job-s")
    world.worker.run_once()  # the job succeeds meanwhile
    response, _, _ = jobs_http.command(
        "arch_c11_6", target, "job-s", budget_root="ledger-job-s", if_match=if_match
    )
    assert problem(response) == (412, "stale_version")
    assert jobs_http.job("job-s")["document"]["spec"]["state"] == "succeeded"


def test_a_missing_or_hidden_job_is_absent_everywhere(jobs_http):
    """An unknown job, and a job of a scope the grant does not see, is 404 on every read and
    on the command precondition (no existence oracle)."""
    world = jobs_http.world
    world.admit("job-h")
    for op in ("arch_c11_2", "arch_c11_3", "arch_c11_9", "arch_c11_10"):
        assert problem(jobs_http.get(op, "job-none")) == (404, "absent")
    assert problem(jobs_http.precondition("arch_c11_6", "job-none")) == (404, "absent")
    world.owner.store._visible = lambda grant: frozenset({"s-other"})
    assert problem(jobs_http.get("arch_c11_2", "job-h")) == (404, "absent")
    assert jobs_http.json("arch_c11_1")["items"] == []


def test_effects_list_every_job_of_the_cancellation_scope(jobs_http):
    """The effects read lists each job sharing the job's cancellation scope with its one
    logical effect (key, request fingerprint, state and receipts)."""
    world = jobs_http.world
    world.admit("job-e")
    world.admit("job-f", parent="job-e")
    world.adopt("ledger-job-e")
    world.worker.run_once()
    page = jobs_http.json("arch_c11_10", "job-f")
    states = {i["spec"]["job_id"]: i["effects"][0]["state"] for i in page["items"]}
    assert states == {"job-e": "committed", "job-f": "committed"}
    attempts = jobs_http.json("arch_c11_9", "job-e")["items"]
    assert [a["ordinal"] for a in attempts] == [1]


def test_without_current_control_no_reconciliation_is_admitted(jobs_http):
    """With the witness unavailable the budget-root answer is unknown, so a command needing an
    admitted root is refused 503 before its owner runs."""
    from engine.control import CONTROL_UNAVAILABLE

    world = jobs_http.world
    world.admit("job-w")
    world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-w"), "job-w", budget_root="ledger-job-w"
    )
    assert problem(response) == (503, "dependency_unavailable")


def test_a_read_compares_due_times_and_leases_with_the_database_clock(jobs_http):
    """The due time and the lease end were set by the database, so a service clock a minute
    behind neither hides a due retry nor shows an ended lease as active."""
    world = jobs_http.world
    world.admit("job-due")
    world.adopt("ledger-job-due")
    world.handler.script["job-due"] = ["transient"]
    world.worker.run_once()
    world.admit("job-ended")
    world.adopt("ledger-job-ended")
    with world.admin() as conn:
        claim(conn, "job-ended", "attempt-ended", Usage.of(attempts=1), world.context(conn))
        conn.execute(
            "UPDATE g2_contract.worker_lease SET next_attempt_at ="
            " clock_timestamp() - interval '30 seconds' WHERE job_id = 'job-due'"
        )
        conn.execute(
            "UPDATE j1_contract.lease_scope SET lease_until ="
            " clock_timestamp() - interval '30 seconds' WHERE current_job_id = 'job-ended'"
        )
    actions = jobs_http.job("job-due")["state"]["actions"]
    assert jobs_http.mount.now() < world.value("SELECT clock_timestamp() - interval '30 seconds'")
    assert next(a["state"] for a in actions if a["operation_id"] == "arch_c11_7") == "available"
    assert jobs_http.job("job-ended")["document"]["lease"]["status"] == "expired"
