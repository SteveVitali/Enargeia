"""A reconciliation lookup is reserved before it runs, bound to its root and its job."""

from __future__ import annotations

import json
import threading
import time

import psycopg
import pytest

from engine.execution import Usage, reconcile
from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import JobStore, Lookup, OutcomeUnknown
from engine.workbench.jobs import owner as owner_module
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


def _raises(job):
    raise ValueError("fixture effect owner fault")


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(_raises, id="failed"),
        pytest.param(lambda job: None, id="no-answer"),
        pytest.param(lambda job: Lookup("maybe", None), id="open-finding"),
    ],
)
def test_a_lookup_without_an_answer_is_charged_whatever_went_wrong(jobs_http, answer):
    """Any failure of the effect owner's lookup is an unanswered one: charged, the job still held
    and only the attempt's own reservation left; the next lookup settles the job and the root is
    certain again."""
    job = f"job-fault-{jobs_http.world.uid}"
    root = _held(jobs_http, job)
    world, good = jobs_http.world, jobs_http.world.reconciler.lookup
    world.reconciler.lookup = answer
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert json.loads(response.content)["state"] == "outcome_unknown"
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (1, 1)
    assert len(ledger["unknown_reservations"]) == 1
    world.reconciler.lookup = good
    world.reconciler.findings[job] = "completed"
    jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (3, 0)
    assert (ledger["unknown_reservations"], ledger["effect_certainty"]) == ([], "known")


def test_a_lookup_that_lost_the_race_to_settle_is_charged(jobs_http):
    """Two reconciliations of one hold overlap: the second settles the job while the first waits
    for its answer. The first's finding settles nothing (its outcome stays unknown), both lookups
    are charged and no reservation is left behind."""
    root = _held(jobs_http, "job-race")
    world, lookup = jobs_http.world, jobs_http.world.reconciler.lookup
    world.reconciler.findings["job-race"] = "completed"
    body = jobs_http.target("job-race")
    inner = []

    def overtaken(job):
        world.reconciler.lookup = lookup
        response, _, _ = jobs_http.command("arch_c11_8", body, "job-race", budget_root=root)
        inner.append(json.loads(response.content)["state"])
        return lookup(job)

    world.reconciler.lookup = overtaken
    response, _, _ = jobs_http.command("arch_c11_8", body, "job-race", budget_root=root)
    assert problem(response) == (503, "outcome_unknown") and inner == ["succeeded"]
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (3, 0)
    assert (ledger["unknown_reservations"], ledger["effect_certainty"]) == ([], "known")


def test_a_charge_that_cannot_be_written_stays_listed_as_unknown(jobs_http, monkeypatch):
    """The database is lost between the lookup and its charge (declared fault-injection seam:
    ``owner.charge_lookup``): the outcome is unknown and the lookup's reservation is served as
    unknown, never as a known one."""
    root = _held(jobs_http, "job-lost")

    def lost(*args):
        raise psycopg.OperationalError("lost")

    monkeypatch.setattr(owner_module, "charge_lookup", lost)
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-lost"), "job-lost", budget_root=root
    )
    assert problem(response) == (503, "outcome_unknown")
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["reserved"]["requests"] == 2 and ledger["spent"]["requests"] == 0
    assert len(ledger["unknown_reservations"]) == 2
    assert ledger["effect_certainty"] == "unresolved"


@pytest.mark.parametrize(
    "fault",
    [
        pytest.param(lambda: RuntimeError("fixture witness fault"), id="witness-fault"),
        # A witness whose own statement fails aborts any act that asks it: the charge must not.
        pytest.param(lambda: psycopg.errors.QueryCanceled("fixture witness query"), id="db"),
    ],
)
def test_a_charge_needs_no_witness_and_is_tried_again(jobs_http, monkeypatch, fault):
    """The witness fails and the first charge meets a database error, both while the lookup is
    out: the lookup is charged all the same and only its finding is lost."""
    job = f"job-again-{type(fault()).__name__}"
    root = _held(jobs_http, job)
    world, good, charged = jobs_http.world, jobs_http.world.reconciler.lookup, []

    def raising(conn, scope):
        raise fault()

    def lookup(job):
        world.owner.store._witness = raising
        return good(job)

    kernel = owner_module.charge_lookup

    def flaky(*args):
        charged.append(1)
        if len(charged) == 1:
            raise psycopg.errors.LockNotAvailable("fixture lock wait")
        return kernel(*args)

    working = world.owner.store._witness
    world.reconciler.lookup = lookup
    world.reconciler.findings[job] = "completed"
    monkeypatch.setattr(owner_module, "charge_lookup", flaky)
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    world.owner.store._witness = working
    assert problem(response) == (503, "outcome_unknown") and len(charged) == 2
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (1, 1)
    assert len(ledger["unknown_reservations"]) == 1


def test_a_lookup_without_a_request_left_runs_and_is_recorded_past_the_limit(jobs_http):
    """B70 (ADR-128 §2): the lookup is reserved and charged past the root's requests; before, it
    was refused 429 ``reconciliation_exhausted`` and never ran."""
    root = _held(jobs_http, "job-poor", requests=1)
    response, _, _ = jobs_http.command(
        "arch_c11_8", jobs_http.target("job-poor"), "job-poor", budget_root=root
    )
    assert response.status_code == 202, response.content
    assert jobs_http.world.reconciler.lookups == ["job-poor"]
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert ledger["approved_limits"]["requests"] == 1 and ledger["spent"]["requests"] == 2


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


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(Lookup("completed", None), id="completed-without-its-use"),
        pytest.param(Lookup("absent", None), id="absent-without-its-use"),
        pytest.param(Lookup("completed", Usage.of(attempts=1, requests=5)), id="beyond-reserved"),
        pytest.param(Lookup("absent", Usage.of(None, attempts=1)), id="unknown-cash"),
        pytest.param(Lookup("completed", {"requests": 1}), id="not-a-usage"),  # type: ignore[arg-type]
    ],
)
def test_a_finding_the_kernel_cannot_settle_is_an_unanswered_lookup(jobs_http, answer):
    """A settling finding without the attempt's actual use within its reservation settles
    nothing: each command answers 202 with the job still held (outcome unknown), charges its own
    lookup once and leaves only the attempt's reservation unknown; a later usable answer settles
    the job and the root is certain again (ADR-127 §2)."""
    world = jobs_http.world
    job = f"job-unusable-{world.uid}"
    root = _held(jobs_http, job)
    good = world.reconciler.lookup
    world.reconciler.lookup = lambda view: answer
    for charged in (1, 2):
        response, _, _ = jobs_http.command(
            "arch_c11_8", jobs_http.target(job), job, budget_root=root
        )
        assert response.status_code == 202, response.content
        receipt = json.loads(response.content)
        assert (receipt["state"], receipt["producer_state"]) == (
            "outcome_unknown",
            "reconciliation_hold",
        )
        ledger = jobs_http.json("arch_c12_2", root)["document"]
        assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (charged, 1)
        assert len(ledger["unknown_reservations"]) == 1
    world.reconciler.lookup = good
    world.reconciler.findings[job] = "completed"
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert json.loads(response.content)["producer_state"] == "succeeded", response.content
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (4, 0)
    assert (ledger["unknown_reservations"], ledger["effect_certainty"]) == ([], "known")


def test_a_charge_waits_out_ordinary_contention_on_the_root(jobs_http):
    """Another act holds the root ledger row for longer than two lock waits while the lookup
    returns (ordinary contention, no process dies): the charge waits it out, the finding settles
    the job and no lookup reservation is left unknown (ADR-127 §3)."""
    world = jobs_http.world
    job = f"job-contended-{world.uid}"
    root = _held(jobs_http, job)
    locked, holding = threading.Event(), 5.0  # beyond two 2 s lock waits, within the patience

    def hold_the_root() -> None:
        conn = world.cluster.connect(world.db.name)
        try:
            conn.execute(
                "SELECT 1 FROM j1_contract.root_budget WHERE ledger_id=%s FOR UPDATE", (root,)
            )
            locked.set()
            time.sleep(holding)
            conn.rollback()
        finally:
            conn.close()

    holder = threading.Thread(target=hold_the_root)
    good = world.reconciler.lookup
    world.reconciler.findings[job] = "completed"

    def contended(view):
        holder.start()
        assert locked.wait(10)
        return good(view)

    world.reconciler.lookup = contended
    started = time.monotonic()
    try:
        response, _, _ = jobs_http.command(
            "arch_c11_8", jobs_http.target(job), job, budget_root=root
        )
    finally:
        holder.join(timeout=30)
    assert time.monotonic() - started >= holding - 0.5, "the charge did wait for the root"
    assert response.status_code == 202, response.content
    assert json.loads(response.content)["producer_state"] == "succeeded"
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (2, 0)
    assert (ledger["unknown_reservations"], ledger["effect_certainty"]) == ([], "known")
    assert world.owner.stranded_lookups() == ()


def _contended(*args):
    raise psycopg.errors.LockNotAvailable("fixture lock wait")


def test_a_stranded_charge_is_spent_by_the_next_reconciliation(jobs_http, monkeypatch):
    """Contention outlasts the charge's patience (declared fault-injection seam:
    ``owner.charge_lookup``): the outcome is unknown and the lookup is kept as stranded with its
    reservation unknown. The next reconciliation first charges it, then runs its own lookup: the
    root is certain again, every lookup charged exactly once (ADR-127 §3)."""
    world = jobs_http.world
    job = f"job-stranded-{world.uid}"
    root = _held(jobs_http, job)
    world.owner.charge_patience = 0.5
    kernel = owner_module.charge_lookup
    monkeypatch.setattr(owner_module, "charge_lookup", _contended)
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert problem(response) == (503, "outcome_unknown")
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (0, 2)
    assert len(ledger["unknown_reservations"]) == 2
    (stranded,) = world.owner.stranded_lookups()
    # While the contention lasts a stranded charge stays stranded: nothing shows it was charged.
    assert world.owner.charge_stranded_lookups() == 0
    assert world.owner.stranded_lookups() == (stranded,)
    monkeypatch.setattr(owner_module, "charge_lookup", kernel)
    world.reconciler.findings[job] = "completed"
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert json.loads(response.content)["producer_state"] == "succeeded", response.content
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (3, 0)
    assert (ledger["unknown_reservations"], ledger["effect_certainty"]) == ([], "known")
    assert world.owner.stranded_lookups() == ()


def test_a_stranded_lookup_already_charged_is_never_charged_twice(jobs_http, monkeypatch):
    """The stranded lookup's charge did commit (its acknowledgement was what failed): the next
    charge finds no reservation, drops it and spends nothing more."""
    world = jobs_http.world
    job = f"job-stranded-twice-{world.uid}"
    root = _held(jobs_http, job)
    world.owner.charge_patience = 0.2
    kernel = owner_module.charge_lookup
    monkeypatch.setattr(owner_module, "charge_lookup", _contended)
    response, _, _ = jobs_http.command("arch_c11_8", jobs_http.target(job), job, budget_root=root)
    assert problem(response) == (503, "outcome_unknown")
    monkeypatch.setattr(owner_module, "charge_lookup", kernel)
    (stranded,) = world.owner.stranded_lookups()
    with world.admin() as conn:  # what the lost acknowledgement hid: the charge committed
        kernel(conn, stranded.job_id, stranded.lookup_id, world.context(conn))
    spent = jobs_http.json("arch_c12_2", root)["document"]["spent"]["requests"]
    assert spent == 1
    assert world.owner.charge_stranded_lookups(world.tenant_id) == 1
    assert world.owner.stranded_lookups() == ()
    ledger = jobs_http.json("arch_c12_2", root)["document"]
    assert (ledger["spent"]["requests"], ledger["reserved"]["requests"]) == (1, 1)
    assert len(ledger["unknown_reservations"]) == 1  # the held attempt's own
