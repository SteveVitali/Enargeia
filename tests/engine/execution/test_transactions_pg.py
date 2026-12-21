"""The atomic transactions on the installed J1/G2 rows, one connection, rolled back.

Each test drives the kernel through an isolated synthetic fixture (tenant t1, scope s1 made
available by the test, an isolated-fixture witness) and reads the sidecars and G2 projections
back. Case IDs are the G4 contract's.
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import timedelta

import pytest
from psycopg import sql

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


def test_a_scope_without_a_stored_control_row_refuses_positive_operations(
    execution_conn: Connection,
) -> None:
    """No stored control-scope row is unavailable control, a typed refusal (not a crash)."""
    with refused("control_unavailable"):
        ex.register_job(execution_conn, plan(scope_id="s-unknown"), AUTHORITY, context("s-unknown"))
    assert ex.root_budget_state(execution_conn, "ledger-job-a", context("s-unknown")) is None


def test_admission_refuses_a_passed_deadline_and_a_failed_dependency(
    execution_conn: Connection,
) -> None:
    """A job whose absolute deadline has passed, or whose required dependency can no longer
    produce its predicate, is never admitted."""
    with refused("deadline"):
        register(execution_conn, plan(deadline=timedelta(days=1)))  # T0 + 1 day is past
    register(execution_conn)
    dep = ex.Dependency("job-a", True, "published")
    finished = {"job-a": ex.DependencyResult({"captured": "a" * 64}, True)}
    with refused("plan_rejected"):
        register(
            execution_conn, plan("job-b", dependencies=(dep,), lease_key="b"), results=finished
        )
    assert value(execution_conn, "SELECT count(*) FROM j1_contract.job") == 1


def test_a_reconciled_absent_effect_stops_when_the_root_is_exhausted(
    execution_conn: Connection,
) -> None:
    """The job has an attempt left but its root does not (a child spent it): the reconciled
    absent effect is a dead letter, never a retry the root cannot fund."""
    register(execution_conn, plan(approved=limits(attempts=2)))
    child = plan("job-c", parent="job-a", approved=limits(attempts=2), lease_key="lease-c")
    register(execution_conn, child)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, context()) == "reconciliation_hold"
    c1 = ex.claim(execution_conn, "job-c", "c1", attempt(), context())
    ex.finish(execution_conn, "job-c", c1.fence, failed("c1"), context(), uniform=zero)
    state = ex.reconcile(
        execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
        actual=attempt(), context=context(), uniform=zero,
    )  # fmt: skip
    assert state == "dead_letter"


@pytest.mark.parametrize(
    "bad", [pytest.param("", id="empty"), pytest.param("j" * 257, id="oversize")]
)
def test_a_job_identifier_is_bounded_before_any_lookup(
    execution_conn: Connection, bad: str
) -> None:
    """Every operation on a job refuses a job identifier outside 1-256 characters as an
    invalid identifier, not as a missing job."""
    ctx = context()
    stopped = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt())
    calls = [
        lambda: ex.claim(execution_conn, bad, "a1", attempt(), ctx),
        lambda: ex.renew(execution_conn, bad, 1, ctx),
        lambda: ex.finish(execution_conn, bad, 1, stopped, ctx),
        lambda: ex.complete_cancellation(execution_conn, bad, 1, stopped, ctx),
        lambda: ex.reclaim(execution_conn, bad, ctx),
        lambda: ex.promote(execution_conn, bad, {}, ctx),
    ]
    for call in calls:
        with refused("invalid_identifier"):
            call()


def test_a_reclaim_leaves_the_outbox_at_the_claim_fence_without_an_expiry(
    execution_conn: Connection,
) -> None:
    """The outbox fence copies the claim fence and carries an expiry only while leased: a
    reclaim (lease fence + 1, no claim) leaves the bound outbox unknown at the claim's fence."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context(), lease_seconds=1)
    time.sleep(1.2)  # database time passes the one-second claim
    assert ex.reclaim(execution_conn, "job-a", context()) == "reconciliation_hold"
    assert outbox_state(execution_conn, "out-1") == ("unknown", got.fence, None)
    assert job_rows(execution_conn, "job-a").lease_fence == got.fence + 1


def test_the_outbox_keeps_its_due_time_like_the_worker_lease(execution_conn: Connection) -> None:
    """A transition that sets no due time keeps the stored one on both G2 projections: after a
    retry is cancelled the outbox's next attempt is still the retry's due time."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence, failed("a1"), context(), uniform=lambda a, b: b)
    due = value(execution_conn, "SELECT next_attempt_at FROM g2_contract.worker_lease")
    assert due is not None
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    outbox_due = value(
        execution_conn, "SELECT next_attempt_at FROM g2_contract.outbox WHERE outbox_id='out-1'"
    )
    assert outbox_due == due


def test_only_a_waiting_job_is_promoted(execution_conn: Connection) -> None:
    """A promoted (ready) job is not re-evaluated: a second promotion is refused, never answered
    from its dependencies."""
    register(execution_conn)
    dep = ex.Dependency("job-a", True, "published")
    register(execution_conn, plan("job-b", dependencies=(dep,), lease_key="lease-b"))
    published = {"job-a": ex.DependencyResult({"published": "a" * 64}, True)}
    assert ex.promote(execution_conn, "job-b", published, context()) == "ready"
    with refused("invalid_transition"):
        ex.promote(execution_conn, "job-b", {}, context())
    assert job_rows(execution_conn, "job-b").state == "ready"


def test_stopping_and_reconciliation_need_their_own_states(execution_conn: Connection) -> None:
    """``complete_cancellation`` acts only on a stopping job and refuses a contradictory outcome;
    ``reconcile`` acts only on a held job. A running job is neither."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    with refused("invalid_transition"):
        ex.complete_cancellation(execution_conn, "job-a", got.fence, ok("a1"), context())
    with refused("invalid_transition"):
        ex.reconcile(
            execution_conn, "job-a", "completed", lookup_id="r1", lookup=Usage.of(requests=1),
            actual=attempt(), context=context(),
        )  # fmt: skip
    assert job_rows(execution_conn, "job-a").state == "running"
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    both = AttemptOutcome("a1", "committed", "transient", attempt(), None)
    with refused("invalid_outcome"):
        ex.complete_cancellation(execution_conn, "job-a", got.fence, both, context())
    assert job_rows(execution_conn, "job-a").state == "cancel_requested"


def test_the_effect_guard_needs_the_current_fence_and_an_unexpired_claim(
    execution_conn: Connection,
) -> None:
    """A running job's effect guard refuses another fence and, after the claim expires (not yet
    reclaimed), the holder's own fence."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context(), lease_seconds=1)
    with execution_conn.transaction(), refused("stale_fence"):
        ex.require_effect_authority(execution_conn, "job-a", got.fence + 1, context())
    time.sleep(1.2)  # database time passes the one-second claim
    with execution_conn.transaction(), refused("lease_expired"):
        ex.require_effect_authority(execution_conn, "job-a", got.fence, context())
    assert job_rows(execution_conn, "job-a").state == "running"


def test_a_renewal_never_gives_a_done_outbox_effect_an_expiry(execution_conn: Connection) -> None:
    """Only a leased outbox effect follows the heartbeat; one the publisher completed stays done
    without an expiry."""
    register(execution_conn)
    bind_outbox(execution_conn, "out-1", "job-a")
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    execution_conn.execute(
        b"UPDATE g2_contract.outbox SET state='done', lease_until=NULL WHERE outbox_id='out-1'"
    )
    ex.renew(execution_conn, "job-a", got.fence, context())
    assert outbox_state(execution_conn, "out-1") == ("done", got.fence, None)


def test_a_second_attempts_outcome_is_recorded_against_that_attempt(
    execution_conn: Connection,
) -> None:
    """After a retry the latest claimed attempt is the current one: its outcome is recorded
    (under its own document) and the earlier attempt's identifier at the new fence is stale."""
    register(execution_conn)
    first = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", first.fence, failed("a1"), context(), uniform=zero)
    second = ex.claim(execution_conn, "job-a", "a2", attempt(), context())
    assert second.ordinal == 2
    with refused("stale_fence"):
        ex.finish(execution_conn, "job-a", second.fence, ok("a1"), context())
    assert ex.finish(execution_conn, "job-a", second.fence, ok("a2"), context()) == "succeeded"
    outcome = f"{ex.scoped_ref('attempt', 'job-a', 'a2')}#outcome"
    body = value(
        execution_conn, "SELECT body FROM j1_contract.document WHERE document_id=%s", outcome
    )
    assert (body["attempt_id"], body["ordinal"], body["fence"]) == ("a2", 2, second.fence)


def test_no_operation_moves_a_job_outside_the_transition_table(
    execution_conn: Connection,
) -> None:
    """Defence in depth: when a stored job state disagrees with its active claim (a row changed
    outside the kernel), the effect guard refuses a job that is not running, and the outcome is
    refused by the G4 transition table with nothing the transaction wrote surviving."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    execution_conn.execute(b"UPDATE j1_contract.job SET state='succeeded' WHERE job_id='job-a'")
    with execution_conn.transaction(), refused("stale_fence"):
        ex.require_effect_authority(execution_conn, "job-a", got.fence, context())
    before = ledger_columns(execution_conn, "ledger-job-a")
    with refused("invalid_transition"):
        ex.finish(execution_conn, "job-a", got.fence, failed("a1"), context(), uniform=zero)
    rows = job_rows(execution_conn, "job-a")
    assert (rows.state, rows.claim_state, rows.lease_fence) == ("succeeded", "active", got.fence)
    assert ledger_columns(execution_conn, "ledger-job-a") == before


def test_a_refused_admission_leaves_no_scope_lease_or_projection(
    execution_conn: Connection,
) -> None:
    """A root refused at its job document (the catalog lacks ``G4.JobSpec``) rolls back the
    cancellation scope, lease scope and worker lease it had already written."""
    execution_conn.execute(b"DELETE FROM j1_contract.schema_catalog WHERE record_type='G4.JobSpec'")
    with refused("uncatalogued"):
        register(execution_conn)
    counts = value(
        execution_conn,
        "SELECT (SELECT count(*) FROM j1_contract.cancellation_scope),"
        " (SELECT count(*) FROM j1_contract.lease_scope),"
        " (SELECT count(*) FROM g2_contract.worker_lease),"
        " (SELECT count(*) FROM j1_contract.document WHERE record_type LIKE 'G4.%%')",
    )
    assert counts == (0, 0, 0, 0)


def test_a_child_naming_another_cancellation_scope_is_refused_before_consulting_it(
    execution_conn: Connection,
) -> None:
    """A child of ``job-a`` naming a cancellation scope other than its parent's (missing, or
    another root's cancelled one) is ``child_mismatch``: the parent check runs before any
    cancellation scope is read or locked, so neither ``cancellation_missing`` nor ``cancelled``
    is ever the answer."""
    register(execution_conn)
    register(execution_conn, plan("job-b", lease_key="lease-b"))
    ex.cancel(execution_conn, "cancel-job-b", "authority:cancel", context())
    for scope in ("cancel-other", "cancel-job-b"):
        with refused("child_mismatch"):
            register(
                execution_conn,
                plan("job-c", parent="job-a", cancellation=scope, lease_key="lease-c"),
            )


def test_a_root_approved_for_no_attempt_is_admitted_but_never_claimed(
    execution_conn: Connection,
) -> None:
    """The G2 projection bounds ``max_attempts`` to 1-5: a root approved for zero attempts is
    admitted with the G2 floor of one, and its root ledger, not the projection, refuses the
    claim."""
    assert register(execution_conn, plan(approved=limits(attempts=0))).state == "ready"
    stored = value(execution_conn, "SELECT max_attempts FROM g2_contract.worker_lease")
    assert stored == 1
    with refused("budget_exhausted"):
        ex.claim(execution_conn, "job-a", "a1", attempt(), context())


def _uncatalogue_attempts(conn: Connection) -> None:
    """Simulate a catalog that lost ``G4.Attempt`` after attempts were journalled: drop the
    document's catalog foreign key and the row, inside the test's rolled-back transaction."""
    row = conn.execute(
        b"SELECT conname FROM pg_constraint WHERE contype='f'"
        b" AND conrelid='j1_contract.document'::regclass"
        b" AND confrelid='j1_contract.schema_catalog'::regclass"
    ).fetchone()
    assert row is not None
    drop = sql.SQL("ALTER TABLE j1_contract.document DROP CONSTRAINT {}")
    conn.execute(drop.format(sql.Identifier(row[0])))
    conn.execute(b"DELETE FROM j1_contract.schema_catalog WHERE record_type='G4.Attempt'")


@pytest.mark.parametrize("op", ["finish", "complete_cancellation", "reclaim"])
def test_a_refusal_at_the_outcome_document_rolls_the_whole_outcome_back(
    execution_conn: Connection, op: str
) -> None:
    """The outcome document is each outcome transaction's last write: when it is refused the
    ledger settlement, lease change and state change made before it are rolled back too."""
    conn = execution_conn
    register(conn)
    seconds = 1 if op == "reclaim" else 60
    got = ex.claim(conn, "job-a", "a1", attempt(), context(), lease_seconds=seconds)
    if op == "complete_cancellation":
        ex.cancel(conn, "cancel-job-a", "authority:cancel", context())
    stopped = AttemptOutcome("a1", "known_no_effect", "cancelled", attempt())
    calls = {
        "finish": lambda: ex.finish(conn, "job-a", got.fence, failed("a1"), context()),
        "complete_cancellation": lambda: ex.complete_cancellation(
            conn, "job-a", got.fence, stopped, context()
        ),
        "reclaim": lambda: ex.reclaim(conn, "job-a", context()),
    }
    if op == "reclaim":
        time.sleep(1.2)  # database time passes the one-second claim
    before = (job_rows(conn, "job-a"), ledger_columns(conn, "ledger-job-a"))
    _uncatalogue_attempts(conn)
    with refused("uncatalogued"):
        calls[op]()
    assert (job_rows(conn, "job-a"), ledger_columns(conn, "ledger-job-a")) == before


def test_a_stopped_attempts_outcome_must_name_that_attempt(execution_conn: Connection) -> None:
    """``complete_cancellation`` refuses an outcome for another attempt identifier at the
    stopped attempt's own fence, and the job keeps stopping."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    stopped = AttemptOutcome("a9", "known_no_effect", "cancelled", attempt())
    with refused("stale_fence"):
        ex.complete_cancellation(execution_conn, "job-a", got.fence, stopped, context())
    assert job_rows(execution_conn, "job-a").state == "cancel_requested"


def test_a_reclaim_moves_the_worker_lease_fence_with_the_lease_scope(
    execution_conn: Connection,
) -> None:
    """The reclaim's fence increment reaches the G2 worker lease too, so the expired holder's
    fence is stale on both."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context(), lease_seconds=1)
    time.sleep(1.2)  # database time passes the one-second claim
    assert ex.reclaim(execution_conn, "job-a", context()) == "reconciliation_hold"
    rows = job_rows(execution_conn, "job-a")
    assert (rows.lease_fence, rows.worker_fence) == (got.fence + 1, got.fence + 1)


def test_reclaim_takes_back_only_the_running_holders_claim(execution_conn: Connection) -> None:
    """Defence in depth: with rows changed outside the kernel, an expired claim is reclaimed
    only for the job that is both running and the lease's current holder."""
    register(execution_conn, plan("job-a", lease_key="shared"))
    register(execution_conn, plan("job-b", lease_key="shared"))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context(), lease_seconds=1)
    time.sleep(1.2)  # database time passes the one-second claim
    execution_conn.execute(b"UPDATE j1_contract.job SET state='running' WHERE job_id='job-b'")
    with refused("not_claimed"):
        ex.reclaim(execution_conn, "job-b", context())  # running, but not the holder
    execution_conn.execute(b"UPDATE j1_contract.job SET state='succeeded' WHERE job_id='job-a'")
    with refused("not_claimed"):
        ex.reclaim(execution_conn, "job-a", context())  # the holder, but not running
    rows = job_rows(execution_conn, "job-a")
    assert (rows.claim_state, rows.lease_fence) == ("active", got.fence)


def test_a_reconciled_absent_effect_in_a_cancelled_scope_settles_its_reservation(
    execution_conn: Connection,
) -> None:
    """The cancelled outcome of a lookup settles the held reservation: the attempt and the
    lookup are spent and nothing stays outstanding or unresolved."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.cancel(execution_conn, "cancel-job-a", "authority:cancel", context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    ex.complete_cancellation(execution_conn, "job-a", got.fence, lost, context())
    state = ex.reconcile(
        execution_conn, "job-a", "absent", lookup_id="r1", lookup=Usage.of(requests=1),
        actual=attempt(), context=context(), uniform=zero,
    )  # fmt: skip
    assert state == "cancelled"
    spent, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["attempts"], spent["requests"], reserved, unknown, certainty) == (
        1, 1, {}, [], "known",
    )  # fmt: skip


def test_a_lookup_settles_only_a_hold_whose_reservation_is_unresolved(
    execution_conn: Connection,
) -> None:
    """Defence in depth: when the root ledger no longer lists the held attempt as unresolved
    (a row changed outside the kernel), the lookup is refused and charges nothing."""
    register(execution_conn)
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    lost = AttemptOutcome("a1", "handoff_unknown", None, None)
    assert ex.finish(execution_conn, "job-a", got.fence, lost, context()) == "reconciliation_hold"
    execution_conn.execute(
        b"UPDATE j1_contract.root_budget SET unknown_reservations='[]'::jsonb"
        b" WHERE ledger_id='ledger-job-a'"
    )
    before = ledger_columns(execution_conn, "ledger-job-a")
    with refused("reservation_missing"):
        ex.reconcile(
            execution_conn, "job-a", "completed", lookup_id="r1", lookup=Usage.of(requests=1),
            actual=attempt(), context=context(),
        )  # fmt: skip
    assert ledger_columns(execution_conn, "ledger-job-a") == before
    assert job_rows(execution_conn, "job-a").state == "reconciliation_hold"


def _held_with_a_lookup(conn: Connection) -> None:
    register(conn)
    got = ex.claim(conn, "job-a", "a1", attempt(), context())
    ex.finish(conn, "job-a", got.fence, AttemptOutcome("a1", "handoff_unknown", None, None),
              context())  # fmt: skip
    ex.reserve_lookup(conn, "job-a", lookup_id="r1", lookup=Usage.of(requests=1), context=context())


def test_a_reserved_lookup_is_unknown_until_it_is_charged(execution_conn: Connection) -> None:
    """From its reservation a lookup is listed as unknown; its charge, which needs no current
    control, spends it once, and the finding then settles the job without charging again."""
    _held_with_a_lookup(execution_conn)
    _, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert len(reserved) == len(unknown) == 2 and certainty == "unresolved"
    charged = ex.charge_lookup(execution_conn, "job-a", "r1", context(available=False))
    spent, reserved, unknown, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["requests"], list(reserved), unknown) == (1, [A1], [A1])
    with refused("reservation_missing"):
        ex.charge_lookup(execution_conn, "job-a", "r1", context())
    state = ex.reconcile(
        execution_conn, "job-a", "completed", lookup_id="r1", lookup=charged,
        actual=attempt(), context=context(),
    )  # fmt: skip
    spent, reserved, unknown, certainty = ledger_columns(execution_conn, "ledger-job-a")
    assert (state, spent["requests"], reserved, unknown) == ("succeeded", 1, {}, [])
    assert certainty == "known"


def test_a_charge_names_exactly_the_lookup_it_was_made_for(execution_conn: Connection) -> None:
    """Another lookup's or another job's charge does not let a finding skip its own, also once
    its own lookup is charged (no open reservation is left to tell them apart)."""
    _held_with_a_lookup(execution_conn)
    ex.charge_lookup(execution_conn, "job-a", "r1", context(available=False))
    for other in (ex.ChargedLookup("job-a", "r2"), ex.ChargedLookup("job-b", "r1")):
        with refused("invalid_budget"):
            ex.reconcile(
                execution_conn, "job-a", "completed", lookup_id="r1", lookup=other,
                actual=attempt(), context=context(),
            )  # fmt: skip
    with refused("job_missing"):
        ex.charge_lookup(execution_conn, "job-a", "r1", context(tenant_id="t2"))


def test_a_lookup_still_reserved_was_never_charged(execution_conn: Connection) -> None:
    """A ``ChargedLookup`` for a lookup whose reservation is still open settles nothing: the
    finding would otherwise go free."""
    _held_with_a_lookup(execution_conn)
    with refused("invalid_budget"):
        ex.reconcile(
            execution_conn, "job-a", "completed", lookup_id="r1",
            lookup=ex.ChargedLookup("job-a", "r1"), actual=attempt(), context=context(),
        )  # fmt: skip


@pytest.mark.parametrize("past_limit", [False, True])
def test_a_lookup_passes_the_roots_requests_only_when_asked(
    execution_conn: Connection, past_limit: bool
) -> None:
    """By default a lookup without a request left is an owned hold (``reconciliation_exhausted``,
    G4-JOB-27); an operator's reconcile asks ``past_limit`` (B70, ADR-128 §2): it is reserved
    and, once charged, recorded as spend past the approved requests."""
    register(execution_conn, plan(approved=limits(requests=0)))
    got = ex.claim(execution_conn, "job-a", "a1", attempt(), context())
    ex.finish(execution_conn, "job-a", got.fence,
              AttemptOutcome("a1", "handoff_unknown", None, None), context())  # fmt: skip
    if not past_limit:
        with refused("reconciliation_exhausted"):
            ex.reserve_lookup(execution_conn, "job-a", lookup_id="r1",
                              lookup=Usage.of(requests=1), context=context())  # fmt: skip
        return
    ex.reserve_lookup(execution_conn, "job-a", lookup_id="r1", lookup=Usage.of(requests=1),
                      context=context(), past_limit=True)  # fmt: skip
    ex.charge_lookup(execution_conn, "job-a", "r1", context(available=False))
    spent, reserved, unknown, _ = ledger_columns(execution_conn, "ledger-job-a")
    assert (spent["requests"], list(reserved), unknown) == (1, [A1], [A1])
