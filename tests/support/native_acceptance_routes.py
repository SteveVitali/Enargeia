"""Native acceptance owner support shared by the C201-UI13 route tests and the browser test server:
``AcceptanceMount`` commits the run's budget root job for one tenant in a fresh storage
installation, builds the native intake world of ``tests.support.native_acceptance`` (a stream
qualified for ``snapshot``, its preservation profile recorded) over the losing intake, and the
owner with the real kernel bridge (``KernelAcceptances``) and the batch store over that
installation; ``decide`` claims a deciding job, runs the scheduler's handler and records its
outcome (``finish``), as the one scheduler does. Synthetic fixture state only.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from engine.execution import claim, finish, read_job
from engine.native_acceptance import (
    KernelAcceptances,
    NativeAcceptanceHandler,
    StagedBatch,
    proposal_of,
)
from engine.repair_runs import StoredHolds
from engine.workbench.capability_catalog import catalog
from engine.workbench.native_acceptance import NativeAcceptanceOwner
from engine.workbench.native_handles import NativeHandleStore

from .acquisition import ROOT as RUN_ROOT
from .canonical_commits import CommitWorld, available_witness, context
from .execution import AUTHORITY, attempt
from .native_acceptance import IntakeWorld, LosingIntake, intake_world, permits
from .postgres import Connection, PgCluster, StorageDb
from .source_catalog import REALM


class AcceptanceMount:
    def __init__(self, cluster: PgCluster, database: StorageDb, tenant: str, now: datetime):
        self.tenant = tenant

        def connect() -> Connection:
            conn = cluster.connect(database.name, role=database.migrator)
            conn.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant,))
            conn.commit()
            return conn

        seed = connect()
        CommitWorld(seed, tenant=tenant).seed(scopes=("A",)).root(
            "job-R", "A", "cancel-R", ledger=RUN_ROOT
        )
        seed.commit()
        seed.close()
        self.connect = connect
        self.world: IntakeWorld = intake_world(now, capabilities=("snapshot",), tenant=tenant)
        losing = LosingIntake(
            self.world.acquisition.runs, self.world.acquisition.contracts.contracts
        )
        losing.record_profile(REALM, dict(self.world.profile), tenant_id=tenant, now=now)
        self.world.intake = losing
        self.intake = losing
        self.jobs = KernelAcceptances(losing, connect, available_witness, "A", AUTHORITY)
        self.owner = NativeAcceptanceOwner(
            losing, catalog(), jobs=self.jobs, store=NativeHandleStore(connect), holds=StoredHolds()
        )

    def staged(self, numbers: Sequence[int] = (1, 2)) -> StagedBatch:
        """A staged intake of a complete comparable frame of the numbered permits."""
        return self.world.stage(self.world.staged_run(permits(*numbers)))

    def request_body(self, staged: StagedBatch, **changes: Any) -> dict[str, Any]:
        """The closed acceptance proposal request of ``staged`` (its sidecar and receipt)."""
        return {
            "batch_ref": {"contract_owner": "C201.NativeAcceptedBatchV2", "id": staged.batch_id,
                          "evidence_locator": f"native-batch:{staged.batch_id}"},
            "acceptance_policy_binding": self.world.binding(staged),
            "expected_native_head_ref": None,
            "extraction_receipt_refs": [staged.extraction_ref()],
        } | changes  # fmt: skip

    def decide(self, job_id: str) -> Any:
        """Claim the deciding job, run the scheduler's handler for it and record its outcome."""
        conn = self.connect()
        try:
            held = claim(conn, job_id, f"{job_id}-attempt", attempt(),
                         context("A", self.tenant), lease_seconds=600)  # fmt: skip
            view = read_job(conn, job_id, ("A",), self.tenant)
            conn.commit()
        finally:
            conn.close()
        handler = NativeAcceptanceHandler(self.intake, self.connect, available_witness, "A")
        assert view is not None and proposal_of(str(view.spec["payload_ref"])) is not None
        outcome = handler.run(view, held, lambda: datetime.now(UTC))
        conn = self.connect()  # the scheduler records the attempt (its claim ends)
        try:
            finish(conn, job_id, held.fence, outcome, context("A", self.tenant))
            conn.commit()
        finally:
            conn.close()
        return outcome

    def pending_jobs(self) -> list[str]:
        """The deciding jobs not yet run: ``ready`` children of the run's root job."""
        conn = self.connect()
        try:
            rows = conn.execute(
                "SELECT job_id FROM j1_contract.job WHERE state = 'ready'"
                " AND parent_job_id = 'job-R' ORDER BY job_id"
            ).fetchall()
            conn.commit()
        finally:
            conn.close()
        return [str(r[0]) for r in rows]
