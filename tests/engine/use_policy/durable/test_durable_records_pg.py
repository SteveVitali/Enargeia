"""The durable policy records (ADR-132, DEFERRALS D-FUND04-2): what the store keeps of each
registry write, in commit order, append-only, restart-safe and never forked by a second
registry; and the refusals of the installed schema for the record types it cannot hold."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.use_policy import GateFailure, HistoryError, PolicyRegistry, evaluate_use
from engine.use_policy.durable_records import (
    DatabaseRecordStore,
    PolicyWrite,
    StoreConflict,
    StoredRecord,
    StoreUnavailable,
    body_sha256,
    storage_id,
)
from engine.use_policy.records import thaw
from tests.support.database.contract_rows import CoreContractRows
from tests.support.policy_store import PolicyStoreDb, new_scope, store_in
from tests.support.postgres import Connection, PgCluster
from tests.support.use_policy import (
    APPOINTMENTS,
    FP_ID,
    R1,
    T0,
    T1,
    World,
    decision_json,
    durable_registries,
    field_policy_json,
    ref,
    resource_json,
    scope_json,
)

pytestmark = pytest.mark.pg


@pytest.fixture
def writer(pg_cluster: PgCluster, shared_policy_db: PolicyStoreDb) -> Iterator[Connection]:
    """The validated writer on the shared database, rolled back at the end."""
    with pg_cluster.role_conn(shared_policy_db.name, shared_policy_db.writer) as conn:
        conn.execute("SELECT 1")
        yield conn


def durable_world(store: DatabaseRecordStore) -> World:
    with durable_registries(lambda: store):
        return World()


def stored(store: DatabaseRecordStore, record_type: str) -> list[Any]:
    return [r for r in store.records() if r.record_type == record_type]


def test_each_write_keeps_its_exact_records_in_commit_order(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    world = durable_world(store)
    first = world.decide("D1")
    world.decide(
        "D1", version="2", supersedes=ref("D1"), activate=False
    )  # fmt: skip
    records = store.records()
    snapshot = world.registry.snapshot()
    resources = [r for r in records if r.record_type == "F1.SourceResource"]
    assert [(r.object_id, r.version_key) for r in resources] == [("R1", "1"), ("R2", "1"),
                                                                  ("R3", "1")]  # fmt: skip
    for r in resources:
        assert r.body == thaw(snapshot.resources[ref(r.object_id)].raw)
        assert r.validated_at == T0 and r.tenant_id is None
    policies = stored(store, "F1.FieldPolicy")
    assert {(p.object_id, p.version_key) for p in policies} == {
        (v.id, v.version) for v in snapshot.field_policies
    }
    assert all(p.current for p in policies)
    decisions = stored(store, "F1.AdmissionDecision")
    assert [(d.version_key, d.supersedes, d.current) for d in decisions] == [
        ("1", None, False),
        ("2", "1", True),
    ]
    assert decisions[0].body == first
    # One commit point per stored write, dense and in the order the writes were accepted.
    sequences = [r.sequence for r in records]
    assert sequences == sorted(sequences) == list(range(1, len(records) + 1))
    digests = writer.execute(
        "SELECT storage_id, body_sha256 FROM g2_contract.validated_record WHERE scope_id = %s",
        (store.scope_id,),
    ).fetchall()
    by_id = {
        storage_id(r.record_type, r.object_id, r.version_key): body_sha256(r.body) for r in records
    }
    assert dict(digests) == by_id


def test_writes_without_an_installed_home_store_nothing(writer: Connection) -> None:
    """Transitions, holds, delegations, exceptions and entitlements advance the epoch but have no
    core validated-record row (the core schema has no home for them; ADR-132): only the
    policy-registry journal keeps them (ADR-219), one row per write."""
    store = store_in(writer, new_scope(writer))
    world = durable_world(store)
    world.decide("D1")  # records the decision, then six lifecycle transitions per resource
    world.entitle()
    kinds = {r.record_type for r in store.records()}
    assert kinds == {"F1.SourceResource", "F1.FieldPolicy", "F1.AdmissionDecision"}
    assert len(store.records()) == 3 + 6 + 1
    assert world.registry.epoch > len(store.records())
    journal = store.writes_after(0)
    assert [epoch for epoch, _ in journal] == list(range(1, world.registry.epoch + 1))
    assert {fact.kind for _, fact in journal} >= {
        "F1.LifecycleTransition", "registry.CustomerEntitlement",
    }  # fmt: skip


def test_a_refused_store_write_leaves_the_registry_unchanged(writer: Connection) -> None:
    scope = new_scope(writer)
    durable_world(store_in(writer, scope))
    second = PolicyRegistry(APPOINTMENTS, store=store_in(writer, scope))
    with pytest.raises(StoreConflict):
        second.record_resource(resource_json("R1"), actor="agent", now=T0)
    assert second.epoch == 0 and second.history("resource", "R1") == ()


def test_a_second_registry_never_forks_a_stored_history(writer: Connection) -> None:
    """A registry that does not know the stored writes (another process, or this one after a
    restart) cannot record over them: the journal refuses a write that is not its next epoch
    (ADR-219; ADR-132's head compare-and-set stays beneath it). After ``refresh`` the registry
    holds the stored history and moves the head only from the version stored."""
    scope = new_scope(writer)
    durable_world(store_in(writer, scope))
    second = PolicyRegistry(APPOINTMENTS, store=store_in(writer, scope))
    with pytest.raises(StoreConflict, match="refresh the registry from the store"):
        second.record_resource(resource_json("R9"), actor="agent", now=T0)
    assert second.epoch == 0 and second.history("field_policy", FP_ID.id) == ()
    heads = writer.execute(
        "SELECT version_key FROM g2_contract.semantic_head WHERE scope_id = %s"
        " AND record_type = 'F1.FieldPolicy' AND object_id = %s",
        (scope, FP_ID.id),
    ).fetchall()
    assert heads == [("1",)]
    second.refresh()
    assert [p.ref.version for p in second.history("field_policy", FP_ID.id)] == ["1"]
    second.record_resource(resource_json("R9"), actor="agent", now=T0)
    fresh = field_policy_json(FP_ID.id, [ref("R9")], ["PERMIT_NUM"], version="2")
    second.record_field_policy(fresh, actor="assessor", now=T0)
    heads = writer.execute(
        "SELECT version_key FROM g2_contract.semantic_head WHERE scope_id = %s"
        " AND record_type = 'F1.FieldPolicy' AND object_id = %s",
        (scope, FP_ID.id),
    ).fetchall()
    assert heads == [("2",)]


def test_a_decision_cannot_supersede_a_version_the_store_lacks(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    body = decision_json("D7", scope_json([R1], [FP_ID]), version="2", supersedes=ref("D7"))
    bogus = StoredRecord(
        "F1.AdmissionDecision", "D7", "2", body, head=True, expected_head="1", supersedes="1"
    )
    with pytest.raises(StoreConflict):
        store.persist(PolicyWrite((bogus,), T0))
    assert store.records() == ()


def test_stored_records_survive_a_restart(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """A new connection and a new store (a restarted process) read exactly what was committed:
    bodies, versions, supersession, current heads and commit order."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)
        conn.commit()
        store = store_in(conn, scope, nested=False)  # each write commits on its own
        world = durable_world(store)
        world.decide("D1")
        world.decide("D1", version="2", supersedes=ref("D1"), activate=False)
        before = store.records()
    with pg_cluster.role_conn(db.name, db.writer) as again:
        after = store_in(again, scope, nested=False).records()
        high_water = again.execute(
            "SELECT knowledge_high_water FROM g2_contract.control_scope WHERE scope_id = %s",
            (scope,),
        ).fetchone()
    assert after == before and len(after) == 3 + 6 + 2
    assert high_water == (len(after),)


def test_concurrent_writers_take_distinct_commit_points(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """Two writers of one registry scope serialize: the second waits for the first's commit,
    is refused as behind the journal (never forking it, ADR-219), and after ``refresh`` takes the
    next epoch and commit point instead of colliding with the first."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as setup:
        scope = new_scope(setup)
        setup.commit()
    with (
        pg_cluster.role_conn(db.name, db.writer) as first,
        pg_cluster.role_conn(db.name, db.writer) as second,
    ):
        a = PolicyRegistry(APPOINTMENTS, store=store_in(first, scope))
        b = PolicyRegistry(APPOINTMENTS, store=store_in(second, scope, nested=False))
        first.execute("SELECT 1")  # the first writer's transaction stays open after its write
        a.record_resource(resource_json("RA"), actor="agent", now=T0)
        outcome: list[object] = []

        def write() -> None:
            try:
                outcome.append(b.record_resource(resource_json("RB"), actor="agent", now=T0))
            except Exception as error:  # reported below
                outcome.append(error)

        thread = threading.Thread(target=write)
        thread.start()
        thread.join(timeout=1.0)
        assert thread.is_alive(), "the second writer must wait for the first's commit"
        first.commit()
        thread.join(timeout=30)
        assert len(outcome) == 1 and isinstance(outcome[0], StoreConflict)
        assert b.refresh() == 1
        assert b.record_resource(resource_json("RB"), actor="agent", now=T0) == 2
        rows = second.execute(
            "SELECT object_id, knowledge_sequence FROM g2_contract.validated_record"
            " WHERE scope_id = %s ORDER BY knowledge_sequence",
            (scope,),
        ).fetchall()
        assert rows == [("RA", 1), ("RB", 2)]


def test_an_evaluation_is_one_unversioned_row_of_its_tenant(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    world = durable_world(store)
    world.decide()
    world.entitle()
    outcome = evaluate_use(world.request(), world.registry, world.control, T1)
    with pytest.raises(StoreConflict, match="not written under context"):
        store.record_evaluation(outcome)  # a tenant's row needs that tenant's context
    writer.execute("SELECT set_config('app.tenant_id', 'tenant-a', true)")
    sid = store.record_evaluation(outcome)
    row = writer.execute(
        "SELECT record_type, object_id, version_key, tenant_id, body FROM"
        " g2_contract.validated_record WHERE storage_id = %s",
        (sid,),
    ).fetchone()
    assert row == ("F1.UseEvaluation", outcome.id, "", "tenant-a", outcome.to_json())
    head = writer.execute(
        "SELECT storage_id FROM g2_contract.semantic_head WHERE scope_id = %s"
        " AND record_type = 'F1.UseEvaluation' AND object_id = %s",
        (store.scope_id, outcome.id),
    ).fetchone()
    assert head == (sid,)
    writer.execute("SELECT set_config('app.tenant_id', 'tenant-b', true)")
    assert [r for r in store.records() if r.record_type == "F1.UseEvaluation"] == []


def test_tenantless_records_are_not_written_under_a_tenant_context(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    writer.execute("SELECT set_config('app.tenant_id', 'tenant-a', true)")
    registry = PolicyRegistry(APPOINTMENTS, store=store)
    with pytest.raises(StoreConflict, match="not written under context"):
        registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    assert registry.epoch == 0


def test_only_a_sealed_evaluation_is_stored(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    world = durable_world(store)
    world.decide()
    world.entitle()
    outcome = evaluate_use(world.request(), world.registry, world.control, T1)
    with pytest.raises(ValueError, match="sealed"):
        store.record_evaluation(replace(outcome))
    assert stored(store, "F1.UseEvaluation") == []


@pytest.mark.parametrize(
    ("record_type", "version_key"),
    [("F1.UseEvaluation", "1"), ("F1.AdmissionDecision", ""), ("F1.LifecycleTransition", "1")],
)
def test_a_stored_record_has_its_installed_identity(record_type: str, version_key: str) -> None:
    with pytest.raises(ValueError):
        StoredRecord(record_type, "x", version_key, {"id": "x"})


def test_a_second_write_of_a_version_meets_the_primary_key(writer: Connection) -> None:
    store = store_in(writer, new_scope(writer))
    registry = PolicyRegistry(APPOINTMENTS, store=store)
    registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    with pytest.raises(StoreConflict):
        store.persist(registry_write_of(resource_json("R1")))
    assert len(store.records()) == 1


def registry_write_of(body: dict[str, Any]) -> PolicyWrite:
    record = StoredRecord("F1.SourceResource", body["id"], body["version"], body)
    return PolicyWrite((record,), T0)


# -- the installed schema's refusals (the record types this store cannot hold) ----------------


@pytest.mark.parametrize("record_type", ["F1.LifecycleTransition", "F1.ExceptionCase"])
def test_the_installed_catalog_has_no_validated_record_type_for(
    writer: Connection, record_type: str
) -> None:
    """core_base.sql:53 (``record_type`` references ``g2_contract.schema_catalog``) with
    core_base.sql:502-506 (the F1 rows): no lifecycle transition or exception case row."""
    scope = new_scope(writer)
    rows = CoreContractRows(writer, integrated=True, seed=False)
    rows.commit_point(scope, 1)
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        rows.validated_record(
            "probe", record_type, body={"id": "x"}, object_id="x", version_key="1",
            tenant_id=None, scope_id=scope, body_sha256="0" * 64,
            validator_sha256="0" * 64, retention_ref="rd",
        )  # fmt: skip


def test_an_f1_document_needs_actual_typed_authority_rows(
    pg_cluster: PgCluster, shared_policy_db: PolicyStoreDb
) -> None:
    """core_tail.sql:11,13,217: J1 documents can be typed F1.LifecycleTransition or
    F1.ExceptionCase, but core_tail.sql:221-230 refuses one whose policy binding and retention
    disposition are not an actual F1.UseEvaluation and F6.RetentionDisposition row; no such row
    governs the registry's own records. As the superuser (row security aside), rolled back."""
    with pg_cluster.role_conn(shared_policy_db.name, None) as admin:
        scope = new_scope(admin)
        rows = CoreContractRows(admin, integrated=True, seed=False)
        rows.commit_point(scope, 1)
        rows.validated_record(
            "resource-row", "F1.SourceResource", body=resource_json("R1"), object_id="R1",
            version_key="1", tenant_id=None, scope_id=scope, body_sha256="0" * 64,
            validator_sha256="0" * 64, retention_ref="rd",
        )  # fmt: skip
        uri = "urn:enargeia:schema:F1:1.0.0#/$defs/LifecycleTransition"
        with pytest.raises(psycopg.errors.RaiseException, match="actual typed use evaluation"):
            admin.execute(
                "INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
                " body_sha256, tenant_id, policy_binding_id, retention_disposition_id,"
                " created_at) VALUES ('t1', 'F1.LifecycleTransition', %s, '{}'::jsonb, %s,"
                " NULL, 'resource-row', 'resource-row', now())",
                (uri, "0" * 64),
            )


def test_the_catalogs_hold_no_fund04_registry_record(
    pg_cluster: PgCluster, shared_policy_db: PolicyStoreDb
) -> None:
    """Delegations, holds and entitlements are FUND04's own records (ADR-009 §3), and the
    validated-record catalog has no F1 lifecycle transition or exception case: no installed
    table can hold them."""
    with pg_cluster.role_conn(shared_policy_db.name, None) as admin:
        g2 = {r for (r,) in admin.execute("SELECT record_type FROM g2_contract.schema_catalog")}
        j1 = {r for (r,) in admin.execute("SELECT record_type FROM j1_contract.schema_catalog")}
    names = ("Delegation", "Hold", "Entitlement")
    assert not [r for r in g2 | j1 if any(n in r for n in names)]
    f1 = {r for r in g2 if r.startswith("F1.")}
    assert f1 == {
        "F1.SourceResource", "F1.AdmissionDecision", "F1.FieldPolicy", "F1.UseEvaluation",
        "F1.CorrectionDirective",
    }  # fmt: skip


def test_registry_rules_refuse_before_the_store_is_asked(writer: Connection) -> None:
    """The one set of rules runs first: an in-process refusal never reaches the database."""
    store = store_in(writer, new_scope(writer))
    world = durable_world(store)
    count = len(store.records())
    with pytest.raises(HistoryError):
        world.registry.record_decision(
            decision_json("D1", scope_json([R1], [FP_ID]), version="2", supersedes=ref("D9")),
            actor="assessor", purpose_class="general", now=T0,
        )  # fmt: skip
    assert len(store.records()) == count


@pytest.mark.parametrize(
    ("record_type", "body", "match"),
    [
        ("F1.SourceResource", resource_json("R2"), "not R1@1"),
        ("F1.FieldPolicy", resource_json("R1"), "not its type"),
        ("F1.UseEvaluation", {"id": "R1"}, "only by record_evaluation"),
    ],
)
def test_a_stored_body_is_its_type_and_identity(
    writer: Connection, record_type: str, body: dict[str, Any], match: str
) -> None:
    store = store_in(writer, new_scope(writer))
    version = "" if record_type == "F1.UseEvaluation" else "1"
    record = StoredRecord(record_type, "R1", version, body)
    with pytest.raises(StoreConflict, match=match):
        store.persist(PolicyWrite((record,), T0))
    assert store.records() == ()


def test_a_store_refuses_a_connection_in_the_wrong_state(
    pg_cluster: PgCluster, shared_policy_db: PolicyStoreDb
) -> None:
    """An idle-connection store never writes inside a caller's transaction (the write would be
    the caller's to lose), and a nested store never commits on its own."""
    db = shared_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)  # leaves the connection inside a transaction
        registry = PolicyRegistry(APPOINTMENTS, store=store_in(conn, scope, nested=False))
        with pytest.raises(StoreUnavailable, match="inside a transaction") as refused:
            registry.record_resource(resource_json("R1"), actor="agent", now=T0)
        assert not refused.value.unknown
        assert registry.epoch == 0 and registry.snapshot() is not None
        conn.rollback()
        nested = PolicyRegistry(APPOINTMENTS, store=store_in(conn, scope))
        with pytest.raises(StoreUnavailable, match="idle"):
            nested.record_resource(resource_json("R1"), actor="agent", now=T0)


class _CommitThenLose:
    """A connection whose write transactions commit and then report a lost connection: the
    commit outcome the store sees is unknown."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn
        self.info = conn.info

    def execute(self, *args: Any) -> Any:
        return self._conn.execute(*args)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._conn.transaction():
            yield
        raise psycopg.OperationalError("connection lost after COMMIT")


def test_an_unknown_commit_outcome_fails_the_registry_closed(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)
        conn.commit()
        lossy = DatabaseRecordStore(
            _CommitThenLose(conn),  # type: ignore[arg-type]
            scope_id=scope, retention_disposition_ref="rd", nested=False,
        )  # fmt: skip
        world = World()
        registry = PolicyRegistry(APPOINTMENTS, store=lossy)
        with pytest.raises(StoreUnavailable, match="outcome unknown") as lost:
            registry.record_resource(resource_json("R1"), actor="agent", now=T0)
        assert lost.value.unknown
        # The row may be stored (here it is), so the registry no longer serves policy ...
        assert len(store_in(conn, scope, nested=False).records()) == 1
        assert registry.snapshot() is None
        outcome = evaluate_use(world.request(), registry, world.control, T1)
        assert isinstance(outcome, GateFailure)
        assert outcome.reason_code == "policy_service_unavailable"
        # ... and refuses every later write, in memory and in the store.
        with pytest.raises(StoreUnavailable):
            registry.record_resource(resource_json("R2"), actor="agent", now=T0)
        with pytest.raises(StoreUnavailable, match="earlier write"):
            lossy.persist(registry_write_of(resource_json("R3")))
        assert len(store_in(conn, scope, nested=False).records()) == 1


def test_one_object_never_has_two_current_versions_across_scopes(writer: Connection) -> None:
    """Record identity is database-wide: a field policy current in one registry scope cannot
    be made current again (at another version) in a second scope (ADR-133 §7)."""
    first = PolicyRegistry(APPOINTMENTS, store=store_in(writer, new_scope(writer)))
    second = PolicyRegistry(APPOINTMENTS, store=store_in(writer, new_scope(writer)))
    first.record_resource(resource_json("RA"), actor="agent", now=T0)
    first.record_field_policy(
        field_policy_json("FP-X", [ref("RA")], ["F"]), actor="assessor", now=T0
    )
    second.record_resource(resource_json("RB"), actor="agent", now=T0)
    later = field_policy_json("FP-X", [ref("RB")], ["F"], version="2")
    with pytest.raises(StoreConflict, match="current in another registry scope"):
        second.record_field_policy(later, actor="assessor", now=T0)
    assert second.history("field_policy", "FP-X") == ()
    heads = writer.execute(
        "SELECT version_key FROM g2_contract.semantic_head"
        " WHERE record_type = 'F1.FieldPolicy' AND object_id = 'FP-X'"
    ).fetchall()
    assert heads == [("1",)]


class _CommitThenInterrupt(_CommitThenLose):
    """Commits, then is interrupted before the outcome reaches the store (not a psycopg error)."""

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._conn.transaction():
            yield
        raise KeyboardInterrupt


def test_an_interruption_at_commit_fails_the_store_and_registry_closed(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as conn:
        scope = new_scope(conn)
        conn.commit()
        interrupted = DatabaseRecordStore(
            _CommitThenInterrupt(conn),  # type: ignore[arg-type]
            scope_id=scope, retention_disposition_ref="rd", nested=False,
        )  # fmt: skip
        registry = PolicyRegistry(APPOINTMENTS, store=interrupted)
        with pytest.raises(KeyboardInterrupt):
            registry.record_resource(resource_json("R1"), actor="agent", now=T0)
        assert registry.snapshot() is None
        try:  # a store that was not broken would write (and be interrupted) again
            interrupted.persist(registry_write_of(resource_json("R3")))
        except BaseException as error:  # the exact refusal is asserted below
            refused: BaseException | None = error
        else:
            refused = None
        assert isinstance(refused, StoreUnavailable) and "earlier write" in str(refused)


class _FaultBeforeWriting(_CommitThenLose):
    """Raises ``fault`` at the write's first statement: nothing has reached the store."""

    def __init__(self, conn: Connection, fault: BaseException) -> None:
        super().__init__(conn)
        self.fault: BaseException | None = fault

    def execute(self, *args: Any) -> Any:
        if self.fault is not None:
            fault, self.fault = self.fault, None
            raise fault
        return self._conn.execute(*args)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._conn.transaction():
            yield


@pytest.mark.parametrize("fault", [RuntimeError("synthetic fault"), KeyboardInterrupt()])
def test_a_fault_before_any_write_leaves_the_registry_serving(
    writer: Connection, fault: BaseException
) -> None:
    """An exception the store says nothing about, raised before any statement could store a
    record, is not an unknown outcome: the registry keeps serving and writes again (ADR-134 §6)."""
    scope = new_scope(writer)
    store = DatabaseRecordStore(
        _FaultBeforeWriting(writer, fault),  # type: ignore[arg-type]
        scope_id=scope, retention_disposition_ref="rd", nested=True,
    )  # fmt: skip
    registry = PolicyRegistry(APPOINTMENTS, store=store)
    with pytest.raises(type(fault)):
        registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    assert store.last_outcome_unknown is False
    assert registry.snapshot() is not None
    registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    assert [r.object_id for r in store_in(writer, scope).records()] == ["R1"]


class _Opaque:
    """A store that says nothing about its outcomes and fails: the registry fails closed."""

    def persist(self, write: PolicyWrite) -> None:
        raise RuntimeError("synthetic fault")


def test_a_store_that_cannot_say_its_outcome_fails_the_registry_closed() -> None:
    registry = PolicyRegistry(APPOINTMENTS, store=_Opaque())  # type: ignore[arg-type]
    with pytest.raises(RuntimeError):
        registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    assert registry.snapshot() is None


class _DeadlockAtHead(_FaultBeforeWriting):
    """Aborted by the deadlock detector at the head lock, as one of two cross-scope writers is."""

    def execute(self, *args: Any) -> Any:
        if "pg_advisory_xact_lock" in str(args[0]) and self.fault is not None:
            fault, self.fault = self.fault, None
            raise fault
        return self._conn.execute(*args)


def test_a_deadlock_abort_is_a_conflict_and_stores_nothing(writer: Connection) -> None:
    scope = new_scope(writer)
    store = DatabaseRecordStore(
        _DeadlockAtHead(writer, psycopg.errors.DeadlockDetected("deadlock detected")),  # type: ignore[arg-type]
        scope_id=scope, retention_disposition_ref="rd", nested=True,
    )  # fmt: skip
    registry = PolicyRegistry(APPOINTMENTS, store=store)
    registry.record_resource(resource_json("R1"), actor="agent", now=T0)
    with pytest.raises(StoreConflict, match="concurrent write"):
        registry.record_field_policy(
            field_policy_json("FP-D", [ref("R1")], ["F"]), actor="assessor", now=T0
        )
    assert registry.snapshot() is not None
    assert [r.record_type for r in store_in(writer, scope).records()] == ["F1.SourceResource"]


class _MeetAfterFirstLock(_CommitThenLose):
    """Holds its first object's head lock until the other writer holds its own."""

    def __init__(self, conn: Connection, meet: threading.Barrier) -> None:
        super().__init__(conn)
        self.meet = meet
        self.locked = False

    def execute(self, *args: Any) -> Any:
        result = self._conn.execute(*args)
        if "pg_advisory_xact_lock" in str(args[0]) and not self.locked:
            self.locked = True
            self.meet.wait(timeout=30)
        return result

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._conn.transaction():
            yield


def test_two_scopes_writing_two_objects_in_opposite_order_conflict(
    pg_cluster: PgCluster, committed_policy_db: PolicyStoreDb
) -> None:
    """A real deadlock between two scopes' writers: PostgreSQL aborts one, which is a
    ``StoreConflict`` that stored nothing; the other commits (ADR-134 §6)."""
    db = committed_policy_db
    with pg_cluster.role_conn(db.name, db.writer) as setup:
        scopes = (new_scope(setup), new_scope(setup))
        setup.commit()

    def head(object_id: str) -> StoredRecord:
        return StoredRecord(
            "F1.SourceResource", object_id, "1", resource_json(object_id), head=True
        )

    meet = threading.Barrier(2)
    outcomes: dict[str, object] = {}
    with (
        pg_cluster.role_conn(db.name, db.writer) as one,
        pg_cluster.role_conn(db.name, db.writer) as two,
    ):
        stores = {
            name: DatabaseRecordStore(
                _MeetAfterFirstLock(conn, meet),  # type: ignore[arg-type]
                scope_id=scope,
                retention_disposition_ref="rd",
                nested=False,
            )
            for name, conn, scope in (("one", one, scopes[0]), ("two", two, scopes[1]))
        }
        order = {"one": ("RX", "RY"), "two": ("RY", "RX")}

        def write(name: str) -> None:
            try:
                stores[name].persist(PolicyWrite(tuple(head(o) for o in order[name]), T0))
                outcomes[name] = "stored"
            except Exception as error:  # reported below
                outcomes[name] = error

        threads = [threading.Thread(target=write, args=(name,)) for name in order]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        assert not any(t.is_alive() for t in threads)
    conflicts = [o for o in outcomes.values() if isinstance(o, StoreConflict)]
    assert len(conflicts) == 1 and "concurrent write" in str(conflicts[0]), outcomes
    assert sorted(o for o in outcomes.values() if o == "stored") == ["stored"]
    assert not any(s.last_outcome_unknown for s in stores.values())


def test_the_head_moves_only_from_the_version_the_write_expected(writer: Connection) -> None:
    """Review MINOR-1 (M19): a fact-less direct write whose expected head is not the stored one
    is refused by the head compare-and-set, and nothing is stored."""
    store = store_in(writer, new_scope(writer))
    first = StoredRecord("F1.SourceResource", "RH", "1", resource_json("RH"), head=True)
    store.persist(PolicyWrite((first,), T0))
    stale = StoredRecord("F1.SourceResource", "RH", "2", resource_json("RH", "2"), head=True)
    with pytest.raises(StoreConflict, match="the stored current version is '1'"):
        store.persist(PolicyWrite((stale,), T0))
    moved = replace(stale, expected_head="1")
    store.persist(PolicyWrite((moved,), T0))
    assert [(r.version_key, r.current) for r in store.records()] == [("1", False), ("2", True)]
