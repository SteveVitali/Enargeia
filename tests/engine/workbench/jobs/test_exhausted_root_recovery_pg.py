"""Cancel and reconcile under an exhausted original root (operator decision B70, ADR-128 §§1-3).

The job owner declares ``arch_c11_6`` and ``arch_c11_8`` as accepting a recorded but exhausted
root: both are offered and admitted over HTTP when the root has no attempt left (D-OPS02-8's
exit criterion), a reconciliation lookup past the root's counted limits is reserved, charged
once and recorded as the root's overspend, every other command still gets the protocol's 429,
and an unknown current control is still 503.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import read_ledger
from tests.engine.workbench.jobs.support import refusal_of
from tests.support.execution import limits
from tests.support.jobs import decision_id

pytestmark = pytest.mark.pg
CANCEL, RETRY, RECONCILE = "arch_c11_6", "arch_c11_7", "arch_c11_8"


def _held(http, job_id, **counts):
    """A job whose only attempt was lost (an unknown effect): its root has no attempt left."""
    world = http.world
    world.admit(job_id, attempts=1, **counts)
    world.adopt(f"ledger-{job_id}")
    world.handler.script[job_id] = ["unknown"]
    world.worker.run_once()
    assert http.job(job_id)["document"]["spec"]["state"] == "reconciliation_hold"
    return f"ledger-{job_id}"


def _action(http, job_id, operation_id):
    found = next(
        a for a in http.job(job_id)["state"]["actions"] if a["operation_id"] == operation_id
    )
    return found["state"], found["reason_code"]


def _send(http, operation_id, job_id, root, **kwargs):
    response, if_match, key = http.command(
        operation_id, http.target(job_id), job_id, budget_root=root, **kwargs
    )
    return response, if_match, key


def _past(ledger):
    """The wire ledger's ``spent + reserved`` above its approved count, per counted dimension."""
    approved = ledger["approved_limits"]
    return {
        name: ledger["spent"][name] + ledger["reserved"][name] - approved[name]
        for name in approved
        if name in ledger["spent"] and name != "cash_minor_units"
        and ledger["spent"][name] + ledger["reserved"][name] > approved[name]
    }  # fmt: skip


def _kernel_past_limit(world, root):
    conn = world.connect()
    try:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (world.tenant_id,))
        view = read_ledger(conn, root, {world.scope_id}, world.tenant_id)
        assert view is not None
        return {k: v for k, v in view.ledger.past_limit().counts.items() if v}
    finally:
        conn.close()


def test_a_job_whose_root_is_out_of_attempts_is_cancelled_over_http(jobs_http):
    """The root is exhausted (retry still 429): the cancellation is offered and admitted, the
    hold keeps its reservation, and a reconciliation that finds no effect ends it cancelled."""
    root = _held(jobs_http, "job-xc")
    assert refusal_of(jobs_http, RETRY, jobs_http.target("job-xc"), "job-xc",
                      budget_root=root) == (429, "budget_exhausted")  # fmt: skip
    assert _action(jobs_http, "job-xc", CANCEL) == ("available", None)
    response, _, _ = _send(jobs_http, CANCEL, "job-xc", root)
    assert response.status_code == 202, response.content
    document = jobs_http.job("job-xc")["document"]
    assert document["spec"]["state"] == "reconciliation_hold"
    assert _action(jobs_http, "job-xc", CANCEL) == ("blocked", "already_cancelled")
    response, _, _ = _send(jobs_http, RECONCILE, "job-xc", root)
    assert response.status_code == 202, response.content
    assert json.loads(response.content)["state"] == "cancelled"


def test_a_job_whose_root_is_out_of_attempts_and_requests_is_reconciled_past_the_limit(
    jobs_http,
):
    """No attempt and no request is left: the lookup is offered and admitted, reserved and
    charged past the limit exactly once (a same-key replay charges nothing), and the overspend
    is recorded: the served ledger's spent and reserved pass the approved requests by exactly
    the lookups admitted past it, and the kernel reads the same excess."""
    world = jobs_http.world
    root = _held(jobs_http, "job-xr", requests=1)
    before = jobs_http.json("arch_c12_2", root)["document"]
    assert _past(before) == {} and before["reserved"]["requests"] == 1
    assert _action(jobs_http, "job-xr", RECONCILE) == ("available", None)
    failure = jobs_http.job("job-xr")["document"]["operation"]["failure"]
    assert (failure["code"], failure["next_operation_ids"]) == ("outcome_unknown", [RECONCILE])
    assert "charged past its limit" in failure["detail"]

    world.reconciler.findings["job-xr"] = "unknown"
    response, if_match, key = _send(jobs_http, RECONCILE, "job-xr", root)
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert receipt["state"] == "outcome_unknown"
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["spent"]["requests"] == 1 and _past(ledger) == {"requests": 1}
    assert len(ledger["unknown_reservations"]) == 1  # the lookup is charged, not left reserved
    assert _kernel_past_limit(world, root) == {"requests": 1}

    replay, _, _ = _send(jobs_http, RECONCILE, "job-xr", root, key=key, if_match=if_match)
    assert replay.status_code == 202 and json.loads(replay.content) == receipt
    assert jobs_http.json("arch_c12_2", root)["document"]["spent"] == ledger["spent"]
    assert world.reconciler.lookups == ["job-xr"]

    world.reconciler.findings["job-xr"] = "absent"
    response, _, _ = _send(jobs_http, RECONCILE, "job-xr", root)
    assert response.status_code == 202, response.content
    assert json.loads(response.content)["state"] == "failed"  # dead letter: no attempt left
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["unknown_reservations"] == [] and ledger["effect_certainty"] == "known"
    # Two lookups and the attempt's own request: 3 spent of 1 approved.
    assert ledger["spent"]["requests"] == 3 and _past(ledger) == {"requests": 2}
    assert _kernel_past_limit(world, root) == {"requests": 2}
    assert world.reconciler.lookups == ["job-xr", "job-xr"]


def test_every_other_command_still_refuses_an_exhausted_root(jobs_http):
    """Retrying a queued job under an exhausted root is still the protocol's 429, before the
    owner; nothing is woken or dispatched."""
    world = jobs_http.world
    world.admit("job-xq", attempts=1)
    world.adopt("ledger-job-xq")
    world.handler.script["job-xq"] = ["transient"]
    world.worker.run_once()
    assert jobs_http.job("job-xq")["document"]["spec"]["state"] in ("retry_wait", "dead_letter")
    assert refusal_of(jobs_http, RETRY, jobs_http.target("job-xq"), "job-xq",
                      budget_root="ledger-job-xq") == (429, "budget_exhausted")  # fmt: skip
    assert not world.worker._wakeup.is_set()


@pytest.mark.parametrize("operation_id", [CANCEL, RECONCILE])
def test_unknown_current_control_is_still_503_for_cancel_and_reconcile(jobs_http, operation_id):
    root = _held(jobs_http, f"job-xu-{operation_id[-1]}")
    job = root.removeprefix("ledger-")
    target = jobs_http.target(job)
    jobs_http.world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE
    assert refusal_of(jobs_http, operation_id, target, job, budget_root=root) == (
        503,
        "budget_root_unavailable",
    )
    assert jobs_http.world.reconciler.lookups == []


def test_a_root_past_its_wall_time_still_admits_no_lookup(jobs_http):
    """Only the counted limits may be passed: once the approved wall time has elapsed the
    reconcile is admitted by the protocol and refused by the kernel before any lookup (429
    ``reconciliation_exhausted``), the action and the failure say so, and cancel is offered."""
    world = jobs_http.world
    job, root = "job-xw", "ledger-job-xw"
    short = replace(limits(attempts=1), wall_seconds=1, adoption_ref=decision_id(root, 0))
    world.admit(job, changes={"limits": short})
    world.adopt(root)
    world.handler.script[job] = ["unknown"]
    world.worker.run_once()
    world.value("SELECT pg_sleep(1.2)")
    assert _action(jobs_http, job, RECONCILE) == ("blocked", "budget_exhausted")
    assert _action(jobs_http, job, CANCEL) == ("available", None)
    failure = jobs_http.job(job)["document"]["operation"]["failure"]
    assert (failure["code"], failure["next_operation_ids"]) == ("budget_exhausted", ["arch_c12_2"])
    assert refusal_of(jobs_http, RECONCILE, jobs_http.target(job), job,
                      budget_root=root) == (429, "reconciliation_exhausted")  # fmt: skip
    assert world.reconciler.lookups == []
