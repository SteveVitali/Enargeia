"""The NativeBatchReady consumer over the batches native acceptance actually wrote (D-DISC03C-11):
a ``native_batch_ready`` packet built for an accepted batch is consumed only after the batch is
resolved by its exact identity in the caller's tenant through native acceptance's own stored
inspection (``read_native_batch``, via the workbench's ``StoredBatches`` seam), and the outbox
row's pointer names exactly that batch. The packet names the real stream contract version (its
kind and digest as the native contract registry recorded them, its catalog sources the stream's
own), and the batch's stored ``store`` binding must be exactly the packet's admission: nothing
else of the batch body is interpreted."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.native_acceptance import read_native_batch
from engine.semantic_intake import EvidenceViews, SemanticIntake
from engine.workbench.commands import CommandRefusal
from engine.workbench.semantic_intake import StoredBatches
from tests.support.canonical_commits import CommitWorld
from tests.support.native_acceptance import IntakeWorld as AcceptanceWorld
from tests.support.native_acceptance import accept_here, permits
from tests.support.native_acceptance import intake_world as acceptance_world
from tests.support.native_contracts import REALM, TENANT
from tests.support.postgres import PgCluster, StorageDb
from tests.support.release_holds import NO_HOLDS, FixtureHolds
from tests.support.semantic_intake import (
    FixtureInbox,
    FixtureReferences,
    IntakeWorld,
    c201_ref,
)
from tests.support.use_policy import R2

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
    batches = StoredBatches(_OpenStore(rows.conn), NO_HOLDS)  # type: ignore[arg-type]
    intake = SemanticIntake(world.acquisition.contracts.desk, refs, batches)
    views = EvidenceViews(intake, inbox)
    return IntakeWorld(world.acquisition.contracts, refs, batches, inbox,  # type: ignore[arg-type]
                       intake, views, world.tick(), world.tenant)  # fmt: skip


def _stream(
    world: AcceptanceWorld, batch: dict[str, Any]
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """The exact C201 ``Ref`` of the batch's stream version as the native contract registry
    recorded it, and the catalog objects that version acquires from."""
    version = world.acquisition.stream
    ref = version.ref
    assert (ref.id, ref.version) == (batch["contract_ref"]["id"], batch["contract_ref"]["version"])
    body = version.body()
    sources = (body["publisher_ref"]["id"], body["dataset_ref"]["id"],
               *(r["id"] for r in body["distribution_refs"]),
               *(r["id"] for r in body["service_refs"]))  # fmt: skip
    return ({"kind": ref.kind, "id": ref.id, "version": ref.version,
             "digest": {"algorithm": "sha256", "hex": ref.digest, "subject": "contract"}},
            sources)  # fmt: skip


def _packet(
    semantic: IntakeWorld, world: AcceptanceWorld, batch: dict[str, Any], batch_id: str,
    **changes: Any,
) -> dict[str, Any]:  # fmt: skip
    stream, sources = _stream(world, batch)
    continuity = semantic.packet()["native_continuity"] | {"source_epoch": batch["resource_epoch"]}
    return semantic.packet(
        kind="native_batch_ready", batch_id=batch_id, stream_ref=stream, stream_sources=sources,
        coverage_ref=c201_ref("CoverageAssessment", str(batch["coverage_ref"]), subject="manifest"),
        native_continuity=continuity, **changes,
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
    packet = _packet(semantic, world, batch, batch_id)
    assert packet["stream_ref"]["kind"] == "acquisition_stream"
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
        pytest.param(
            {"stream_kind": "StreamContract"},
            "rejected",
            "batch_stream_mismatch",
            id="other-stream-kind",
        ),
        pytest.param(
            {"epoch": "epoch-other"}, "rejected", "batch_epoch_mismatch", id="other-source-epoch"
        ),
    ],
)
def test_a_packet_for_any_other_batch_is_never_accepted(
    native_rows: CommitWorld, change: dict[str, str], status: str, reason: str
) -> None:
    world, batch_id = _accepted_batch(native_rows)
    stored = read_native_batch(native_rows.conn, TENANT, batch_id)
    assert stored is not None
    batch = dict(stored.document["batch"])
    semantic = _intake(world, native_rows)
    packet = _packet(semantic, world, batch, change.get("batch_id", batch_id))
    if "stream" in change or "stream_kind" in change:  # verified and covered: only the batch
        renamed = {"id": change["stream"]} if "stream" in change else {}  # differs
        kind = {"kind": change["stream_kind"]} if "stream_kind" in change else {}
        packet["stream_ref"] = packet["stream_ref"] | renamed | kind
        semantic.refs.add(packet["stream_ref"], tenant_id=semantic.tenant,
                          sources=_stream(world, batch)[1])  # fmt: skip
    if "epoch" in change:
        packet["native_continuity"]["source_epoch"] = change["epoch"]
    state = semantic.deliver(packet, tenant_id=change.get("tenant"))
    receipt = state.receipts[-1].document
    assert (receipt["status"], receipt["reason"]) == (status, reason)
    assert receipt["consumed_imports"] == []


def test_a_hold_on_a_source_of_the_batchs_stream_blocks_its_packet(
    native_rows: CommitWorld,
) -> None:
    """The batch was stored under the ``store`` review over the stream's resources: a hold on any
    of them (here the publisher's R2) blocks the packet, and its redelivery is judged again."""
    world, batch_id = _accepted_batch(native_rows)
    stored = read_native_batch(native_rows.conn, TENANT, batch_id)
    assert stored is not None
    semantic = _intake(world, native_rows)
    packet = _packet(semantic, world, dict(stored.document["batch"]), batch_id)
    semantic.hold(R2, "H-2")
    state = semantic.deliver(packet)
    assert (state.status, state.receipts[-1].document["reason"]) == ("blocked", "use_deny")


def test_another_tenant_cannot_resolve_the_batch(native_rows: CommitWorld) -> None:
    """The stored inspection joins the batch to its own tenant: for any other tenant the exact
    batch ID resolves to nothing."""
    _, batch_id = _accepted_batch(native_rows)
    batches = StoredBatches(_OpenStore(native_rows.conn), NO_HOLDS)  # type: ignore[arg-type]
    assert batches.inspect(TENANT, batch_id) is not None
    assert batches.inspect("tenant-b", batch_id) is None
    assert REALM == "synthetic"


def test_a_batch_that_an_open_repair_withholds_is_not_there(native_rows: CommitWorld) -> None:
    """Named itself, or by one of its observations; and where nobody knows, nothing is told."""
    world, batch_id = _accepted_batch(native_rows)
    store: Any = _OpenStore(native_rows.conn)
    stored = StoredBatches(store, NO_HOLDS).inspect(TENANT, batch_id)
    assert stored is not None
    for name in (batch_id, stored["batch"]["observation_refs"][-1]):
        holds = FixtureHolds(lambda node: False, lambda node, scope, name=name: node[1] == name)
        assert StoredBatches(store, holds).inspect(TENANT, batch_id) is None
    with pytest.raises(CommandRefusal) as refused:
        StoredBatches(store, None).inspect(TENANT, batch_id)
    assert refused.value.status == 503 and world.tenant == TENANT
