"""The kernel over the landed owners on PostgreSQL: the records the native registration kernel
committed, the execution kernel's own job, fence and cancellation, the canonical scope locks and
the database's clock. The activation chain, the facts and the run effect store are fixtures."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from typing import Any

import psycopg
import pytest

from engine.execution import AttemptOutcome, cancel, finish
from engine.normalization import NormalizationRefusal
from engine.semantic_rules import plain
from tests.support.canonical_commits import TENANT, context
from tests.support.execution import attempt
from tests.support.native_handles import NativeWorld, accept, writer_database
from tests.support.normalization import (
    LICENCE,
    PERMIT_RECORD,
    NormalizationWorld,
    expected_result,
    infer_now,
    refingerprinted,
    stored_world,
)
from tests.support.postgres import PgCluster, RowSecurityDb, RowSecurityFactory

pytestmark = pytest.mark.pg
BOUND = 30  # seconds any wait of these tests may last


@pytest.fixture(scope="module")
def normalization_db(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> RowSecurityDb:
    return writer_database(pg_cluster, row_security_factory)


@pytest.fixture
def native(pg_cluster: PgCluster, normalization_db: RowSecurityDb) -> Iterator[NativeWorld]:
    """The native trace's starting state in one rolled-back transaction."""
    with pg_cluster.role_conn(normalization_db.name, normalization_db.migrator) as conn:
        yield NativeWorld(conn).seed()


@pytest.fixture
def stored(native: NativeWorld) -> NormalizationWorld:
    """``execution-AB`` after the registration of A1 and B1."""
    accept(native)
    return stored_world(native)


def refused(world: NormalizationWorld, **where: Any) -> tuple[str, str]:
    with pytest.raises(NormalizationRefusal) as caught:
        world.run(**where)
    assert world.runs.rows == {}
    return caught.value.kind, caught.value.code


def test_registered_records_give_the_expected_assertions(stored: NormalizationWorld) -> None:
    result = plain(stored.run(tenant_id=TENANT).result)
    found, expected = result["emission_batch"], expected_result()["emission_batch"]
    assert [found[m] for m in ("status", "processed_observations", "withheld_observations",
                               "complete_in_declared_frame", "unmapped_selectors")] == [
        "partial", 2, 0, True, ["physical_operating_state"]]  # fmt: skip
    for ours, theirs in zip(found["proposals"], expected["proposals"], strict=True):
        for member in ("subject", "predicate", "support", "valid_extent", "approved_join_ref",
                       "observation_clocks", "native_preservation_refs", "extraction_ref",
                       "anomaly_codes", "origin", "polarity"):  # fmt: skip
            assert ours[member] == stored.chain.current(theirs[member]), member
        assert ours["produced_at"] == stored.execution["inference_at"]


def test_a_run_writes_nothing_to_the_canonical_store(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    before = native.native_counts()
    stored.run(tenant_id=TENANT)
    assert native.native_counts() == before
    assert native.count("engine_p2.assertion_version") == 0


def test_nothing_is_normalized_before_its_registration(native: NativeWorld) -> None:
    world = stored_world(native)
    kind, code = refused(world, tenant_id=TENANT)
    assert (kind, code) == ("stale", "base_snapshot_not_coherent")


def test_another_tenant_has_neither_records_nor_job(stored: NormalizationWorld) -> None:
    stored.chain.tenant = "another-tenant"
    kind, _ = refused(stored, tenant_id="another-tenant")
    assert kind == "unavailable"  # the execution kernel knows no such job for it


def test_a_registered_binding_is_compared_with_the_requests(stored: NormalizationWorld) -> None:
    stored.execution["native_subject_bindings"][0]["native_grain"] = "another grain"
    assert refused(stored, tenant_id=TENANT) == ("invalid", "subject_binding_differs")


def test_a_handle_whose_stored_body_changed_is_not_read(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    ours = stored.native.handle

    class Changed:
        batch, binding, coherent = (
            stored.native.batch, stored.native.binding, stored.native.coherent,
        )  # fmt: skip

        @staticmethod
        def handle(conn: Any, tenant_id: str, record_id: str) -> Any:
            import dataclasses

            return dataclasses.replace(ours(conn, tenant_id, record_id), verified=False)

    stored.native = Changed()
    assert refused(stored, tenant_id=TENANT) == ("unavailable", "native_handle_not_exact")


def test_a_cancelled_job_normalizes_nothing(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    cancel(native.conn, "cancel-A", "authority:fixture", context("A", TENANT))
    infer_now(stored)
    assert refused(stored, tenant_id=TENANT)[0] in ("stale", "unavailable")


def test_a_job_that_ended_normalizes_nothing(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    held = native.claims["job-A"]
    outcome = AttemptOutcome(held.attempt_id, "accepted", "none", attempt())
    finish(native.conn, "job-A", held.fence, outcome, context("A", TENANT))
    infer_now(stored)
    assert refused(stored, tenant_id=TENANT)[0] in ("stale", "unavailable")


def test_a_job_taken_over_refuses_the_old_holder_and_serves_the_new_one(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    native.refence("job-A")
    infer_now(stored)
    assert refused(stored, tenant_id=TENANT) == ("stale", "stale_fence")
    stored.request["fence"] = 2
    assert not stored.run(tenant_id=TENANT).replayed


def test_an_inference_is_not_before_its_claim(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    native.refence("job-A")
    stored.request["fence"] = 2
    assert refused(stored, tenant_id=TENANT) == ("invalid", "inference_precedes_claim")


def test_a_moved_policy_epoch_is_read_from_the_locked_scope(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    native.x("UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'")
    assert refused(stored, tenant_id=TENANT) == ("stale", "policy_epoch_changed")


def test_an_unregistered_observation_has_no_binding(
    native: NativeWorld, stored: NormalizationWorld
) -> None:
    from engine.native_handles import read_subject_binding

    found = read_subject_binding(native.conn, PERMIT_RECORD, "native-v2-1")
    assert found == stored.execution["native_subject_bindings"][0]
    assert read_subject_binding(native.conn, PERMIT_RECORD, LICENCE) is None
    assert read_subject_binding(native.conn, "nobody", "native-v2-1") is None


# --- two callers -------------------------------------------------------------------------------


@pytest.fixture
def committed(
    pg_cluster: PgCluster, row_security_factory: RowSecurityFactory
) -> Iterator[tuple[NormalizationWorld, Callable[[], psycopg.Connection[Any]]]]:
    """The registered world committed in a database of its own, and more connections to it."""
    database, opened = writer_database(pg_cluster, row_security_factory), []

    def connect() -> psycopg.Connection[Any]:
        conn = pg_cluster.connect(database.name, role=database.migrator)
        opened.append(conn)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.execute(f"SET lock_timeout = '{BOUND}s'".encode())
        conn.commit()
        return conn

    seed = connect()
    native = NativeWorld(seed).seed()
    accept(native)
    world = stored_world(native)
    seed.commit()
    seed.isolation_level = None
    yield world, connect
    for conn in opened:
        conn.close()


def test_a_second_caller_waits_and_is_served_the_first_ones_result(
    committed: tuple[NormalizationWorld, Callable[[], psycopg.Connection[Any]]],
) -> None:
    """The first caller holds the owned scope until it commits; the second then reads the recorded
    effect. Neither waits longer than the test's bound and the effect is recorded once."""
    world, connect = committed
    second = connect()
    world.conn.execute(b"SELECT 1")
    first = world.run(tenant_id=TENANT)
    kernel, request = world.kernel(), refingerprinted(world.request)
    outcome: list[Any] = []

    def call() -> None:
        try:
            second.execute(b"SELECT 1")
            outcome.append(kernel.run(second, request, tenant_id=TENANT, scope_id="A"))
        except Exception as error:
            outcome.append(error)

    caller = threading.Thread(target=call, daemon=True)
    caller.start()
    caller.join(timeout=1)
    assert caller.is_alive() and outcome == []  # it waits for the scope, before any judgement
    world.conn.commit()
    caller.join(timeout=BOUND)
    assert not caller.is_alive()
    (served,) = outcome
    assert not isinstance(served, Exception), served
    assert served.replayed and plain(served.result) == plain(first.result)
    assert world.runs.asked.count("record") == 1


def test_a_wait_that_is_cut_short_is_a_typed_refusal(
    committed: tuple[NormalizationWorld, Callable[[], psycopg.Connection[Any]]],
) -> None:
    world, connect = committed
    second = connect()
    second.execute(b"SET lock_timeout = '300ms'")
    second.commit()
    world.conn.execute(b"SELECT 1")
    world.run(tenant_id=TENANT)
    second.execute(b"SELECT 1")
    with pytest.raises(NormalizationRefusal) as caught:
        world.kernel().run(second, refingerprinted(world.request), tenant_id=TENANT, scope_id="A")
    assert caught.value.kind == "unavailable"
