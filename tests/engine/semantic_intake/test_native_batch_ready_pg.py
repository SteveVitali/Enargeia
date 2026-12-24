"""The NativeBatchReady consumer over the batches native acceptance actually wrote (D-DISC03C-11):
a ``native_batch_ready`` packet built for an accepted batch is consumed only after the batch is
resolved by its exact identity in the caller's tenant through native acceptance's own stored
inspection (``read_native_batch``, via the workbench's ``StoredBatches`` seam), and the outbox
row's pointer names exactly that batch; nothing interprets the batch body."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.native_acceptance import read_native_batch
from engine.semantic_intake import EvidenceViews, SemanticIntake
from engine.workbench.semantic_intake import StoredBatches
from tests.support.canonical_commits import CommitWorld
from tests.support.native_acceptance import IntakeWorld as AcceptanceWorld
from tests.support.native_acceptance import accept_here, permits
from tests.support.native_acceptance import intake_world as acceptance_world
from tests.support.native_contracts import REALM, TENANT
from tests.support.postgres import PgCluster, StorageDb
from tests.support.semantic_intake import (
    FixtureInbox,
    FixtureReferences,
    IntakeWorld,
    c201_ref,
)

pytestmark = pytest.mark.pg


class _OpenStore:
    """A ``NativeHandleStore`` stand-in reading through the test's open (rolled-back)
    transaction, so ``StoredBatches`` runs ``read_native_batch`` over the rows just written."""

    def __init__(self, conn: Any) -> None:
        self.conn = conn

    def read(self, tenant_id: str, view: Callable[[Any], Any]) -> Any:
        return view(self.conn)


@pytest.fixture
def native_rows(pg_cluster: PgCluster, storage_db: StorageDb) -> Iterator[CommitWorld]:
    """Scope ``A`` with its claimed root job ``job-A``, rolled back after the test."""
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        yield CommitWorld(conn, tenant=TENANT).seed(scopes=("A",))


def _accepted_batch(rows: CommitWorld) -> tuple[AcceptanceWorld, str]:
    world = acceptance_world(datetime.now(UTC), capabilities=("snapshot",))
    staged = world.stage(world.staged_run([*permits(1), *permits(2)]))
    accept_here(world, rows, world.propose(staged))
    return world, staged.batch_id


def _intake(world: AcceptanceWorld, rows: CommitWorld) -> IntakeWorld:
    refs, inbox = FixtureReferences(), FixtureInbox()
    batches = StoredBatches(_OpenStore(rows.conn))  # type: ignore[arg-type]
    intake = SemanticIntake(world.acquisition.contracts.desk, refs, batches)
    views = EvidenceViews(intake, inbox)
    return IntakeWorld(world.acquisition.contracts, refs, batches, inbox,  # type: ignore[arg-type]
                       intake, views, world.tick(), world.tenant)  # fmt: skip


def _packet(semantic: IntakeWorld, batch: dict[str, Any], batch_id: str) -> dict[str, Any]:
    return semantic.packet(
        kind="native_batch_ready", batch_id=batch_id,
        stream_ref=c201_ref("StreamContract", str(batch["contract_ref"]["id"]),
                            version=str(batch["contract_ref"]["version"])),
        coverage_ref=c201_ref("CoverageAssessment", str(batch["coverage_ref"]), subject="manifest"),
    )  # fmt: skip


def test_a_native_batch_ready_packet_resolves_the_stored_batch_exactly(
    native_rows: CommitWorld,
) -> None:
    world, batch_id = _accepted_batch(native_rows)
    stored = read_native_batch(native_rows.conn, TENANT, batch_id)
    assert stored is not None
    batch = stored.document["batch"]
    pointer = native_rows.value(
        "SELECT dependency_id FROM g2_contract.outbox WHERE effect_key = %s",
        f"native-batch-ready:{batch_id}",
    )
    assert pointer == batch_id  # the NativeBatchReady row is a pointer to exactly this batch
    semantic = _intake(world, native_rows)
    packet = _packet(semantic, batch, batch_id)
    state = semantic.deliver(packet)
    receipt = state.receipts[-1].document
    assert receipt["status"] == "accepted", receipt["reason"]
    assert receipt["consumed_imports"] == [packet["admission"], packet["accepted_batch"]]
    assert packet["accepted_batch"] == {"contract_owner": "C201.NativeAcceptedBatchV2",
                                        "id": batch_id,
                                        "evidence_locator": f"native-batch:{batch_id}"}  # fmt: skip
    view = semantic.assemble(state).document()
    assert view["parent_packet_ref"] == state.ref
    assert view["sample"]["availability"] == "unavailable"


@pytest.mark.parametrize(
    ("change", "status", "reason"),
    [
        pytest.param({"batch_id": "batch-unknown"}, "blocked", "batch_unresolved", id="unknown"),
        pytest.param(
            {"stream": "stream-other"}, "rejected", "batch_stream_mismatch", id="other-stream"
        ),
        pytest.param({"tenant": "tenant-b"}, "blocked", "admission_unknown", id="other-tenant"),
    ],
)
def test_a_packet_for_any_other_batch_is_never_accepted(
    native_rows: CommitWorld, change: dict[str, str], status: str, reason: str
) -> None:
    world, batch_id = _accepted_batch(native_rows)
    stored = read_native_batch(native_rows.conn, TENANT, batch_id)
    assert stored is not None
    batch = dict(stored.document["batch"])
    if "stream" in change:
        batch["contract_ref"] = {"id": change["stream"], "version": "1"}
    semantic = _intake(world, native_rows)
    packet = _packet(semantic, batch, change.get("batch_id", batch_id))
    state = semantic.deliver(packet, tenant_id=change.get("tenant"))
    receipt = state.receipts[-1].document
    assert (receipt["status"], receipt["reason"]) == (status, reason)
    assert receipt["consumed_imports"] == []


def test_another_tenant_cannot_resolve_the_batch(native_rows: CommitWorld) -> None:
    """The stored inspection joins the batch to its own tenant: for any other tenant the exact
    batch ID resolves to nothing."""
    _, batch_id = _accepted_batch(native_rows)
    batches = StoredBatches(_OpenStore(native_rows.conn))  # type: ignore[arg-type]
    assert batches.inspect(TENANT, batch_id) is not None
    assert batches.inspect("tenant-b", batch_id) is None
    assert REALM == "synthetic"
