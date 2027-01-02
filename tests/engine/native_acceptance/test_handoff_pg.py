"""The V2 batch handoff: native handles are registered over the batches native acceptance actually
wrote, through the native handle owner's registration (D-DATA02B-3; C201 R2 step 3)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from engine.native_acceptance import handle_seeds
from tests.support.native_acceptance import IntakeWorld, accept_here, permits, profile_document
from tests.support.native_contracts import REALM, TENANT
from tests.support.native_handles import (
    NativeWorld,
    accept,
    native_proposal,
    refingerprint,
    writer_database,
)
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory
from tests.support.use_policy import R1

pytestmark = pytest.mark.pg


@pytest.fixture(scope="module")
def handoff_db(pg_cluster: PgCluster, row_security_factory: RowSecurityFactory) -> RowSecurityDb:
    """A row-security installation whose owner is a member of its validated-writer role (a
    test-only grant in a throwaway database: the tenantless handle rows' one path)."""
    return writer_database(pg_cluster, row_security_factory)


@pytest.fixture
def handle_rows(pg_cluster: PgCluster, handoff_db: RowSecurityDb) -> Iterator[NativeWorld]:
    """The native-trace starting state of scope ``A`` (its kernel job claimed, its source-record
    types registered) acting for the intake world's tenant, rolled back after the test."""
    with pg_cluster.role_conn(handoff_db.name, handoff_db.migrator) as conn:
        yield NativeWorld(conn, tenant=TENANT).seed(scopes=("A",))


def _bound_to_r1(body: dict[str, Any]) -> dict[str, Any]:
    """The registration's participant bindings, scoped to the intake's resource (the fixture
    use gate judges them; their act and evaluation are the D201 fixtures')."""
    for participant in body["attempt"]["participants"]:
        for binding in participant["current_policy_bindings"]:
            binding["f1_evaluation"]["request_scope"]["resource_versions"] = [R1.to_json()]
    return refingerprint(body)


def test_native_handles_register_over_the_batch_native_acceptance_wrote(
    comparable_world: IntakeWorld, handle_rows: NativeWorld
) -> None:
    """An accepted batch's handle seeds (one per native key tuple, naming every member
    observation of it) register through ``accept_registration``: each tuple gets one native
    identity attached to the accepted observations, with no semantic activation."""
    world, rows = comparable_world, handle_rows
    staged = world.stage(world.staged_run([*permits(1), *permits(2), *permits(2)]))
    proposal = world.propose(staged, job="native-job-A")
    accept_here(world, rows, proposal, job="native-job-A")
    seeds = handle_seeds(
        rows.conn, TENANT, staged.batch_id, record_kind="Permit",
        discriminator="documented-native-frame-1",
    )  # fmt: skip
    assert [s["native_key_values"] for s in seeds] == [["P-1"], ["P-2"]]
    assert [len(s["observation_refs"]) for s in seeds] == [1, 2]
    before = rows.count("engine_p2.native_handle_attachment")
    batch = seeds[0]["accepted_batch_refs"]
    body = _bound_to_r1(native_proposal(rows, seeds, name="handoff", owning=["A"], batches=batch))
    registration = accept(rows, body, tenant=TENANT)
    assert [(h[0], h[3]) for h in registration.handles] == [(s["id"], "new") for s in seeds]
    assert rows.count("engine_p2.native_handle_attachment") - before == 3
    attached = rows.value(
        "SELECT count(DISTINCT batch_id) FROM engine_p2.native_handle_attachment"
        " WHERE source_record_id = ANY(%s)",
        [s["id"] for s in seeds],
    )
    assert attached == 1


def test_handle_seeds_are_stable_and_carry_each_tuples_own_continuity(
    comparable_world: IntakeWorld, handle_rows: NativeWorld
) -> None:
    """An at-least-once consumer asking twice gets the same seed identities (derived from the
    batch and the tuple; review MINOR-8 b); each seed's continuity is its observations' own key
    status, never a caller default: a candidate key is ``candidate`` and a key seen with
    different content is one ``conflicting`` seed (audit 8)."""
    world, rows = comparable_world, handle_rows
    staged = world.stage(world.staged_run([*permits(1), *permits(8), *permits(8, status="X")]))
    accept_here(world, rows, world.propose(staged, job="native-job-A"), job="native-job-A")

    def asked() -> list[dict[str, Any]]:
        return handle_seeds(
            rows.conn, TENANT, staged.batch_id, record_kind="Permit", discriminator="frame-1"
        )

    first = asked()
    assert first == asked()
    assert [(s["native_key_values"], s["continuity"], len(s["observation_refs"]))
            for s in first] == [(["P-1"], "candidate", 1), (["P-8"], "conflicting", 2)]  # fmt: skip
    assert len({s["id"] for s in first}) == 2


def test_a_documented_native_key_is_a_source_scoped_seed(
    comparable_world: IntakeWorld, handle_rows: NativeWorld
) -> None:
    """Under a profile whose key semantics are the source's documented native key, a key seen
    once is ``documented_key`` and its seed is ``source_scoped``."""
    world, rows = comparable_world, handle_rows
    documented = world.intake.record_profile(
        REALM, profile_document(world.acquisition, version="2", key_semantics="documented_native"),
        tenant_id=world.tenant, now=world.tick(),
    )  # fmt: skip
    staged = world.stage(world.staged_run(permits(1)), profile_ref=documented["ref"])
    assert [o["key_status"] for o in staged.observations] == ["documented_key"]
    accept_here(world, rows, world.propose(staged, job="native-job-A"), job="native-job-A")
    seeds = handle_seeds(
        rows.conn, TENANT, staged.batch_id, record_kind="Permit", discriminator="frame-1"
    )
    assert [s["continuity"] for s in seeds] == ["source_scoped"]


def test_one_native_tuple_in_two_batches_has_two_seed_identities(
    comparable_world: IntakeWorld, handle_rows: NativeWorld
) -> None:
    """D-DISC03C-14 (b): a seed's stable identity includes its batch, so the same native key tuple
    accepted in two batches (the head and the next frame) never shares one seed identity; within
    one batch the identity is stable across reads."""
    world, rows = comparable_world, handle_rows
    first = world.stage(world.staged_run(permits(1)))
    accept_here(world, rows, world.propose(first, job="native-job-A"), job="native-job-A")
    world.tick(60)
    second = world.stage(world.staged_run(permits(1)))
    proposal = world.propose(second, head=first.batch_id, job="native-job-A")
    accept_here(world, rows, proposal, job="native-job-A")

    def seeds(batch_id: str) -> list[dict[str, Any]]:
        return handle_seeds(rows.conn, TENANT, batch_id, record_kind="Permit",
                            discriminator="documented-native-frame-1")  # fmt: skip

    (one,), (two,) = seeds(first.batch_id), seeds(second.batch_id)
    assert one["native_key_values"] == two["native_key_values"] == ["P-1"]
    assert one["id"] != two["id"]
    assert [s["id"] for s in seeds(first.batch_id)] == [one["id"]]
