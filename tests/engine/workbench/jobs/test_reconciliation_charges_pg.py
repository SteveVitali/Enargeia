"""A reconciliation lookup is reserved before it runs, bound to its root and its job."""

from __future__ import annotations

import json

import psycopg
import pytest

from engine.execution import Usage, reconcile
from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import JobStore, Lookup, OutcomeUnknown
from tests.engine.workbench.jobs.support import problem, refusal_of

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


def test_a_slow_finding_never_settles_a_later_attempt(jobs_http):
    """While the effect owner is asked about the first attempt, that hold is settled and a second
    attempt is lost: the first lookup's finding settles neither, the job stays held for the second
    attempt and the command's outcome is unknown."""
    root = _held(jobs_http, "job-shift")
    world = jobs_http.world

    def shifted(job):
        with world.admin() as conn:
            reconcile(
                conn, "job-shift", "absent", lookup_id="other", lookup=Usage.of(requests=1),
                actual=Usage.of(attempts=1), context=world.context(conn),
            )  # fmt: skip
            conn.execute(
                "UPDATE g2_contract.worker_lease SET next_attempt_at=NULL WHERE job_id='job-shift'"
            )
        world.worker.run_once()
        return Lookup("completed", Usage.of(attempts=1))

    world.reconciler.lookup = shifted
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-shift"), "job-shift", budget_root=root
    )
    assert problem(response) == (503, "outcome_unknown")
    document = jobs_http.job("job-shift")["document"]
    assert document["spec"]["state"] == "reconciliation_hold"
    assert [a["ordinal"] for a in document["attempts"]] == [1, 2]
    assert document["operation"]["result_refs"] == []


@pytest.mark.parametrize("moment", ["reserve", "settle"])
def test_adoption_is_decided_under_the_locks_of_each_act(jobs_http, monkeypatch, moment):
    """The root's decision expires after the command's own first answer: before the reservation
    nothing is charged or asked (409); while the lookup runs its finding settles nothing and the
    outcome is unknown."""
    job = f"job-un-{moment}"
    root = _held(jobs_http, job)
    world = jobs_http.world

    def expire():
        world.adopt(root, revision=1, expires="-1 second")

    if moment == "reserve":
        hold = world.owner._hold

        def expiring(*args):
            expire()
            return hold(*args)

        monkeypatch.setattr(world.owner, "_hold", expiring)
        assert refusal_of(
            jobs_http, "arch_c11_8", jobs_http.target(job), job, budget_root=root
        ) == (409, "budget_unadopted")
        assert world.reconciler.lookups == []
        held = jobs_http.json("arch_c12_2", root)["document"]["reserved"]["requests"]
        assert held == 1  # the held attempt's own, no lookup's
        return
    lookup = world.reconciler.lookup

    def slow(view):
        expire()
        return lookup(view)

    world.reconciler.lookup = slow
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert problem(response) == (503, "outcome_unknown")
    assert jobs_http.job(job)["document"]["spec"]["state"] == "reconciliation_hold"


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


def test_an_act_runs_at_read_committed_whatever_the_connections_default(jobs_http):
    """The kernel rechecks rows after its locks, which needs READ COMMITTED (ADR-120)."""
    world = jobs_http.world

    def serializable():
        conn = world.connect()
        conn.execute("SET SESSION CHARACTERISTICS AS TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        conn.commit()
        return conn

    def level(conn):
        return conn.execute("SHOW transaction_isolation").fetchone()[0]

    store = JobStore(serializable, world.owner.store._witness, world.owner.store._visible)
    assert store.act(world.tenant_id, level) == "read committed"
    assert store.snapshot(world.tenant_id, level) == "repeatable read"


def test_only_a_lost_commit_acknowledgement_is_an_unknown_outcome():
    """A connection lost before the commit is a typed 503; a lost commit stays unknown."""

    def store(dies):
        return JobStore(lambda: Lost(dies), None, None)

    with pytest.raises(CommandRefusal) as early:
        store(1).act("t", lambda conn: None)
    assert early.value.status == 503
    with pytest.raises(OutcomeUnknown):
        store(2).act("t", lambda conn: None)
