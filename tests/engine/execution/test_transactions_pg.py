"""The atomic transactions on the installed J1/G2 rows, one connection, rolled back.

Each test drives the kernel through an isolated synthetic fixture (tenant t1, scope s1 made
available by the test, an isolated-fixture witness) and reads the sidecars and G2 projections
back. Case IDs are the G4 contract's.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from engine import execution as ex
from engine.execution import AttemptOutcome, ExecutionRefusal, Usage
from tests.engine.execution.support import (
    bind_outbox,
    job_rows,
    ledger_columns,
    make_control_available,
    outbox_state,
    value,
)
from tests.support.execution import AUTHORITY, attempt, context, limits, plan
from tests.support.postgres import Connection, CoreContractDb, PgCluster

pytestmark = pytest.mark.pg


A1 = ex.scoped_ref("attempt", "job-a", "a1")  # job-a's attempt a1 reservation


def zero(low: float, high: float) -> float:
    return 0.0


def refused(code: str):  # type: ignore[no-untyped-def]
    return pytest.raises(ExecutionRefusal, match=f"^{code}")


def register(conn: Connection, job: ex.JobPlan | None = None, **kw: object) -> ex.Registration:
    return ex.register_job(conn, job or plan(), AUTHORITY, context(), **kw)  # type: ignore[arg-type]


def ok(attempt_id: str, **counts: int) -> AttemptOutcome:
    return AttemptOutcome(attempt_id, "committed", None, attempt(**counts), "result-1")


def failed(attempt_id: str, failure: str = "transient") -> AttemptOutcome:
    return AttemptOutcome(attempt_id, "known_no_effect", failure, attempt(), None)  # type: ignore[arg-type]


def test_admission_writes_the_sidecars_and_their_projections(execution_conn: Connection) -> None:
    """A root job opens its ledger, cancellation and lease scopes; G2 projects ``ready``."""
    job = plan()
    assert register(execution_conn, job) == ex.Registration("job-a", "ready", True)
    rows = job_rows(execution_conn, "job-a")
    assert (rows.state, rows.worker_state, rows.lease_fence, rows.claim_state) == (
        "ready", "ready", 0, "idle",
    )  # fmt: skip
    spent, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert (
        spent == Usage.of().to_json() and reserved == {} and unknown == [] and certainty == "known"
    )
    body, digest = value(
        execution_conn,
        "SELECT body, body_sha256 FROM j1_contract.document WHERE document_id='jobspec:job-a'",
    )
    assert body == job.spec("ready") and digest == ex.canonical_digest(job.spec("ready"))
    assert value(execution_conn, "SELECT logical_fingerprint FROM j1_contract.job") == (
        job.logical_fingerprint()
    )


@pytest.mark.parametrize(
    "setup",
    [
        pytest.param({"witness": False}, id="shipped-witness-unavailable"),
        pytest.param({"stored": False}, id="stored-control-unavailable"),
        pytest.param({"epoch": 7}, id="policy-epoch-changed"),
    ],
)
def test_no_unavailable_context_admits_or_claims(execution_conn: Connection, setup: dict) -> None:  # type: ignore[type-arg]
    """Admission and claims need the witness and the stored control scope, at the same epoch."""
    register(execution_conn)
    if setup.get("stored") is False:
        execution_conn.execute(b"UPDATE g2_contract.control_scope SET control_available=false")
    if "epoch" in setup:
        make_control_available(execution_conn, policy_epoch=setup["epoch"])
    ctx = context(available=setup.get("witness", True))
    with refused("control_unavailable|policy_epoch_changed"):
        ex.register_job(execution_conn, plan("job-b"), AUTHORITY, ctx)
    with refused("control_unavailable|policy_epoch_changed"):
        ex.claim(execution_conn, "job-a", "a1", attempt(), ctx)
    # The budget-root seam answers ``None`` (unavailable: 503 at the command layer).
    assert ex.root_budget_state(execution_conn, "ledger-job-a", ctx) is None
    assert job_rows(execution_conn, "job-a").state == "ready"
    assert value(execution_conn, "SELECT count(*) FROM j1_contract.job") == 1


def test_same_key_resolves_identical_requests_and_conflicts_otherwise(  # G4-JOB-09
    execution_conn: Connection,
) -> None:
    """The same key and request returns the existing job; another payload digest conflicts."""
    register(execution_conn)
    again = register(execution_conn, replace(plan(), job_id="job-a2"))
    assert again.job_id == "job-a"
    assert again.created is False
    changed = replace(plan(effect_key="effect-job-a"), job_id="job-x", payload_digest="b" * 64)
    with refused("effect_conflict"):
        register(execution_conn, changed)
    assert value(execution_conn, "SELECT count(*) FROM j1_contract.job") == 1


def test_a_claim_increments_the_fence_and_reserves_before_external_work(
    execution_conn: Connection,
) -> None:
    """The claim moves job, lease scope, worker lease and bound outbox together and stores the
    attempt's reservation and its claim document."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(requests=2), context())
    assert (got.fence, got.ordinal) == (1, 1)
    rows = job_rows(execution_conn, "job-a")
    assert (rows.state, rows.worker_state, rows.worker_fence, rows.worker_attempts) == (
        "running", "leased", 1, 1,
    )  # fmt: skip
    assert (rows.claim_state, rows.current_job_id) == ("active", "job-a")
    assert outbox_state(execution_conn, "out-1")[:2] == ("leased", 1)
    _, reserved, _, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert reserved == {A1: attempt(requests=2).to_json()}
    assert (
        value(
            execution_conn,
            "SELECT body->>'effect_state' FROM j1_contract.document WHERE document_id=%s",
            f"{A1}#claim",
        )
        == "not_started"
    )
    with refused("not_claimable"):
        ex.claim(execution_conn, "job-a", "a2", attempt(), context())


def test_success_spends_the_actual_use_and_projects_done(execution_conn: Connection) -> None:
    """A committed effect checked at the boundary succeeds; outbox done, lease released."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(requests=2), context())
    authority = ex.require_effect_authority(execution_conn, "job-a", got.fence, context())
    assert authority.effect_key == "effect-job-a" and authority.fence == 1
    assert (
        ex.finish(execution_conn, "job-a", got.fence, ok("a1", requests=1), context())
        == "succeeded"
    )
    spent, reserved, _, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert spent["requests"] == 1 and spent["attempts"] == 1 and reserved == {}
    assert outbox_state(execution_conn, "out-1") == ("done", 1, None)
    assert job_rows(execution_conn, "job-a").claim_state == "idle"


def test_retries_and_children_share_one_root_attempt_budget(  # G4-JOB-06
    execution_conn: Connection,
) -> None:
    """A retry and a child's attempt debit the root ledger; the third attempt is refused."""
    register(execution_conn, plan(approved=limits(attempts=2)))
    child = plan("job-c", parent="job-a", approved=limits(attempts=2), lease_key="lease-c")
    assert register(execution_conn, child).state == "ready"
    first = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    state = ex.finish(execution_conn, "job-a", first.fence, failed("a1"), context(), uniform=zero)
    assert state == "retry_wait"
    second = ex.claim(execution_conn, "job-c", "c1", attempt(), context())
    ex.finish(execution_conn, "job-c", second.fence, failed("c1"), context(), uniform=zero)
    assert job_rows(execution_conn, "job-c").state == "dead_letter"
    with refused("budget_exhausted"):
        ex.claim(execution_conn, "job-a", "a2", attempt(), context())
    spent, _, _, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["attempts"], spent["child_jobs"]) == (2, 1)
    assert ex.root_budget_state(execution_conn, "ledger-job-a", context()) == "exhausted"


def test_a_child_cannot_escape_its_root(execution_conn: Connection) -> None:
    """A child must share the root ledger's limits and its parent's cancellation scope."""
    register(execution_conn)
    with refused("child_mismatch"):
        register(execution_conn, plan("job-c", parent="job-a", approved=limits(attempts=9)))
    with refused("cancellation_missing|child_mismatch"):
        register(execution_conn, plan("job-c", parent="job-a", cancellation="cancel-other"))


def test_cancel_before_acceptance_rejects_the_effect(
    execution_conn: Connection,
) -> None:  # G4-JOB-02
    """Cancellation revokes the fence: the staged worker's TX-A guard and outcome are refused;
    unstarted jobs in the scope are cancelled; the stopped attempt then settles."""
    register(execution_conn)
    register(execution_conn, plan("job-c", parent="job-a", lease_key="lease-c"))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    outcome = ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    assert (outcome.generation, outcome.cancelled, outcome.cancel_requested) == (
        1, ("job-c",), ("job-a",),
    )  # fmt: skip
    with refused("stale_fence|cancelled"):
        ex.require_effect_authority(execution_conn, "job-a", got.fence, context())
    with refused("stale_fence|cancelled"):
        ex.finish(execution_conn, "job-a", got.fence, ok("a1"), context())
    assert job_rows(execution_conn, "job-a").lease_fence == got.fence + 1
    done = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt(), None)
    stopped = ex.complete_cancellation(execution_conn, "job-a", got.fence, done, context())
    assert stopped == "cancelled"
    with refused("cancelled"):
        register(execution_conn, plan("job-d", parent="job-a", lease_key="lease-d"))


def test_accepted_work_survives_a_later_cancellation(
    execution_conn: Connection,
) -> None:  # G4-JOB-03
    """Accept first: the committed effect and done outbox stay; cancellation stops the rest."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-a", "job-a")
    register(execution_conn, plan("job-p", parent="job-a", lease_key="lease-p"))
    bind_outbox(execution_conn, "out-p", "job-p")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence, ok("a1"), context())
    outcome = ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    assert outcome.cancelled == ("job-p",)
    assert job_rows(execution_conn, "job-a").state == "succeeded"
    assert outbox_state(execution_conn, "out-a")[0] == "done"
    assert outbox_state(execution_conn, "out-p")[0] == "cancelled"


def test_an_unknown_outcome_holds_and_reconciles_under_the_same_key(  # G4-JOB-08
    execution_conn: Connection,
) -> None:
    """A lost acknowledgement keeps the reservation unknown; lookup ``unknown`` keeps the hold;
    ``completed`` returns the prior effect without a new job or effect."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(requests=3), context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, context()) == "reconciliation_hold"
    _, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert reserved[A1]["requests"] == 3 and unknown == [A1] and certainty == "unresolved"
    look = {"lookup": Usage.of(requests=1), "actual": None, "context": context()}
    assert ex.reconcile(execution_conn, "job-a", "unknown", lookup_id="r1", **look) == (  # type: ignore[arg-type]
        "reconciliation_hold"
    )
    done = {**look, "actual": attempt(requests=2)}
    assert ex.reconcile(execution_conn, "job-a", "completed", lookup_id="r2", **done) == "succeeded"  # type: ignore[arg-type]
    spent, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["requests"], reserved, unknown, certainty) == (4, {}, [], "known")
    assert value(execution_conn, "SELECT count(*) FROM j1_contract.job") == 1


def test_an_exhausted_reconciliation_allowance_stays_an_owned_hold(  # G4-JOB-27
    execution_conn: Connection,
) -> None:
    """With no reconciliation budget left the lookup is refused and the hold remains."""
    register(execution_conn, plan(approved=limits(requests=2)))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(requests=2), context())
    ex.finish(
        execution_conn,
        "job-a",
        got.fence,
        AttemptOutcome("a1", "handoff_unknown", None, None),
        context(),
    )
    with refused("reconciliation_exhausted"):
        ex.reconcile(
            execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
            actual=attempt(), context=context(),
        )  # fmt: skip
    assert job_rows(execution_conn, "job-a").state == "reconciliation_hold"


def test_an_absent_effect_retries_only_within_attempts(execution_conn: Connection) -> None:
    """A reconciled absent effect returns to the queue while attempts remain, else stops."""
    register(execution_conn, plan(approved=limits(attempts=1)))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(
        execution_conn,
        "job-a",
        got.fence,
        AttemptOutcome("a1", "handoff_unknown", None, None),
        context(),
    )
    state = ex.reconcile(
        execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
        actual=attempt(), context=context(), uniform=zero,
    )  # fmt: skip
    assert state == "dead_letter"


def test_a_refused_transaction_changes_nothing(execution_conn: Connection) -> None:  # G4-JOB-07
    """A failure at the claim's last statement (its journal document) rolls the whole claim
    back: no fence, no reservation, no state change, no projection change."""
    register(execution_conn)
    execution_conn.execute(b"DELETE FROM j1_contract.schema_catalog WHERE record_type='G4.Attempt'")
    with refused("uncatalogued"):
        ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    rows = job_rows(execution_conn, "job-a")
    assert (rows.state, rows.worker_state, rows.lease_fence, rows.worker_attempts) == (
        "ready", "ready", 0, 0,
    )  # fmt: skip
    assert ledger_columns(execution_conn, "ledger-job-a")[1] == {}


def test_waiting_jobs_need_the_exact_dependency_predicate(
    execution_conn: Connection,
) -> None:  # G4-JOB-10
    """A job waits on a dependency until its exact predicate is recorded, then is ready."""
    register(execution_conn)
    dep = ex.Dependency("job-a", True, "published")
    assert (
        register(execution_conn, plan("job-b", dependencies=(dep,), lease_key="lease-b")).state
        == "waiting"
    )
    with refused("not_claimable"):
        ex.claim(execution_conn, "job-b", "b1", attempt(), context())
    captured = {"job-a": ex.DependencyResult({"captured": "a" * 64}, False)}
    assert ex.promote(execution_conn, "job-b", captured, context()) == "waiting"
    published = {"job-a": ex.DependencyResult({"published": "a" * 64}, True)}
    assert ex.promote(execution_conn, "job-b", published, context()) == "ready"
    with refused("plan_rejected"):
        register(
            execution_conn, plan("job-z", dependencies=(ex.Dependency("nope", True, "captured"),))
        )


def test_the_budget_root_answers_admitted_exhausted_or_absent(execution_conn: Connection) -> None:
    """The command seam's three answers, each behind current control."""
    register(execution_conn, plan(approved=limits(attempts=1)))
    assert ex.root_budget_state(execution_conn, "ledger-job-a", context()) == "admitted"
    assert ex.root_budget_state(execution_conn, "ledger-missing", context()) == "absent"
    ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    assert ex.root_budget_state(execution_conn, "ledger-job-a", context()) == "exhausted"


def test_a_failure_without_current_control_is_still_recorded(execution_conn: Connection) -> None:
    """An outage never loses an observed failure or unknown outcome; success needs control."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    down = context(available=False)
    with refused("control_unavailable"):
        ex.finish(execution_conn, "job-a", got.fence, ok("a1"), down)
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, down) == "reconciliation_hold"


def test_a_barrier_or_another_scope_refuses_positive_operations(execution_conn: Connection) -> None:
    """An installed barrier, or a context naming another scope, refuses admission."""
    execution_conn.execute(b"UPDATE g2_contract.control_scope SET barrier_installed=true")
    with refused("control_unavailable"):
        register(execution_conn)
    make_control_available(execution_conn)
    with refused("control_unavailable"):
        ex.register_job(execution_conn, plan(), AUTHORITY, context(scope_id="s2"))


def test_a_retry_is_not_claimed_before_it_is_due(execution_conn: Connection) -> None:
    """A retry waits for its jittered due time; claiming earlier is refused."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence, failed("a1"), context(), uniform=lambda a, b: b)
    with refused("not_due"):
        ex.claim(execution_conn, "job-a", "a2", attempt(), context())


def test_the_g2_attempt_bound_is_checked_before_its_constraint(execution_conn: Connection) -> None:
    """A worker lease at its G2 attempt bound refuses the claim as a typed refusal."""
    register(execution_conn, plan(approved=limits(attempts=9)))
    execution_conn.execute(b"UPDATE g2_contract.worker_lease SET attempts=max_attempts")
    with refused("budget_exhausted"):
        ex.claim(execution_conn, "job-a", "a1", attempt(), context())


def test_identifiers_are_never_reused(execution_conn: Connection) -> None:
    """A second root on an existing ledger and a reused attempt identifier are refused."""
    register(execution_conn)
    with refused("ledger_exists"):
        register(execution_conn, plan("job-b", ledger_id="ledger-job-a", lease_key="lease-b"))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence, failed("a1"), context(), uniform=zero)
    with refused("attempt_exists"):
        ex.claim(execution_conn, "job-a", "a1", attempt(), context())


def test_an_outcome_must_name_the_current_attempt(execution_conn: Connection) -> None:
    """The holder's outcome for another attempt identifier is refused."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    with refused("stale_fence"):
        ex.finish(execution_conn, "job-a", got.fence, ok("a9"), context())


def test_a_completed_effect_is_not_a_failed_attempt(execution_conn: Connection) -> None:
    """A committed effect reported with a failure class is refused, never retried."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    both = AttemptOutcome("a1", "committed", "transient", attempt(), None)
    with refused("invalid_outcome"):
        ex.finish(execution_conn, "job-a", got.fence, both, context(available=False))
    assert job_rows(execution_conn, "job-a").state == "running"


def test_renewal_moves_the_lease_and_the_leased_outbox_together(execution_conn: Connection) -> None:
    """A heartbeat updates the lease scope, worker lease and leased outbox expiry atomically."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context(), lease_seconds=5)
    until = ex.renew(execution_conn, "job-a", got.fence, context(), lease_seconds=50)
    assert until > got.lease_until
    assert outbox_state(execution_conn, "out-1") == ("leased", got.fence, until)
    assert value(execution_conn, "SELECT lease_until FROM g2_contract.worker_lease") == until


def test_a_done_outbox_effect_stays_done_through_cancellation(execution_conn: Connection) -> None:
    """An outbox effect the publisher completed is never moved back by a later cancellation."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    execution_conn.execute(
        b"UPDATE g2_contract.outbox SET state='done', lease_until=NULL WHERE outbox_id='out-1'"
    )
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    assert job_rows(execution_conn, "job-a").state == "cancel_requested"
    assert outbox_state(execution_conn, "out-1")[0] == "done"


def test_a_stopped_attempt_that_completed_succeeds_only_through_an_authorized_lookup(
    execution_conn: Connection,
) -> None:
    """B57: a stopped holder reporting a completed effect holds (reservation kept unknown);
    only a currently authorized lookup finding it completed makes it ``succeeded`` (outbox
    ``done``), and no lookup succeeds under an unavailable control witness."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    with refused("stale_fence"):
        ex.complete_cancellation(execution_conn, "job-a", got.fence + 1, ok("a1"), context())
    held = ex.complete_cancellation(execution_conn, "job-a", got.fence, ok("a1"), context())
    assert held == "reconciliation_hold"
    _, reserved, unknown, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert unknown == [A1] and A1 in reserved
    look = {"lookup": Usage.of(requests=1), "actual": attempt(), "uniform": zero}
    with refused("control_unavailable"):
        ex.reconcile(
            execution_conn, "job-a", "completed", lookup_id="r1",
            context=context(available=False), **look,  # type: ignore[arg-type]
        )  # fmt: skip
    assert job_rows(execution_conn, "job-a").state == "reconciliation_hold"
    state = ex.reconcile(
        execution_conn, "job-a", "completed", lookup_id="r1", context=context(), **look,  # type: ignore[arg-type]
    )  # fmt: skip
    assert state == "succeeded"
    assert outbox_state(execution_conn, "out-1")[0] == "done"


def test_an_absent_effect_in_a_cancelled_scope_is_cancelled(execution_conn: Connection) -> None:
    """A held job of a cancelled scope never returns to the queue after reconciliation."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.complete_cancellation(execution_conn, "job-a", got.fence, lost, context()) == (
        "reconciliation_hold"
    )
    state = ex.reconcile(
        execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
        actual=attempt(), context=context(), uniform=zero,
    )  # fmt: skip
    assert state == "cancelled"


def test_the_effect_guard_runs_only_inside_the_writers_transaction(
    pg_cluster: PgCluster, core_contract_db: CoreContractDb
) -> None:
    """On an idle connection the guard's locks would not hold until a commit: refused."""
    with (
        pg_cluster.role_conn(core_contract_db.name, core_contract_db.migrator) as conn,
        refused("transaction_required"),
    ):
        ex.require_effect_authority(conn, "job-a", 1, context())


def test_tenantless_and_cross_tenant_admission_is_refused(execution_conn: Connection) -> None:
    """No tenantless job without the shared writer path; a child cannot join another tenant's
    root or a finished parent; another tenant's root is ``absent``."""
    with refused("tenant_required"):
        register(execution_conn, plan(tenant_id=None))
    register(execution_conn)
    execution_conn.execute(b"INSERT INTO g2_contract.tenant VALUES ('t2', 0, 0, 'active')")
    with refused("child_mismatch"):
        ex.register_job(
            execution_conn, plan("job-c", parent="job-a", tenant_id="t2", lease_key="c"),
            AUTHORITY, context(tenant_id="t2"),
        )  # fmt: skip
    t2 = context(tenant_id="t2")
    assert ex.root_budget_state(execution_conn, "ledger-job-a", t2) == "absent"
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence, ok("a1"), context())
    with refused("child_mismatch"):
        register(execution_conn, plan("job-d", parent="job-a", lease_key="d"))


def test_a_zero_usage_report_never_refunds_the_dispatched_attempt(
    execution_conn: Connection,
) -> None:
    """With one approved root attempt, a known failure reporting zero usage still spends it:
    the child's attempt is refused (the attempt is charged at dispatch; G4 section 4)."""
    register(execution_conn, plan(approved=limits(attempts=1)))
    register(
        execution_conn, plan("job-c", parent="job-a", approved=limits(attempts=1), lease_key="c")
    )
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    nothing = AttemptOutcome("a1", "known_no_effect", "transient", Usage.of(), None)
    assert ex.finish(execution_conn, "job-a", got.fence, nothing, context(), uniform=zero) == (
        "dead_letter"
    )
    spent, reserved, _, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["attempts"], reserved) == (1, {})
    with refused("budget_exhausted"):
        ex.claim(execution_conn, "job-c", "c1", attempt(), context())
    assert ex.root_budget_state(execution_conn, "ledger-job-a", context()) == "exhausted"


def test_a_completed_effect_labelled_unknown_is_refused_before_settling(
    execution_conn: Connection,
) -> None:
    """``committed`` with ``unknown_effect`` is contradictory: refused with the reservation
    still outstanding, never a hold whose reservation was already settled."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    both = AttemptOutcome("a1", "committed", "unknown_effect", attempt(), "r")
    with refused("invalid_outcome"):
        ex.finish(execution_conn, "job-a", got.fence, both, context())
    assert job_rows(execution_conn, "job-a").state == "running"
    assert A1 in ledger_columns(execution_conn, "ledger-job-a")[1]


def test_every_hold_keeps_its_reservation_unknown_and_resolvable(
    execution_conn: Connection,
) -> None:
    """An unknown handoff with a failure class holds with the whole reservation unknown, so a
    later lookup settles it (no ``reservation_missing``)."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(requests=2), context())
    lost = AttemptOutcome("a1", "handoff_unknown", "transient", None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, context()) == "reconciliation_hold"
    _, reserved, unknown, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert unknown == [A1] and reserved[A1]["requests"] == 2
    state = ex.reconcile(
        execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
        actual=attempt(), context=context(), uniform=zero,
    )  # fmt: skip
    assert state == "retry_wait"


def test_promotion_keeps_the_admitted_not_before(execution_conn: Connection) -> None:
    """``waiting -> ready`` keeps the job's ``not_before`` as its earliest claim time: no claim
    before it (G4 section 3 due time)."""
    register(execution_conn)
    later = value(execution_conn, "SELECT clock_timestamp() + interval '1 day'")
    dep = ex.Dependency("job-a", True, "published")
    waiting = replace(plan("job-b", dependencies=(dep,), lease_key="lease-b"), not_before=later)
    assert register(execution_conn, waiting).state == "waiting"
    published = {"job-a": ex.DependencyResult({"published": "a" * 64}, True)}
    assert ex.promote(execution_conn, "job-b", published, context()) == "ready"
    stored = value(
        execution_conn, "SELECT next_attempt_at FROM g2_contract.worker_lease WHERE job_id='job-b'"
    )
    assert stored == later
    with refused("not_due"):
        ex.claim(execution_conn, "job-b", "b1", attempt(), context())


def test_lookups_are_finite_even_when_each_finds_nothing(  # G4-JOB-27
    execution_conn: Connection,
) -> None:
    """Every lookup charges a request, so repeated ``unknown`` findings exhaust the allowance
    and the job stays an owned hold."""
    register(execution_conn, plan(approved=limits(requests=3)))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    ex.finish(execution_conn, "job-a", got.fence, lost, context())
    look = {"lookup": Usage.of(requests=1), "actual": None, "context": context()}
    for n in range(3):
        assert ex.reconcile(execution_conn, "job-a", "unknown", lookup_id="r", **look) == (  # type: ignore[arg-type]
            "reconciliation_hold"
        ), n
    with refused("reconciliation_exhausted"):
        ex.reconcile(execution_conn, "job-a", "unknown", lookup_id="r", **look)  # type: ignore[arg-type]
    assert job_rows(execution_conn, "job-a").state == "reconciliation_hold"
    assert ledger_columns(execution_conn, "ledger-job-a")[0]["requests"] == 3


def test_renew_promote_reconcile_and_the_effect_guard_need_current_control(
    execution_conn: Connection,
) -> None:
    """Under an unavailable witness each positive operation is refused and changes nothing."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    down = context(available=False)
    with refused("control_unavailable"):
        ex.renew(execution_conn, "job-a", got.fence, down)
    with execution_conn.transaction(), refused("control_unavailable"):
        ex.require_effect_authority(execution_conn, "job-a", got.fence, down)
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, down) == "reconciliation_hold"
    with refused("control_unavailable"):
        ex.reconcile(
            execution_conn, "job-a", "completed", lookup_id="r1", lookup=Usage.of(requests=1),
            actual=attempt(), context=down,
        )  # fmt: skip
    assert job_rows(execution_conn, "job-a").state == "reconciliation_hold"
    dep = ex.Dependency("job-a", True, "published")
    register(execution_conn, plan("job-b", dependencies=(dep,), lease_key="lease-b"))
    published = {"job-a": ex.DependencyResult({"published": "a" * 64}, True)}
    with refused("control_unavailable"):
        ex.promote(execution_conn, "job-b", published, down)
    assert job_rows(execution_conn, "job-b").state == "waiting"
