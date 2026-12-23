"""History attribution, outstanding reservations and the presented failure of a stopped job."""

from __future__ import annotations

import pytest

from tests.engine.workbench.jobs.support import refusal_of

pytestmark = pytest.mark.pg


def _decision_entry(http, ledger_id):
    items = http.json("arch_c12_3", ledger_id)["items"]
    (entry,) = [i for i in items if "BudgetDecision" in i["action"]]
    return entry


def test_a_recorded_budget_decision_is_attributed_to_its_authority_not_to_a_command(jobs_http):
    """No command recorded the decision, so its history names no budget command; the actor is
    its recorded authority: unnamed for another principal, ``you`` for the reader."""
    world = jobs_http.world
    world.admit("job-at")
    world.adopt("ledger-job-at")
    other = _decision_entry(jobs_http, "ledger-job-at")
    assert other["operation_id"] == "budget_decision_record"
    assert other["actor_display"] == "the decision's recorded authority"
    assert "principal-budget-owner" not in str(other)
    world.admit("job-ay")
    world.adopt("ledger-job-ay", authority=jobs_http.context.principal_id)
    assert _decision_entry(jobs_http, "ledger-job-ay")["actor_display"] == "you"


def test_only_a_reservation_the_root_still_holds_is_outstanding(jobs_http):
    """While the effect is unknown the claim and outcome entries name the held reservation; once
    reconciliation settles it, no entry of the job's or the ledger's history does."""
    world = jobs_http.world
    world.admit("job-os")
    world.adopt("ledger-job-os")
    world.handler.script["job-os"] = ["unknown"]
    world.worker.run_once()

    def outstanding():
        return [
            ref["id"]
            for op, i in (("arch_c11_3", "job-os"), ("arch_c12_3", "ledger-job-os"))
            for entry in jobs_http.json(op, i)["items"]
            for ref in entry["outstanding_obligation_refs"]
        ]

    held = jobs_http.json("arch_c12_2", "ledger-job-os")["document"]["unknown_reservations"]
    assert outstanding() == held * 4  # the claim and the outcome, in both histories
    world.reconciler.findings["job-os"] = "completed"
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-os"), "job-os", budget_root="ledger-job-os"
    )
    assert response.status_code == 202, response.content
    assert outstanding() == []


def _failure(http, job_id):
    return http.job(job_id)["document"]["operation"]["failure"]


def test_a_job_with_nothing_owed_presents_no_failure(jobs_http):
    """A queued job under an admitted root, and a succeeded one, have no failure."""
    world = jobs_http.world
    world.admit("job-fn")
    world.adopt("ledger-job-fn")
    assert _failure(jobs_http, "job-fn") is None
    world.worker.run_once()
    assert _failure(jobs_http, "job-fn") is None


def test_a_dead_letter_presents_its_exhausted_failure_and_pending_duty(jobs_http):
    """A job out of attempts is shown failed with its exhausted budget and pending duty, never
    as retryable; its history is the next read."""
    world = jobs_http.world
    world.admit("job-dl", attempts=1)
    world.adopt("ledger-job-dl")
    world.handler.script["job-dl"] = ["transient"]
    world.worker.run_once()
    operation = jobs_http.job("job-dl")["document"]["operation"]
    assert (operation["state"], operation["producer_state"]) == ("failed", "dead_letter")
    failure = operation["failure"]
    assert (failure["code"], failure["status"]) == ("budget_exhausted", 429)
    assert failure["retryable"] is False and failure["next_operation_ids"] == ["arch_c11_3"]
    assert "transient" in failure["detail"] and "duty stays pending" in failure["detail"]


def test_a_hold_presents_its_pending_reconciliation_until_the_lookups_run_out(jobs_http):
    """An unknown effect presents a pending reconciliation; with no request left in the original
    root the reconciliation is still next, its lookup charged past the limit (B70, ADR-128 §2).
    A root that admits no lookup at all (its wall time over) is an exhausted owned hold:
    test_exhausted_root_recovery_pg.py::test_a_root_past_its_wall_time_still_admits_no_lookup."""
    world = jobs_http.world
    world.admit("job-ho")
    world.adopt("ledger-job-ho")
    world.handler.script["job-ho"] = ["unknown"]
    world.worker.run_once()
    failure = _failure(jobs_http, "job-ho")
    assert (failure["code"], failure["next_operation_ids"]) == ("outcome_unknown", ["arch_c11_8"])
    world.admit("job-hx", requests=1)
    world.adopt("ledger-job-hx")
    world.handler.script["job-hx"] = ["unknown"]
    world.worker.run_once()
    failure = _failure(jobs_http, "job-hx")
    assert (failure["code"], failure["next_operation_ids"]) == ("outcome_unknown", ["arch_c11_8"])
    assert "charged past its limit" in failure["detail"]


def test_a_queued_job_under_an_exhausted_root_presents_its_pending_exhaustion(jobs_http):
    """The root's one attempt went to its first job: the queued child is shown pending without
    dispatch, not as quietly waiting."""
    world = jobs_http.world
    world.admit("job-ex", attempts=1)
    world.admit("job-ey", parent="job-ex", attempts=1)
    world.adopt("ledger-job-ex")
    world.worker.run_once()
    states = {j: jobs_http.job(j)["document"] for j in ("job-ex", "job-ey")}
    waiting = next(d for d in states.values() if d["spec"]["state"] == "ready")
    assert waiting["operation"]["state"] == "waiting"
    failure = waiting["operation"]["failure"]
    assert failure["code"] == "budget_exhausted" and "Pending" in failure["detail"]
    job = waiting["spec"]["job_id"]
    assert refusal_of(jobs_http, "arch_c11_7", jobs_http.target(job), job,
                      budget_root="ledger-job-ex") == (429, "budget_exhausted")  # fmt: skip
