"""Abandoned intents, the recovery fence, the intent frontier and the selective/reset decision
(AC3, G5-OPS-02/05/16)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pytest

from engine.current_control import (
    ControlRefusal,
    ControlSession,
    HeadKey,
    Mutation,
    RecoveryRegistry,
    capture_frontier,
    database_identity,
    fence_abandoned,
    global_deny,
    selective_recovery,
)
from tests.support.current_control import INCARNATION, Connection, ControlWorld, scope_state
from tests.support.postgres import RowSecurityDb

pytestmark = pytest.mark.pg


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test: a database holds exactly one deployment's scope inventory."""
    return control_db_factory()


@pytest.fixture
def two_scopes(control_conn: Connection) -> ControlWorld:
    world = ControlWorld(control_conn, "a", "b")
    for scope in ("s1", "ops"):  # the rest of this deployment's registered inventory
        control_conn.execute(
            b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, 'n0', %s, %s, false,"
            b" 0, 0)", (scope, world.deployment, INCARNATION, "a" * 64, "b" * 64))  # fmt: skip
    control_conn.commit()
    return world


def _abandon(world: ControlWorld, conn: Connection, scope: str) -> Mutation:
    """A mutation that wrote its pending head and then lost its session and context."""
    m = Mutation(world.session(conn, scope), world.controller(), world.context(scope), world.claim)
    m.prepare(), m.write_pending()
    m.session.close()
    return m


def test_a_new_lock_owner_fences_an_abandoned_intent_and_late_writes_cannot_reopen(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    w, scope = two_scopes, two_scopes.scopes[0]
    old = _abandon(w, control_conn, scope)
    session = w.session(control_conn, scope)
    with pytest.raises(ControlRefusal, match="open_intent"):
        Mutation(session, w.controller(), w.context(scope), w.claim).prepare()
    assert fence_abandoned(session, w.controller(), scope) == "blocked"
    assert scope_state(control_conn, scope) == (False, True, 1, 0, None)  # fenced, not settled
    key = HeadKey(w.deployment, scope)
    assert w.witness.head(key)[1].phase == "blocked"
    late = w.witness.writer().compare_and_set(  # the old controller's ready write
        key, old.pending_etag or "", old.context.head("ready", old.pending_nonce or "")
    )
    assert late.state == "precondition_failed"
    assert fence_abandoned(session, w.controller(), scope) == "none"
    # Readmission is a new mutation with current authority from the blocked head.
    assert Mutation(session, w.controller(), w.context(scope), w.claim).run() == "completed"


def test_fencing_retries_a_412_and_leaves_unknown_open(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    w, scope = two_scopes, two_scopes.scopes[0]
    _abandon(w, control_conn, scope)
    session = w.session(control_conn, scope)
    w.witness.drop_next()
    assert fence_abandoned(session, w.controller(), scope) == "unknown"
    assert scope_state(control_conn, scope)[4] == "witness_pending"  # still open, denied
    assert fence_abandoned(session, w.controller(), scope) == "blocked"


def _registry(world: ControlWorld, conn: Connection, scopes: frozenset[str]) -> RecoveryRegistry:
    identity = database_identity(conn)
    conn.rollback()
    return RecoveryRegistry(identity, "tls://original", INCARNATION, scopes, "binding:fixture")


def _inventory(conn: Connection) -> frozenset[str]:
    found = conn.execute(b"SELECT scope_id FROM g2_contract.control_scope").fetchall()
    conn.rollback()
    return frozenset(r[0] for r in found)


def test_selective_recovery_needs_a_complete_settled_frontier_from_the_held_original(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    w = two_scopes
    a, b = w.scopes
    _abandon(w, control_conn, a)
    recovery = ControlSession(control_conn, w.deployment, exclusive=True).open()
    controller = w.controller()
    fence = global_deny(recovery, controller)
    assert fence is not None
    registry = _registry(w, control_conn, _inventory(control_conn))

    frontier = capture_frontier(recovery, controller, registry, fence_nonce=fence,
                                request_nonce="req-1")  # fmt: skip
    decision = selective_recovery(frontier, registry, fence_nonce=fence, request_nonce="req-1",
                                  now=w.clock(), session=recovery)  # fmt: skip
    assert decision.mode == "reset_only"
    assert set(decision.reasons) == {"unsettled_prepare", "open_intents"}

    for scope in sorted(registry.scope_ids & set(w.scopes)):  # sorted, on the held session
        fence_abandoned(recovery, controller, scope)
    frontier = capture_frontier(recovery, controller, registry, fence_nonce=fence,
                                request_nonce="req-2")  # fmt: skip
    fenced = selective_recovery(frontier, registry, fence_nonce=fence, request_nonce="req-2",
                                now=w.clock(), session=recovery)  # fmt: skip
    # The fenced intent's context was lost: never settled, so recovery stays reset-only.
    assert (fenced.mode, fenced.reasons) == ("reset_only", ("unsettled_prepare",))
    assert b in frontier.scope_ids
    recovery.close()


def test_a_settled_frontier_from_the_held_original_allows_selective_recovery(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    w = two_scopes
    a, b = w.scopes
    done = Mutation(w.session(control_conn, a), w.controller(), w.context(a), w.claim)
    assert done.run() == "completed"
    done.session.close()
    recovery = ControlSession(control_conn, w.deployment, exclusive=True).open()
    controller = w.controller()
    fence = global_deny(recovery, controller)
    assert fence is not None
    registry = _registry(w, control_conn, _inventory(control_conn))
    frontier = capture_frontier(recovery, controller, registry, fence_nonce=fence,
                                request_nonce="req-2")  # fmt: skip
    ok = selective_recovery(frontier, registry, fence_nonce=fence, request_nonce="req-2",
                            now=w.clock(), session=recovery)  # fmt: skip
    assert ok.mode == "selective", ok.reasons
    assert b in frontier.scope_ids

    checks = {
        "frontier_stale": dict(now=w.clock() + __import__("datetime").timedelta(seconds=3)),
        "fence_nonce_mismatch": dict(fence_nonce="another-fence"),
        "request_nonce_mismatch": dict(request_nonce="req-other"),
    }
    for reason, change in checks.items():
        args = dict(fence_nonce=fence, request_nonce="req-2", now=w.clock(), session=recovery)
        args.update(change)
        assert selective_recovery(frontier, registry, **args).reasons == (reason,)  # type: ignore[arg-type]
    smaller = replace(registry, scope_ids=registry.scope_ids - {b})
    assert "scope_inventory_mismatch" in selective_recovery(
        frontier, smaller, fence_nonce=fence, request_nonce="req-2", now=w.clock(),
        session=recovery).reasons  # fmt: skip
    assert selective_recovery(None, registry, fence_nonce=fence, request_nonce="req-2",
                              now=w.clock(), session=recovery).mode == "reset_only"  # fmt: skip
    recovery.close()
    assert "original_session_lost" in selective_recovery(
        frontier, registry, fence_nonce=fence, request_nonce="req-2", now=w.clock(),
        session=recovery).reasons  # fmt: skip
    again = ControlSession(control_conn, w.deployment, exclusive=True).open()  # reacquired
    assert "original_session_lost" in selective_recovery(  # the old frontier is not this one's
        frontier, registry, fence_nonce=fence, request_nonce="req-2", now=w.clock(),
        session=again).reasons  # fmt: skip
    again.close()


def test_the_frontier_is_never_read_from_another_database_or_without_the_fence(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    w = two_scopes
    recovery = ControlSession(control_conn, w.deployment, exclusive=True).open()
    controller = w.controller()
    registry = _registry(w, control_conn, _inventory(control_conn))
    with pytest.raises(ControlRefusal, match="fence_not_current"):
        capture_frontier(recovery, controller, registry, fence_nonce="none", request_nonce="r")
    fence = global_deny(recovery, controller)
    assert fence is not None
    candidate = replace(registry, provider_database_id="candidate:1")
    with pytest.raises(ControlRefusal, match="not_original_primary"):
        capture_frontier(recovery, controller, candidate, fence_nonce=fence, request_nonce="r")
    recovery.close()


@pytest.mark.parametrize("exclusive", [False, True])
def test_another_deployments_session_cannot_fence_a_live_intent(
    two_scopes: ControlWorld, control_conn: Connection, other_conn: Connection, exclusive: bool
) -> None:
    """A session of another deployment takes other lock keys, so it does not serialize with this
    scope's mutator: it is refused (``foreign_deployment``) and the live intent is untouched."""
    w, scope = two_scopes, two_scopes.scopes[0]
    live = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
    live.prepare()
    foreign = (ControlSession(other_conn, "dep-other", exclusive=True) if exclusive
               else ControlSession(other_conn, "dep-other", scope_id=scope)).open()  # fmt: skip
    writes = len(w.witness.writes)
    with pytest.raises(ControlRefusal, match="foreign_deployment"):
        fence_abandoned(foreign, w.controller(), scope)
    foreign.close()
    assert len(w.witness.writes) == writes
    assert scope_state(control_conn, scope)[4] == "DB_prepare_denied"
    assert live.run() == "completed"  # the live mutation still owns its intent


@pytest.mark.parametrize(
    ("winners", "outcome", "attempts"), [(2, "blocked", 3), (3, "conflict", 3)]
)
def test_fencing_retries_an_earlier_winner_a_bounded_number_of_times(
    two_scopes: ControlWorld, control_conn: Connection, winners: int, outcome: str, attempts: int
) -> None:
    """Each 412 rereads the latest head and retries; ``FENCE_ATTEMPTS`` (3) bound the retries."""
    from engine.current_control import FENCE_ATTEMPTS

    assert FENCE_ATTEMPTS == 3
    w, scope = two_scopes, two_scopes.scopes[0]
    _abandon(w, control_conn, scope)
    writer, tried = w.witness.writer(), []

    class EarlierWinner:
        def compare_and_set(self, key: HeadKey, expected: str, envelope: object) -> object:
            tried.append(expected)
            if len(tried) <= winners:  # another write lands between the read and this CAS
                w.witness.put(w.witness.head(key)[1])
            return writer.compare_and_set(key, expected, envelope)  # type: ignore[arg-type]

    session = w.session(control_conn, scope)
    assert fence_abandoned(session, w.controller(writer=EarlierWinner()), scope) == outcome
    assert len(tried) == attempts


def test_a_session_on_another_backend_is_not_alive(
    two_scopes: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """Liveness is this same backend holding every lock: another backend holding the same locks
    (as after a reconnect) is not this session's authority."""
    w, scope = two_scopes, two_scopes.scopes[0]
    session = w.session(control_conn, scope)
    assert session.alive()
    control_conn.execute(b"SELECT pg_advisory_unlock_all()")
    control_conn.commit()
    keys = session._keys  # the exact keys this session took
    other_conn.execute(b"SELECT pg_advisory_lock_shared(%s)", (keys[0],))
    other_conn.execute(b"SELECT pg_advisory_lock(%s)", (keys[1],))
    other_conn.commit()
    session.conn = other_conn
    assert session.alive() is False
    other_conn.execute(b"SELECT pg_advisory_unlock_all()")
    other_conn.commit()


def test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents(
    two_scopes: ControlWorld, control_conn: Connection
) -> None:
    """ADR-115 §7: generations are counted per incarnation. The intent fenced on the old one
    (lost context, never settled) keeps the old incarnation reset-only, but RB7 starts a new
    incarnation whose own frontier can be complete."""
    from engine.current_control import DeploymentMutation

    w = two_scopes
    for scope in ("s1", "ops"):  # direct heads for the rest of the inventory
        head = replace(w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1], scope_id=scope,
                       mutation_nonce=f"n-{scope}")  # fmt: skip
        w.witness.put(head)
        control_conn.execute(b"UPDATE j1_contract.control_mirror SET mutation_nonce=%s,"
                             b" snapshot_digest=%s, coverage_digest=%s WHERE scope_id=%s",
                             (head.mutation_nonce, head.snapshot_digest,
                              head.coverage_manifest_digest, scope))  # fmt: skip
    control_conn.commit()
    _abandon(w, control_conn, w.scopes[0])
    recovery = ControlSession(control_conn, w.deployment, exclusive=True).open()
    controller = w.controller()
    fence = global_deny(recovery, controller)
    assert fence is not None
    for scope in sorted(_inventory(control_conn)):
        fence_abandoned(recovery, controller, scope)
    registry = _registry(w, control_conn, _inventory(control_conn))
    frontier = capture_frontier(recovery, controller, registry, fence_nonce=fence,
                                request_nonce="old")  # fmt: skip
    assert selective_recovery(
        frontier, registry, fence_nonce=fence, request_nonce="old", now=w.clock(), session=recovery
    ).reasons == ("unsettled_prepare",)
    rb7 = w.deployment_request(next_incarnation="inc-2", operation="recover_incarnation")
    assert DeploymentMutation(recovery, controller, rb7, w.claim,
                              recovery_fence=fence).run() == "completed"  # fmt: skip
    again = global_deny(recovery, controller)
    assert again is not None
    # ADR-116: RB7 retired the old scopes, so the registry names the readmitted ones (G5: a
    # scope change updates the coverage and the registry); it named the same IDs in place.
    # ADR-117 §1 (flagged): RB7 keeps the controller's own budget scope, so it stays registered.
    current = replace(registry, original_incarnation="inc-2",
                      scope_ids=frozenset((*rb7.scope_ids, "ops")))  # fmt: skip
    frontier = capture_frontier(recovery, controller, current, fence_nonce=again,
                                request_nonce="new")  # fmt: skip
    assert frontier.prepare_generation == frontier.settled_generation == len(rb7.scopes)
    decision = selective_recovery(frontier, current, fence_nonce=again, request_nonce="new",
                                  now=w.clock(), session=recovery)  # fmt: skip
    assert decision.mode == "selective", decision.reasons
    recovery.close()


def test_the_frontier_lists_open_intents_in_code_point_order(control_conn: Connection) -> None:
    """``B`` sorts before ``a`` by code point (``COLLATE "C"``), whatever the database's own
    collation sorts first (the review's frontier-open-ids collation mutant)."""
    w = ControlWorld(control_conn, "a", "B")
    for scope in ("s1", "ops"):  # the rest of this deployment's registered inventory
        control_conn.execute(
            b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, 'n0', %s, %s, false,"
            b" 0, 0)", (scope, w.deployment, INCARNATION, "a" * 64, "b" * 64))  # fmt: skip
    control_conn.commit()
    opened = sorted(f"{s}/{_abandon(w, control_conn, s).context.mutation.mutation_id}"
                    for s in w.scopes)  # fmt: skip
    recovery = ControlSession(control_conn, w.deployment, exclusive=True).open()
    fence = global_deny(recovery, w.controller())
    assert fence is not None
    registry = _registry(w, control_conn, _inventory(control_conn))
    frontier = capture_frontier(recovery, w.controller(), registry, fence_nonce=fence,
                                request_nonce="req")  # fmt: skip
    recovery.close()
    assert frontier.open_intent_ids == tuple(opened) and opened[0].startswith("B-")
