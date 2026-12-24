"""The kernel bridge of native acceptance: the deciding job is a child of the run's budget root
job, and the scheduler's handler decides under the claim's fence in its own committed
transaction (C201 I03/I07; G4)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest

from engine.execution import claim, read_job
from engine.native_acceptance import (
    JOB_KIND,
    KernelAcceptances,
    NativeAcceptanceHandler,
    payload_of,
)
from tests.support.acquisition import ROOT as RUN_ROOT
from tests.support.canonical_commits import CommitWorld, available_witness, context
from tests.support.execution import AUTHORITY, attempt
from tests.support.native_acceptance import IntakeWorld, intake_world, permits
from tests.support.native_contracts import REALM, TENANT
from tests.support.postgres import Connection, PgCluster, StorageDb, StorageFactory

pytestmark = pytest.mark.pg


@pytest.fixture
def bridge_db(
    pg_cluster: PgCluster, storage_factory: StorageFactory
) -> Iterator[Callable[[], Connection]]:
    """Scope ``A`` with the run's budget root job (``job-R``) committed in a fresh installation;
    a connection factory acting for the fixture tenant."""
    database: StorageDb = storage_factory("native_acceptance")

    def connect() -> Connection:
        conn = pg_cluster.connect(database.name, role=database.migrator)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    seed = connect()
    world = CommitWorld(seed, tenant=TENANT).seed(scopes=("A",))
    world.root("job-R", "A", "cancel-R", ledger=RUN_ROOT)
    seed.commit()
    seed.close()
    yield connect


def _bridge(world: IntakeWorld, connect: Callable[[], Connection]) -> KernelAcceptances:
    return KernelAcceptances(world.intake, connect, available_witness, "A", AUTHORITY)


def _claimed(connect: Callable[[], Connection], job_id: str) -> tuple[object, object]:
    conn = connect()
    try:
        held = claim(conn, job_id, f"{job_id}-attempt", attempt(), context("A", TENANT),
                     lease_seconds=600)  # fmt: skip
        view = read_job(conn, job_id, ("A",), TENANT)
        conn.commit()
        return view, held
    finally:
        conn.close()


def test_the_deciding_job_is_a_child_of_the_runs_budget_root(
    bridge_db: Callable[[], Connection],
) -> None:
    """The deciding job shares the run's root ledger and cancellation scope, carries the
    acceptance payload and is admitted once per proposal (a repeated admission is the same
    job)."""
    world = intake_world(datetime.now(UTC), capabilities=("snapshot",))
    bridge = _bridge(world, bridge_db)
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged, admit=lambda p: bridge.register(REALM, p, "c-propose"))
    assert proposal.job_id is not None
    again = bridge.register(REALM, proposal, "c-propose")
    assert again == proposal.job_id
    conn = bridge_db()
    try:
        row = conn.execute(
            "SELECT parent_job_id, root_ledger_id, cancellation_scope_id FROM j1_contract.job"
            " WHERE job_id = %s",
            (proposal.job_id,),
        ).fetchone()
        view = read_job(conn, proposal.job_id, ("A",), TENANT)
    finally:
        conn.close()
    assert row == ("job-R", RUN_ROOT, "cancel-R")
    assert view is not None
    assert (view.spec["kind"], view.spec["payload_ref"]) == (
        JOB_KIND,
        payload_of(REALM, proposal.proposal_id),
    )


def test_the_handler_decides_under_the_claim_and_records_after_the_commit(
    bridge_db: Callable[[], Connection],
) -> None:
    """The scheduler's handler commits the batch under the job's fence and only then records
    the decision; the committed rows are visible to another connection."""
    world = intake_world(datetime.now(UTC), capabilities=("snapshot",))
    bridge = _bridge(world, bridge_db)
    staged = world.stage(world.staged_run(permits(1, 2)))
    proposal = world.propose(staged, admit=lambda p: bridge.register(REALM, p, "c-propose"))
    assert proposal.job_id is not None
    view, held = _claimed(bridge_db, proposal.job_id)
    handler = NativeAcceptanceHandler(world.intake, bridge_db, available_witness, "A")
    outcome = handler.run(view, held, lambda: datetime.now(UTC))  # type: ignore[arg-type]
    assert outcome.effect_state == "committed"
    decision = world.intake.decision(REALM, staged.decision_id, tenant_id=world.tenant)
    assert decision is not None and decision.accepted_batch_id == staged.batch_id
    conn = bridge_db()
    try:
        count = conn.execute(
            "SELECT count(*) FROM engine_p2.native_batch_member WHERE batch_id = %s",
            (staged.batch_id,),
        ).fetchone()
    finally:
        conn.close()
    assert count == (2,)


def test_a_refused_decision_is_a_known_no_effect_and_the_batch_proposable_again(
    bridge_db: Callable[[], Connection],
) -> None:
    """A guard that moved after the proposal ends the attempt with no effect (its G4 failure
    class), records the refusal on the proposal and leaves the staged batch proposable."""
    world = intake_world(datetime.now(UTC), capabilities=("snapshot",))
    bridge = _bridge(world, bridge_db)
    staged = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(staged, admit=lambda p: bridge.register(REALM, p, "c-propose"),
                             head="native-batch-never")  # fmt: skip
    assert proposal.job_id is not None
    view, held = _claimed(bridge_db, proposal.job_id)
    handler = NativeAcceptanceHandler(world.intake, bridge_db, available_witness, "A")
    outcome = handler.run(view, held, lambda: datetime.now(UTC))  # type: ignore[arg-type]
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "stale_head")
    refused = world.intake.proposal(REALM, proposal.proposal_id)
    assert refused is not None and refused.state == "refused:native_head_changed"
    current = world.intake.staged(REALM, staged.batch_id, tenant_id=world.tenant)
    assert current is not None and current.state == "staged"
