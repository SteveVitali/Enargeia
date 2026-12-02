"""The served actions and failure of a job say what its commands would answer.

A command under an exhausted or unadopted original root is refused, so its action is not offered;
a queued job nothing can dispatch any more is shown as such and its retry refused.
"""

from __future__ import annotations

import pytest

from tests.engine.workbench.jobs.support import count_statements, refusal_of

pytestmark = pytest.mark.pg
CANCEL, RETRY, RECONCILE = "arch_c11_6", "arch_c11_7", "arch_c11_8"


def _action(http, job, operation_id):
    actions = http.job(job)["state"]["actions"]
    found = next(a for a in actions if a["operation_id"] == operation_id)
    return found["state"], found["reason_code"], found["owner_role"]


def _failure(http, job):
    return http.job(job)["document"]["operation"]["failure"]


def _refused(http, operation_id, job):
    return refusal_of(http, operation_id, http.target(job), job, budget_root=f"ledger-{job}")


def test_under_an_exhausted_root_no_command_is_offered(jobs_http):
    """The root's one attempt is an unknown effect: cancelling and reconciling are blocked by the
    budget owner, as both commands are refused 429, and the hold is an exhausted one though a
    request is left."""
    world = jobs_http.world
    world.admit("job-x1", attempts=1)
    world.adopt("ledger-job-x1")
    world.handler.script["job-x1"] = ["unknown"]
    world.worker.run_once()
    blocked = ("blocked", "budget_exhausted", "budget owner")
    for operation_id in (CANCEL, RECONCILE):
        assert _action(jobs_http, "job-x1", operation_id) == blocked
        assert _refused(jobs_http, operation_id, "job-x1") == (429, "budget_exhausted")
    failure = _failure(jobs_http, "job-x1")
    assert (failure["code"], failure["next_operation_ids"]) == ("budget_exhausted", ["arch_c12_2"])
    assert jobs_http.job("job-x1")["document"]["budget"]["reserved"]["requests"] == 1


def test_a_hold_without_a_request_left_is_not_offered_a_lookup(jobs_http):
    """The root admits another attempt but no lookup: only the reconciliation is blocked."""
    world = jobs_http.world
    world.admit("job-x2", requests=1)
    world.adopt("ledger-job-x2")
    world.handler.script["job-x2"] = ["unknown"]
    world.worker.run_once()
    assert _action(jobs_http, "job-x2", RECONCILE) == (
        "blocked", "budget_exhausted", "budget owner",
    )  # fmt: skip
    assert _action(jobs_http, "job-x2", CANCEL)[0] == "available"


@pytest.mark.parametrize("operation_id", [RETRY, RECONCILE])
def test_under_an_unadopted_root_neither_dispatch_nor_lookup_is_offered(jobs_http, operation_id):
    """The same two commands are refused 409; once the root is adopted the action is offered.
    A cancellation needs no adoption."""
    world, job = jobs_http.world, f"job-u-{operation_id[-1]}"
    world.admit(job)
    if operation_id == RECONCILE:
        world.adopt(f"ledger-{job}")
        world.handler.script[job] = ["unknown"]
        world.worker.run_once()
        world.adopt(f"ledger-{job}", revision=1, expires="-1 second")
    blocked = ("blocked", "budget_unadopted", "budget owner")
    assert _action(jobs_http, job, operation_id) == blocked
    assert _action(jobs_http, job, CANCEL)[0] == "available"
    assert _refused(jobs_http, operation_id, job) == (409, "budget_unadopted")
    world.adopt(f"ledger-{job}", revision=2 if operation_id == RECONCILE else 0)
    assert _action(jobs_http, job, operation_id)[0] == "available"


@pytest.mark.parametrize(
    ("change", "reason", "code"),
    [
        pytest.param("deadline = clock_timestamp() - interval '1 second'", "deadline_passed",
                     "expired", id="deadline"),
        pytest.param("attempts = max_attempts", "attempts_exhausted", "budget_exhausted",
                     id="attempts"),
    ],
)  # fmt: skip
def test_a_queued_job_nothing_can_dispatch_is_shown_and_its_retry_refused(
    jobs_http, change, reason, code
):
    """Past its deadline, or without an attempt left, the queued job is never claimed: its retry
    is blocked and refused (409), nothing is woken and the failure says why it stays pending."""
    world, job = jobs_http.world, f"job-q-{reason[0]}"
    world.admit(job)
    world.adopt(f"ledger-{job}")
    assert _failure(jobs_http, job) is None
    with world.admin() as conn:
        conn.execute(f"UPDATE g2_contract.worker_lease SET {change} WHERE job_id=%s", (job,))
    assert _action(jobs_http, job, RETRY) == ("blocked", reason, "job owner")
    failure = _failure(jobs_http, job)
    assert failure["code"] == code and "Pending without dispatch" in failure["detail"]
    assert _refused(jobs_http, RETRY, job) == (409, reason)
    assert not world.worker._wakeup.is_set()
    assert world.worker.run_once().dispatched == ()


def test_a_page_of_one_roots_jobs_reads_it_once(jobs_http):
    """The attempts of a page and the root its jobs share are read together: a page of four jobs
    costs no statement more than a page of one."""
    world, counts = jobs_http.world, []
    for size in (1, 4):
        root = f"job-n{size}"
        for number in range(size):
            world.admit(root if number == 0 else f"{root}-{number}",
                        parent=None if number == 0 else root)  # fmt: skip
        statements, page = count_statements(
            jobs_http, lambda root=root: jobs_http.json(
                "arch_c11_1", query=f"filter_ref=ledger-{root}"
            ),
        )  # fmt: skip
        assert len(page["items"]) == size
        counts.append(statements)
    assert counts[0] == counts[1]
