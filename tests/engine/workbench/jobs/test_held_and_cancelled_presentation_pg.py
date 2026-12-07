"""What a job read presents for a held and for a cancelled job (ADR-127 §1, §6b).

A held job's stopped holder may have reported a committed effect; operator decision B57 makes that
word no success, so the job's ``Operation`` lists no result until reconciliation settles it. A job
cancelled after an attempt that had no effect owes no failure: its effect is ``absent``.
"""

from __future__ import annotations

import json
import threading
from typing import Any

import pytest

pytestmark = pytest.mark.pg


def test_a_held_job_lists_no_result_until_it_is_reconciled(jobs_http):
    """The holder is asked to stop (cancel) and then reports ``committed`` with a result without
    a heartbeat in between: the job is held, its ``Operation`` is ``outcome_unknown`` with no
    result and its effect ``unknown``; once its effect owner finds the effect completed, the
    result is listed."""
    world = jobs_http.world
    job = f"job-held-result-{world.uid}"
    root = f"ledger-{job}"
    world.admit(job)
    world.adopt(root)
    world.handler.script[job] = ["block"]
    world.handler.beat = 30.0  # no heartbeat between the cancel and the release
    ticks: list[Any] = []
    holder = threading.Thread(target=lambda: ticks.append(world.worker.run_once()))
    holder.start()
    try:
        assert world.handler.started.wait(30)
        response, _, _ = jobs_http.command("arch_c11_6", jobs_http.target(job), job,
                                           budget_root=root)  # fmt: skip
        assert response.status_code == 202, response.content
    finally:
        world.handler.release.set()
        holder.join(timeout=60)
    document = jobs_http.job(job)["document"]
    reported = [a["result_ref"] for a in document["attempts"] if a["effect_state"] == "committed"]
    assert reported == [f"result-{job}"], "the stopped holder did report a committed result"
    operation = document["operation"]
    assert (document["spec"]["state"], operation["state"]) == ("reconciliation_hold",
                                                               "outcome_unknown")  # fmt: skip
    assert operation["result_refs"] == []
    assert operation["failure"]["code"] == "outcome_unknown"
    assert document["effects"][0]["state"] == "unknown"
    world.reconciler.findings[job] = "completed"
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert json.loads(response.content)["producer_state"] == "succeeded", response.content
    operation = jobs_http.job(job)["document"]["operation"]
    assert [r["id"] for r in operation["result_refs"]] == [f"result-{job}"]


def test_a_job_cancelled_after_an_attempt_without_effect_has_no_effect(jobs_http):
    """A transient no-effect attempt, then a cancel of the waiting job: the job is cancelled, no
    failure is owed and its effect is ``absent``, not ``failed``."""
    world = jobs_http.world
    job = f"job-cancelled-after-{world.uid}"
    root = f"ledger-{job}"
    world.admit(job)
    world.adopt(root)
    world.handler.script[job] = ["transient"]
    (dispatched,) = world.worker.run_once().dispatched
    assert dispatched.state == "retry_wait"
    response, _, _ = jobs_http.command("arch_c11_6", jobs_http.target(job), job, budget_root=root)
    assert response.status_code == 202, response.content
    document = jobs_http.job(job)["document"]
    assert document["spec"]["state"] == "cancelled"
    assert [a["effect_state"] for a in document["attempts"]] == ["known_no_effect"]
    assert document["effects"][0]["state"] == "absent"
    effects = jobs_http.json("arch_c11_10", job)["items"]
    assert [(e["operation"]["job_id"], e["effects"][0]["state"]) for e in effects] == [
        (job, "absent")
    ]
