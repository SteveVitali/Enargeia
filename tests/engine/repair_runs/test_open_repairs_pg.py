"""Repairs that stand committed, on one installation with row security: a step in a transaction of
its own, two workers at once, the pages of a scope, and what every open repair holds back."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import DependencyGraph, StoredLineage
from engine.control import CONTROL_UNAVAILABLE
from engine.repair_runs import (
    GraphImpacts,
    Receipt,
    StoredHolds,
    change_ref,
    containment_record,
    find_repair,
    holds,
    installed,
    list_repairs,
    read_repair,
    repair_history,
    transact,
)
from engine.repair_runs import rows as stored
from tests.support.canonical_commits import ROOT, TENANT, CommitWorld, context
from tests.support.causal_lineage import every_domain
from tests.support.deadlines import time_limit
from tests.support.postgres import PgCluster, RowSecurityDb
from tests.support.repair_runs import (
    BARRIER,
    CONTROL,
    DETECTED,
    EFFECT,
    FREE,
    ROOT_NODE,
    RUN,
    RepairWorld,
    new_plan,
    node_plan,
    the_change,
)
from tests.support.semantic_acceptance import RELATION_ID, STATUS_ID

pytestmark = pytest.mark.pg


@dataclass
class Committed:
    """One database with the accepted journey, and its two jobs claimed; each test rolls back or
    names its own run."""

    cluster: PgCluster
    database: str
    owner: str
    claims: dict[str, Any]

    def open(self, tenant: str | None = TENANT) -> psycopg.Connection[Any]:
        conn = self.cluster.connect(self.database, role=self.owner)
        if tenant is not None:
            conn.execute("SELECT set_config('app.tenant_id', %s, false)", (tenant,))
            conn.commit()
        return conn

    def world(self, conn: Any) -> RepairWorld:
        return RepairWorld(CommitWorld(conn, claims=dict(self.claims)))


@pytest.fixture(scope="module")
def committed(pg_cluster: PgCluster, observed_again: RowSecurityDb) -> Committed:
    owner = observed_again.migrator
    name = pg_cluster.database("repairs", owner=owner, copy_of=observed_again.name)
    found = Committed(pg_cluster, name, owner, {})
    conn = found.open()
    commits = CommitWorld(conn)
    for job, fence in conn.execute(
        "SELECT job_id, fence FROM g2_contract.worker_lease WHERE job_id IN ('job-A','job-B')"
    ).fetchall():
        commits.claims[job] = _Held(int(fence))
    found.claims = commits.claims
    # The shared state may be older than its leases by the time that this file runs.
    commits.x("UPDATE j1_contract.lease_scope SET lease_until = now() + interval '1 day'")
    commits.x("UPDATE g2_contract.worker_lease SET lease_until = now() + interval '1 day'")
    conn.commit()
    conn.close()
    return found


@dataclass(frozen=True)
class _Held:
    fence: int


@pytest.fixture
def world(committed: Committed) -> Iterator[RepairWorld]:
    """In an open transaction, which the writer asks of its caller. Everything that a test writes
    through this one is rolled back."""
    conn = committed.open()
    try:
        conn.execute("SELECT 1")
        yield committed.world(conn)
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture
def conns(committed: Committed) -> Iterator[Any]:
    opened: list[Any] = []

    def one(tenant: str | None = TENANT) -> Any:
        opened.append(committed.open(tenant))
        return opened[-1]

    yield one
    for conn in opened:
        conn.close()


# --- a transaction of its own ----------------------------------------------------------------


def test_two_workers_send_one_step_and_it_is_written_once(committed: Committed, conns: Any) -> None:
    """The first real COMMIT: the deferred key from a run to its last transition is judged."""
    first, second, reader = conns(), conns(), conns()
    begun = committed.world(first)
    run = transact(
        first, lambda: begun.request(new_plan(name="raced"), run="raced", effect="raced-1")
    )
    assert find_repair(reader, context("A"), ROOT, "raced-1") == run
    reader.rollback()
    answers: dict[int, Any] = {}
    step = begun.step(run, "contained", barrier=BARRIER)
    gate = threading.Barrier(2)

    def send(n: int, conn: Any) -> None:
        world = committed.world(conn)
        gate.wait()
        try:
            answers[n] = transact(conn, lambda: world.runs.advance(conn, world.actor(), step))
        except Exception as error:
            answers[n] = error

    threads = [threading.Thread(target=send, args=(n, c)) for n, c in enumerate((first, second))]
    with time_limit(60):
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    assert sorted(a.replayed for a in answers.values()) == [False, True], answers
    assert {a.revision for a in answers.values()} == {1}
    count = "SELECT count(*) FROM engine_p2.repair_transition WHERE run_id = 'raced'"
    assert reader.execute(count).fetchone() == (2,)


def test_a_run_without_its_transition_is_no_commit(committed: Committed, conns: Any) -> None:
    conn = conns()
    world = committed.world(conn)

    def half() -> None:
        world.request(run="half", effect="half-1")
        world.commits.x("UPDATE engine_p2.repair_run SET state_revision = 9,"
                        " last_transition_revision = 9 WHERE run_id = 'half'")  # fmt: skip

    with pytest.raises(CommitRefusal) as caught:
        transact(conn, half)
    assert caught.value.code == "commit_refused"
    assert find_repair(conn, context("A"), ROOT, "half-1") is None


def test_work_that_swallowed_an_error_is_never_told_as_done(
    committed: Committed, conns: Any
) -> None:
    """COMMIT of an aborted transaction answers ROLLBACK and raises nothing."""
    conn = conns()
    world = committed.world(conn)

    def swallowed() -> None:
        world.request(run="lost", effect="lost-1")
        with contextlib.suppress(psycopg.Error):
            conn.execute("SELECT 1/0")

    def ended() -> None:
        world.request(run="lost", effect="lost-1")
        conn.rollback()

    for work in (swallowed, ended):
        with pytest.raises(CommitRefusal) as caught:
            transact(conn, work)
        assert caught.value.code == "transaction_left"
        assert find_repair(conn, context("A"), ROOT, "lost-1") is None
        conn.rollback()


# --- two connections --------------------------------------------------------------------------


def in_thread(work: Callable[[], Any]) -> tuple[threading.Thread, dict[str, Any]]:
    """``work`` on a thread of its own, and where its answer or its error will be."""
    found: dict[str, Any] = {}

    def send() -> None:
        try:
            found["is"] = work()
        except Exception as error:
            found["is"] = error

    thread = threading.Thread(target=send)
    thread.start()
    return thread, found


def wait_for_a_lock(conn: Any, waiter: Any) -> None:
    """Until another backend blocks the one of ``waiter``."""
    asked = "SELECT cardinality(pg_blocking_pids(%s)) > 0"
    while conn.execute(asked, (waiter.info.backend_pid,)).fetchone() != (True,):
        conn.rollback()
        time.sleep(0.02)
    conn.rollback()


def test_two_runs_at_once_do_not_name_one_change(committed: Committed, conns: Any) -> None:
    first, second, reader = conns(), conns(), conns()
    one, two = committed.world(first), committed.world(second)
    staged = {}
    for name in ("twin-1", "twin-2"):
        plan = new_plan(node_plan("source_correction", complete=True), name=name)

        def stage(name: str = name, plan: Any = plan) -> Any:
            run = one.request(plan, run=name, effect=name)
            return one.go(run, "contained", "planning", "planned", "staging")

        staged[name] = transact(first, stage)
    change = change_ref("twins", "7" * 64)
    with time_limit(60):
        first.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
        one.go(staged["twin-1"], "ready", change=change)
        thread, answer = in_thread(
            lambda: transact(second, lambda: two.go(staged["twin-2"], "ready", change=change))
        )
        wait_for_a_lock(reader, second)
        first.commit()
        thread.join()
    assert isinstance(answer["is"], CommitRefusal), answer
    assert answer["is"].code == "change_is_anothers"


def settled_run(committed: Committed, conn: Any, name: str) -> tuple[RepairWorld, Any]:
    """A committed repair by control whose work is all done."""
    world = committed.world(conn)
    world.fixture.control = replace(world.fixture.control, effect_key=name)

    def all_of_it() -> Any:
        run = world.request(new_plan(node_plan(complete=True), name=name), run=name, effect=name)
        run = world.go(world.ready(run), "propagating", receipt=Receipt("control_only", CONTROL))
        world.settle(run)
        return run

    return world, transact(conn, all_of_it)


def test_an_action_opened_again_is_not_missed_by_a_completion(
    committed: Committed, conns: Any
) -> None:
    """The completion waits for the run's row with a snapshot from before the change."""
    first, second, reader = conns(), conns(), conns()
    one, run = settled_run(committed, first, "reopened")
    two = committed.world(second)
    two.fixture.control = one.fixture.control
    done = one.actions("reopened")["P02"]
    first.rollback()
    again = dict(done) | {"state": "failed", "completed_at": None, "next_action": "erase again"}
    with time_limit(60):
        first.execute("BEGIN")  # READ COMMITTED, as a caller's own transaction may be
        one.act(run, done, again)
        thread, answer = in_thread(lambda: transact(second, lambda: two.go(run, "completed")))
        wait_for_a_lock(reader, second)
        first.commit()
        thread.join()
    assert isinstance(answer["is"], CommitRefusal), answer
    assert answer["is"].code == "obligations_open"


def test_nothing_is_accepted_between_the_impact_and_the_commit(
    committed: Committed, conns: Any
) -> None:
    """An acceptance moves the rows of its scopes, and a completion keeps them all until its own
    COMMIT. One that committed after the completion's snapshot makes it start again."""
    first, second = conns(), conns()
    one, run = settled_run(committed, first, "kept-scopes")
    first.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
    one.go(run, "completed")
    for scope in ("A", "B"):
        with pytest.raises(psycopg.errors.LockNotAvailable):
            second.execute("SELECT 1 FROM g2_contract.control_scope WHERE scope_id = %s"
                           " FOR UPDATE NOWAIT", (scope,))  # fmt: skip
        second.rollback()
    first.rollback()
    first.execute("BEGIN ISOLATION LEVEL SERIALIZABLE")
    first.execute("SELECT 1 FROM g2_contract.control_scope")
    # The other scope's row is written, as by an acceptance, once the snapshot is taken.
    second.execute("UPDATE g2_contract.control_scope SET review_at = review_at"
                   " WHERE scope_id = 'B'")  # fmt: skip
    second.commit()
    with pytest.raises(psycopg.errors.SerializationFailure):
        one.go(run, "completed")
    first.rollback()


# --- reading ---------------------------------------------------------------------------------


def test_the_pages_of_a_scope_are_its_own_runs(world: RepairWorld) -> None:
    for name in ("list-c", "list-a", "list-B"):
        world.request(new_plan(name=name), run=name, effect=name)
    context_a = context("A")

    def names(after: str | None, limit: int) -> tuple[list[str], bool]:
        found, more = list_repairs(world.conn, context_a, after, limit)
        return [r.run_id for r in found], more

    assert names("list", 2) == (["list-B", "list-a"], True)  # by bytes, whatever the collation
    assert names("list-a", 2)[0][0] == "list-c"
    assert list_repairs(world.conn, context("B")) == ([], False)
    world.commits.x("SELECT set_config('app.tenant_id', 't2', true)")
    assert list_repairs(world.conn, context("A", "t2")) == ([], False)


def test_the_context_says_whose_a_run_is_and_no_setting_does(world: RepairWorld) -> None:
    """Neither the repair tables nor the job have row security: the statements ask by themselves,
    so another tenant's caller finds nothing even on a session of this one."""
    run = world.request()
    step = world.step(run, "contained", barrier=BARRIER)
    theirs = replace(world.actor(), context=context("A", "t2"))
    for setting in (TENANT, "t2", ""):
        world.commits.x("SELECT set_config('app.tenant_id', %s, true)", setting)
        assert find_repair(world.conn, context("A", "t2"), ROOT, EFFECT) is None
        assert StoredHolds().held(world.conn, "t2").plans == ()
        for work in (
            lambda: read_repair(world.conn, context("A", "t2"), RUN),
            lambda: world.runs.advance(world.conn, theirs, step),
        ):
            with pytest.raises(CommitRefusal):
                work()


def test_a_reader_needs_current_control_at_the_stored_epoch(world: RepairWorld) -> None:
    world.request()
    good = context("A")
    for reader, code in (
        (replace(good, policy_epoch=good.policy_epoch + 1), "policy_epoch_changed"),
        (replace(good, control=CONTROL_UNAVAILABLE), "control_unavailable"),
    ):
        for read in (
            lambda c: read_repair(world.conn, c, RUN),
            lambda c: find_repair(world.conn, c, ROOT, EFFECT),
            lambda c: list_repairs(world.conn, c),
            lambda c: repair_history(world.conn, c, RUN),
        ):
            with pytest.raises(CommitRefusal) as caught:
                read(reader)
            assert caught.value.code == code


# --- what is held ----------------------------------------------------------------------------


def test_every_open_repair_holds_until_it_is_over(world: RepairWorld) -> None:
    def held(tenant: str = TENANT) -> Any:
        return StoredHolds().held(world.conn, tenant)

    others = held().plans  # what other cases of this file committed
    before = len(others)
    clear = node_plan("source_correction", known=(ROOT_NODE, FREE), complete=True)
    run = world.request(new_plan(clear, name="part"), run="part", effect="part-1")
    assert len(held().plans) == before + 1  # from the request, before any barrier
    assert held().blocks(ROOT_NODE)
    assert not any(p.blocks(FREE) for p in held().plans if p not in others)
    assert held("t2").plans == ()
    run = world.go(run, "contained", "failed")
    assert len(held().plans) == before + 1  # an interruption lets nothing go
    addition = node_plan("historical_addition")
    world.request(new_plan(addition, name="add"), run="add", effect="add-1")
    assert len(held().plans) == before + 1  # nothing accepted changed, so nothing is held
    other = world.another_job()
    over = world.request(new_plan(clear, name="heir"), run="heir", effect="h", actor=other)
    over = world.go(over, "contained", actor=other)
    assert over.state == "contained" and len(held().plans) == before + 2
    world.go(run, "cancelled", replacement="heir")
    assert len(held().plans) == before + 1


def test_a_completed_repair_holds_nothing(world: RepairWorld) -> None:
    before = len(StoredHolds().held(world.conn, TENANT).plans)
    run = world.propagating()
    world.settle(run)
    assert len(StoredHolds().held(world.conn, TENANT).plans) == before + 1
    world.go(run, "completed")
    assert len(StoredHolds().held(world.conn, TENANT).plans) == before


def test_more_open_repairs_than_can_be_read_hold_everything(
    world: RepairWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear = node_plan("source_correction", known=(ROOT_NODE, FREE), complete=True)
    world.request(new_plan(clear, name="part"), run="part", effect="part-1")
    monkeypatch.setattr(holds, "HOLDS_MAX", 0)
    found = StoredHolds().held(world.conn, TENANT)
    assert found.whole and found.blocks(FREE)


@pytest.mark.parametrize(
    "damage",
    [
        "UPDATE engine_p2.artifact_version SET body = body || '{\"clear\": []}'"
        " WHERE kind = 'RepairContainment'",
        "UPDATE engine_p2.artifact_version SET digest = repeat('0', 64)"
        " WHERE kind = 'RepairContainment'",
        "UPDATE engine_p2.artifact_version SET body = body - 'affected_scope_ref'"
        " WHERE kind = 'RepairPlan'",
        "UPDATE engine_p2.repair_run SET state = 'cancelled' WHERE run_id = 'part'",
    ],
)
def test_a_containment_that_cannot_be_believed_is_no_answer(
    world: RepairWorld, damage: str
) -> None:
    clear = node_plan("source_correction", known=(ROOT_NODE, FREE), complete=True)
    world.request(new_plan(clear, name="part"), run="part", effect="part-1")
    world.commits.x(damage)
    with pytest.raises(ValueError, match="differs from its"):
        StoredHolds().held(world.conn, TENANT)


# --- the impact ------------------------------------------------------------------------------


def test_the_impact_is_read_again_at_the_plans_own_base(world: RepairWorld) -> None:
    status, relation = (("AssertionVersion", i.assertion_id, i.version)
                        for i in (STATUS_ID, RELATION_ID))  # fmt: skip
    activation = ("ActivationBinding", "activation-1", "1")
    last = {s: h.last for s, h in StoredLineage().scopes(world.conn, TENANT, None).items()}

    def asked(root: Any, *known: Any, domains: Any = None) -> bool | None:
        plan = node_plan("source_correction", held=(root,), known=(root, *known), base=last)
        record = containment_record(plan, [root], detected_at=DETECTED)
        graph = DependencyGraph(StoredLineage(), domains=domains or {})
        return GraphImpacts(graph).complete(
            world.conn, TENANT, {}, installed({"artifact": {}} | record)
        )

    assert asked(activation) is False  # no consumer domain is connected, as in this build
    assert asked(activation, domains=every_domain()) is True
    assert asked(activation, status, relation, domains=every_domain()) is False  # they rest on it
    # At the last commits: the same nodes, each with the scope it was accepted in.
    plan = node_plan("source_correction", held=(activation,), known=(activation,), base={"A": 1})
    record = containment_record(plan, [activation], detected_at=DETECTED)
    graph = DependencyGraph(StoredLineage(), domains=every_domain())
    now = GraphImpacts(graph).now(world.conn, TENANT, installed({"artifact": {}} | record))
    scopes = dict(world.conn.execute(
        "SELECT assertion_id, scope_id FROM engine_p2.assertion_version").fetchall())  # fmt: skip
    assert now is not None and now.complete
    assert {(n, scopes[n[1]]) for n in (status, relation)} <= now.reached


def test_what_a_group_accepted_under_an_unversioned_root_is_read_from_its_own_rows(
    world: RepairWorld,
) -> None:
    """A correction stands under the same identity as what it corrects, so its impact reaches it."""
    status, relation = (("AssertionVersion", i.assertion_id, i.version)
                        for i in (STATUS_ID, RELATION_ID))  # fmt: skip
    row = world.conn.execute("SELECT group_id FROM engine_p2.commit_group WHERE effect_key = %s",
                             (the_change().id,)).fetchone()  # fmt: skip
    own = stored.group_nodes(world.conn, row[0])
    assert {status, relation} <= own
    artifacts = world.conn.execute(
        "SELECT kind, artifact_id, version FROM engine_p2.accepted_artifact a"
        " JOIN engine_p2.commit_group_member m ON (m.scope_id, m.knowledge_sequence)"
        " = (a.scope_id, a.knowledge_sequence) WHERE m.group_id = %s", row).fetchall()  # fmt: skip
    assert own == {status, relation} | set(artifacts)
    assert stored.group_nodes(world.conn, "another") == frozenset()
    graph = DependencyGraph(StoredLineage(), domains=every_domain())
    edges = graph.graph(world.conn, TENANT, []).edges
    root = min(e.parent for e in edges if e.child == status and not e.parent[2])
    plan = node_plan("identity_change", held=(root,), known=(root,))
    record = containment_record(plan, [root], detected_at=DETECTED)
    now = GraphImpacts(graph).now(world.conn, TENANT, installed({"artifact": {}} | record))
    assert now is not None
    reached = {node for node, _ in now.reached if node[0] == "AssertionVersion"}
    assert status in reached and reached <= own


def test_a_change_that_the_journey_accepted_is_no_repairs(world: RepairWorld) -> None:
    """The rows are those of the kernel's own acceptance here, not of a stand-in."""
    plan = new_plan(node_plan("source_correction", complete=True), name="late")
    run = world.request(plan, run="late", effect="late-1")
    run = world.go(run, "contained", "planning", "planned", "staging")
    # This state's journey accepted the same key with a content of its own.
    row = world.conn.execute(
        "SELECT fingerprint FROM engine_p2.commit_group WHERE effect_key = %s", (the_change().id,)
    ).fetchone()
    accepted = change_ref(the_change().id, str(row[0]))
    assert stored.key_accepted(world.conn, ROOT, accepted.id)
    assert stored.accepted_changes(world.conn, ROOT, [accepted.to_json()])
    another = change_ref(accepted.id, "7" * 64)
    assert not stored.accepted_changes(world.conn, ROOT, [another.to_json()])
    for change in (accepted, another):
        with pytest.raises(CommitRefusal) as caught:
            world.go(run, "ready", change=change)
        assert caught.value.code == "change_already_accepted"
    own = change_ref("late-change", "7" * 64)
    world.go(run, "ready", change=own)
    assert stored.named_changes(world.conn, "late") == [own.to_json()]
    assert stored.named_elsewhere(world.conn, ROOT, "somebody", own)
    assert not stored.named_elsewhere(world.conn, ROOT, "late", own)
