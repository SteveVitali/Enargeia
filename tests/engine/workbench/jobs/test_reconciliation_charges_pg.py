"""A reconciliation lookup is reserved before it runs, bound to its root and its job."""

from __future__ import annotations

import json

import psycopg
import pytest

from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import JobStore, OutcomeUnknown
from tests.engine.workbench.jobs.support import refusal_of

pytestmark = pytest.mark.pg


def _held(http, job_id, **counts):
    world = http.world
    world.admit(job_id, **counts)
    world.adopt(f"ledger-{job_id}")
    world.handler.script[job_id] = ["unknown"]
    world.worker.run_once()
    return f"ledger-{job_id}"


def test_an_unanswered_lookup_is_charged_and_the_job_stays_held(jobs_http):
    root = _held(jobs_http, "job-mute")

    def unanswered(job):
        raise TimeoutError

    jobs_http.world.reconciler.lookup = unanswered
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-mute"), "job-mute", budget_root=root
    )
    assert json.loads(response.content)["state"] == "outcome_unknown"
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["spent"]["requests"] == 1 and len(ledger["unknown_reservations"]) == 1


def test_no_lookup_runs_without_a_request_left(jobs_http):
    root = _held(jobs_http, "job-poor", requests=1)
    assert refusal_of(
        jobs_http, "arch_c11_8", jobs_http.target("job-poor"), "job-poor", budget_root=root
    ) == (429, "reconciliation_exhausted")
    assert jobs_http.world.reconciler.lookups == []


def test_a_job_command_runs_only_under_its_own_original_root(jobs_http):
    jobs_http.world.admit("job-one")
    jobs_http.world.admit("job-two")
    assert refusal_of(
        jobs_http,
        "arch_c11_6",
        jobs_http.target("job-one"),
        "job-one",
        budget_root="ledger-job-two",
    ) == (409, "budget_root_differs")


def test_a_budget_filter_finds_its_ledger_beyond_the_page(jobs_http):
    for name in ("job-p1", "job-p2", "job-p3"):
        jobs_http.world.admit(name)
    page = jobs_http.json("arch_c12_1", query="limit=1&filter_ref=ledger-job-p3")
    assert [i["ledger_id"] for i in page["items"]] == ["ledger-job-p3"]
    assert jobs_http.json("arch_c12_1", query="limit=1&filter_ref=none")["items"] == []


class Lost:
    """A connection that dies at ``commit`` number ``dies`` (the lock-timeout set-up is 1)."""

    def __init__(self, dies):
        self.left = dies

    def execute(self, *args):
        if self.left == 0:
            raise psycopg.OperationalError("lost")

    def commit(self):
        self.left -= 1
        if self.left == 0:
            raise psycopg.OperationalError("lost")

    def rollback(self):
        raise psycopg.OperationalError("already closed")

    def close(self):
        pass


def test_only_a_lost_commit_acknowledgement_is_an_unknown_outcome():
    """A connection lost before the commit is a typed 503; a lost commit stays unknown."""

    def store(dies):
        return JobStore(lambda: Lost(dies), None, None)

    with pytest.raises(CommandRefusal) as early:
        store(1).act("t", lambda conn: None)
    assert early.value.status == 503
    with pytest.raises(OutcomeUnknown):
        store(2).act("t", lambda conn: None)
