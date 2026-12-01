"""The G5 mutation protocol on real committed transactions (AC1, AC2, G5-OPS-03/04).

T1 commits the denial before any external write; unknown outcomes stay denied and are resumed
only inside the same pinned session and live context; T3 needs a fresh direct ready head of that
context and sets the *intended* availability; a repeat writes nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest

from engine.current_control import ControlRefusal, HeadKey, Mutation
from tests.support.current_control import Connection, ControlWorld, row, scope_state
from tests.support.postgres import PgCluster

pytestmark = pytest.mark.pg


def _mutation(world: ControlWorld, conn: Connection, **kw: object) -> Mutation:
    scope = world.scopes[0]
    context = world.context(scope, **kw)  # type: ignore[arg-type]
    return Mutation(world.session(conn, scope), world.controller(), context, world.claim)


def test_unblock_runs_every_phase_and_sets_the_intended_state(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    assert m.prepare() == "DB_prepare_denied"
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "DB_prepare_denied")
    assert m.write_pending() == "witness_pending"
    assert w.witness.head(m.key)[1].phase == "pending"
    assert m.apply() == "DB_applied_denied"
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "DB_applied_denied")
    assert m.write_ready() == "ready_unknown" and m.ready_etag is not None
    assert m.finalize() == "completed"
    assert scope_state(control_conn, scope) == (True, False, 1, 1, None)
    head = w.witness.head(m.key)[1]
    assert head == m.context.head("ready", m.pending_nonce)  # type: ignore[arg-type]
    assert row(control_conn, "SELECT control_basis_ref FROM g2_contract.control_scope"
               " WHERE scope_id=%s", scope) == head.snapshot_ref  # fmt: skip


def test_restrict_completes_denied_and_preserves_the_semantic_barrier(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    scope = control_world.scopes[0]
    control_conn.execute(
        b"UPDATE g2_contract.control_scope SET barrier_installed=true WHERE scope_id=%s", (scope,)
    )
    control_conn.commit()
    m = _mutation(control_world, control_conn, operation="restrict", available=False)
    assert m.run() == "completed"
    assert scope_state(control_conn, scope)[:2] == (False, False)
    assert row(control_conn, "SELECT barrier_installed FROM g2_contract.control_scope"
               " WHERE scope_id=%s", scope) is True  # fmt: skip


def test_denial_and_intent_are_committed_before_the_first_external_write(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    seen: list[tuple[object, ...]] = []
    writer = w.witness.writer()

    class Observing:
        def compare_and_set(self, key: HeadKey, expected: str, envelope: object) -> object:
            seen.append(scope_state(other_conn, scope))  # another session sees committed state
            return writer.compare_and_set(key, expected, envelope)  # type: ignore[arg-type]

    m = Mutation(w.session(control_conn, scope), w.controller(writer=Observing()),
                 w.context(scope), w.claim)  # fmt: skip
    assert m.run() == "completed"
    assert seen[0] == (False, True, 1, 0, "pending_unknown")
    assert seen[1] == (False, True, 1, 0, "ready_unknown")


def test_lost_pending_answer_stays_denied_and_resumes_in_the_same_session(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    w.witness.lose_next()
    m = _mutation(w, control_conn)
    assert m.run() == "pending_unknown"
    assert scope_state(other_conn, scope) == (False, True, 1, 0, "pending_unknown")
    assert m.run() == "completed"  # the direct head shows our pending write: continue
    assert scope_state(other_conn, scope) == (True, False, 1, 1, None)  # counted once


@pytest.mark.parametrize("land_first", [True, False])
def test_late_pending_write_never_counts_twice_or_reopens(
    control_world: ControlWorld, control_conn: Connection, land_first: bool
) -> None:
    """G5-OPS-03: the write times out, a read shows the old head, then the original lands."""
    w, scope = control_world, control_world.scopes[0]
    w.witness.delay_next()
    m = _mutation(w, control_conn)
    assert m.run() == "pending_unknown"
    assert w.witness.head(m.key)[1].phase == "ready"  # a negative read proves nothing
    if land_first:
        w.witness.land_delayed()
    assert m.run() == "completed"
    w.witness.land_delayed()  # a late copy of the pending write is fenced by its stale ETag
    assert w.witness.head(m.key)[1].phase == "ready"
    assert scope_state(control_conn, scope) == (True, False, 1, 1, None)


def test_dropped_write_is_retried_with_the_same_identity(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w = control_world
    w.witness.drop_next()
    m = _mutation(w, control_conn)
    assert m.run() == "pending_unknown"
    nonce = m.pending_nonce
    assert m.run() == "completed" and m.pending_nonce == nonce
    assert [e.mutation_nonce for _, _, e in w.witness.writes] == [nonce, nonce]


def test_a_foreign_head_write_is_a_conflict_and_stays_denied(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare()
    _, head = w.witness.head(m.key)
    w.witness.put(replace(head, mutation_nonce="someone-else"))  # a new ETag: our CAS gets 412
    assert m.write_pending() == "conflict"
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "pending_unknown")


class _AckLoss:
    """Commit the n-th protocol transaction, then lose its acknowledgement."""

    def __init__(self, session: object, n: int) -> None:
        self.session, self.n = session, n
        self.inner = session.transaction  # type: ignore[attr-defined]

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        with self.inner() as conn:
            yield conn
        self.n -= 1
        if self.n == 0:
            raise ConnectionError("commit acknowledgement lost")


@pytest.mark.parametrize(("phase", "nth"), [("DB_apply_unknown", 4), ("DB_finalize", 6)])
def test_lost_commit_acknowledgement_is_resolved_from_the_same_intent(
    control_world: ControlWorld, control_conn: Connection, phase: str, nth: int
) -> None:
    """G5-OPS-04: T2/T3 committed but the answer was lost; resume reads the durable phase."""
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    loss = _AckLoss(m.session, nth)
    m.session.transaction = loss.transaction  # type: ignore[method-assign]
    assert m.run() == phase
    m.session.transaction = loss.inner  # type: ignore[method-assign]
    assert m.run() == "completed"
    assert scope_state(control_conn, scope) == (True, False, 1, 1, None)


@pytest.mark.parametrize("nth", [2, 3, 5])
def test_lost_phase_mark_acknowledgement_is_read_back(
    control_world: ControlWorld, control_conn: Connection, nth: int
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    loss = _AckLoss(m.session, nth)
    m.session.transaction = loss.transaction  # type: ignore[method-assign]
    assert m.run() == "completed"  # the mark committed: read back, then continue
    assert scope_state(control_conn, scope) == (True, False, 1, 1, None)


def test_lost_ready_answer_stays_denied_until_resumed(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare(), m.write_pending(), m.apply()
    w.witness.lose_next()
    assert m.write_ready() == "ready_unknown" and m.ready_etag is None
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "ready_unknown")
    assert m.run() == "completed"
    assert scope_state(control_conn, scope) == (True, False, 1, 1, None)


def test_finalize_needs_the_fresh_direct_ready_head_of_this_context(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare(), m.write_pending(), m.apply(), m.write_ready()
    etag, head = w.witness.head(m.key)
    w.witness.heads[m.key] = ("forged-etag", head)  # same body, another write: not our head
    with pytest.raises(ControlRefusal, match="witness_not_ready"):
        m.finalize()
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "ready_unknown")
    w.witness.heads[m.key] = (etag, head)
    w.witness.read_age = w.witness.read_age.__class__(seconds=3)  # a stale read
    with pytest.raises(ControlRefusal, match="witness_unavailable"):
        m.finalize()


def test_repeated_finalization_rechecks_and_writes_nothing(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    assert m.run() == "completed"
    writes, state = len(w.witness.writes), scope_state(control_conn, scope)
    assert m.finalize() == "completed"
    assert (len(w.witness.writes), scope_state(control_conn, scope)) == (writes, state)
    w.authority.answer = False  # a revoked actor gets no completed shortcut
    with pytest.raises(ControlRefusal, match="authority_not_current"):
        m.finalize()


@pytest.mark.parametrize("answer", [False, "yes", None, TimeoutError("authority timed out")])
def test_authority_must_answer_exactly_true_at_every_step(
    control_world: ControlWorld, control_conn: Connection, answer: object
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare()
    w.authority.answer = answer
    with pytest.raises(ControlRefusal, match="authority_not_current"):
        m.write_pending()
    assert w.witness.writes == []
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "DB_prepare_denied")


def test_expired_context_and_changed_snapshot_cannot_continue(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn, valid_for=__import__("datetime").timedelta(seconds=30))
    m.prepare(), m.write_pending()
    w.clock.advance(60)
    with pytest.raises(ControlRefusal, match="snapshot_expired"):
        m.apply()
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "witness_pending")
    m.context = replace(m.context, snapshot=b"another snapshot")
    with pytest.raises(ControlRefusal, match="snapshot_digest_mismatch"):
        m.apply()


def test_t1_refuses_conflicts_and_open_intents_before_writing(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    first = _mutation(w, control_conn, mutation_id="m-same", nonce="n-same")
    first.prepare()
    first.session.close()
    second = _mutation(w, control_conn, mutation_id="m-same", nonce="n-same")
    with pytest.raises(ControlRefusal, match="already_prepared"):
        second.prepare()
    second.session.close()
    third = _mutation(w, control_conn, mutation_id="m-same", nonce="n-same", available=False)
    with pytest.raises(ControlRefusal, match="fingerprint_conflict"):
        third.prepare()
    third.session.close()
    other = _mutation(w, control_conn)
    with pytest.raises(ControlRefusal, match="open_intent"):
        other.prepare()
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "DB_prepare_denied")


@pytest.mark.parametrize("ledger", ["ledger-absent", "ledger-of-another-scope"])
def test_t1_requires_the_original_root_budget(
    control_world: ControlWorld, control_conn: Connection, ledger: str
) -> None:
    w, scope = control_world, control_world.scopes[0]
    if ledger == "ledger-of-another-scope":
        ledger = "ledger-job-s1"
        from engine.execution import register_job
        from tests.support.current_control import RECORDS
        from tests.support.execution import context, plan

        control_conn.execute(b"UPDATE g2_contract.control_scope SET control_available=true,"
                             b" barrier_installed=false WHERE scope_id='s1'")  # fmt: skip
        register_job(control_conn, plan(f"job-s1-{w.uid}", ledger_id=ledger + w.uid,
                                        lease_key=w.uid), RECORDS, context())  # fmt: skip
        control_conn.commit()
        ledger += w.uid
    m = _mutation(w, control_conn, ledger=ledger)
    with pytest.raises(ControlRefusal, match=r"budget_root_absent|budget_root_scope"):
        m.prepare()
    assert scope_state(control_conn, scope) == (False, False, 0, 0, None)


def test_exhausted_root_budget_mid_protocol_stays_denied(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare()
    import json

    from engine.execution.vocabulary import BUDGET_DIMENSIONS

    limits = row(control_conn, "SELECT d.body FROM j1_contract.root_budget r JOIN"
                 " j1_contract.document d ON d.document_id = r.approved_limits_id"
                 " WHERE r.ledger_id=%s", w.ledger)  # fmt: skip
    left = {**{n: limits[n] for n in BUDGET_DIMENSIONS},
            "cash_minor_units": limits["cash_minor_units"]}  # fmt: skip
    left["attempts"] -= 1  # the controller's own claim still reserves its one attempt
    spent = json.dumps(left)
    control_conn.execute(  # another consumer of the same root spent everything left
        b"UPDATE j1_contract.root_budget SET cumulative_spent=%s::jsonb WHERE ledger_id=%s",
        (spent, w.ledger),
    )
    control_conn.commit()
    with pytest.raises(ControlRefusal, match="budget_exhausted"):
        m.write_pending()
    assert w.witness.writes == []
    assert scope_state(control_conn, scope) == (False, True, 1, 0, "DB_prepare_denied")


def test_a_lost_session_ends_authority_and_keeps_the_denial(
    control_world: ControlWorld,
    control_conn: Connection,
    other_conn: Connection,
    pg_cluster: PgCluster,
) -> None:
    w, scope = control_world, control_world.scopes[0]
    m = _mutation(w, control_conn)
    m.prepare(), m.write_pending()
    pid = row(control_conn, "SELECT pg_backend_pid()")
    pg_cluster.admin_execute("SELECT pg_terminate_backend(%s)", [pid])
    with pytest.raises(ControlRefusal, match="session_lost"):
        m.apply()
    assert scope_state(other_conn, scope) == (False, True, 1, 0, "witness_pending")
