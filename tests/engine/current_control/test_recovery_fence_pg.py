"""The recovery fence is lifted only by RB7, from exactly its fence (ADR-115, repair round 2).

``global_deny`` records the fence evidence with the durable denial before it writes the blocked
deployment head, so a deployment under the recovery fence (lost context) is told apart from an
ordinary cross-scope denial for good: a plain cross-scope unblock or restriction refuses before
anything is written, the release gate denies every scope of the fenced incarnation whatever
``blocked`` says, and RB7 runs only from the very fence its decision read into an incarnation never
fenced. Also: one code-point order for scope IDs, the deny's per-scope and direct-head checks, the
deployment writes resumed after a lost answer, and the T1 refusal on a denied deployment.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ControlMutation,
    ControlRefusal,
    ControlSession,
    DeploymentMutation,
    DeploymentRequest,
    HeadKey,
    Mutation,
    RecoveryRegistry,
    RequestContext,
    capture_frontier,
    database_identity,
    deployment_evidence_id,
    fence_abandoned,
    global_deny,
    recovery_fenced,
    request_fingerprint,
)
from tests.support.current_control import (
    INCARNATION,
    Connection,
    ControlWorld,
    row,
    scope_state,
)

pytestmark = pytest.mark.pg
NEW = "inc-2"
RB7 = "recover_incarnation"


@pytest.fixture
def world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "a", "b", "c")


def _deployment(w: ControlWorld, conn: Connection) -> Any:
    """(active incarnation, blocked, recorded revision, recorded ETag)."""
    query = ("SELECT active_incarnation, blocked, revision, witness_etag FROM"
             " j1_contract.recovery_incarnation WHERE deployment_id=%s")  # fmt: skip
    return row(conn, query, w.deployment)


def _evidence(conn: Connection, w: ControlWorld, dm: DeploymentMutation) -> int:
    document = deployment_evidence_id(w.deployment, dm.request.deployment.mutation.mutation_id)
    found: int = row(conn, "SELECT count(*) FROM j1_contract.document WHERE document_id=%s",
                     document)  # fmt: skip
    return found


def _released(w: ControlWorld, conn: Connection) -> list[bool]:
    return [w.released(conn, s) for s in w.scopes]


def _head(w: ControlWorld) -> Any:
    return w.witness.head(HeadKey.deployment(w.deployment))[1]


def _fenced(w: ControlWorld, conn: Connection, incarnation: str = INCARNATION) -> bool:
    answer = recovery_fenced(conn, w.deployment, incarnation)
    conn.rollback()
    return answer


def _abandon(w: ControlWorld, conn: Connection, scope: str) -> Mutation:
    """A scope mutation whose session (and so its live context) is lost after its pending write."""
    m = Mutation(w.session(conn, scope), w.controller(), w.context(scope), w.claim)
    m.prepare(), m.write_pending()
    m.session.close()
    return m


class _FailsFor:
    """Current authority that refuses exactly one scope's mutation."""

    def __init__(self, scope: str) -> None:
        self.scope = scope

    def current(self, mutation: ControlMutation, now: Any) -> bool:
        return mutation.scope_id != self.scope


def _refused(dm: DeploymentMutation, method: str = "run") -> str:
    with pytest.raises(ControlRefusal) as refused:
        getattr(dm, method)()
    return refused.value.code


# --- BLOCKER 1: the recovery fence is told apart from an ordinary denial --------------------


@pytest.mark.parametrize("operation", ["unblock", "restrict"])
def test_a_plain_cross_scope_mutation_never_lifts_the_recovery_fence(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, operation: str
) -> None:
    """Lost context, the recovery fence and its abandoned intent fenced: G5 allows only RB7 or
    offline. An unblock (or restriction) on the old incarnation refuses before any write."""
    w = world
    _abandon(w, control_conn, w.scopes[0])
    fence = w.exclusive(control_conn)
    assert global_deny(fence, w.controller()) is not None
    assert fence_abandoned(fence, w.controller(), w.scopes[0]) == "blocked"
    writes = len(w.witness.writes)
    request = w.deployment_request(operation=operation, available=operation == "unblock")
    dm = DeploymentMutation(fence, w.controller(), request, w.claim)
    assert _refused(dm) == "recovery_fenced"
    fence.close()
    assert dm.state == "new" and _evidence(control_conn, w, dm) == 0
    assert len(w.witness.writes) == writes and _head(w).phase == "blocked"
    assert _deployment(w, other_conn)[:2] == (INCARNATION, True)
    assert not any(_released(w, other_conn))


def test_an_aborted_rb7_is_never_undone_by_an_unblock_on_the_old_incarnation(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    fence = w.exclusive(control_conn)
    nonce = global_deny(fence, w.controller())
    assert nonce is not None
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    # ADR-116: RB7 admits new scope IDs, so the authority fails for the second admitted scope
    # (it failed for the second old scope, which RB7 now retires instead of mutating).
    stopped = DeploymentMutation(fence, w.controller(authority=_FailsFor(rb7.scope_ids[1])), rb7,
                                 w.claim, recovery_fence=nonce)  # fmt: skip
    assert _refused(stopped) == "authority_not_current"
    back = DeploymentMutation(fence, w.controller(), w.deployment_request(), w.claim)
    assert _refused(back) == "recovery_fenced"
    fence.close()
    assert _deployment(w, other_conn)[:2] == (INCARNATION, True)
    assert not any(_released(w, other_conn))


def test_the_release_gate_denies_a_fenced_incarnation_whatever_blocked_says(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """Defence in depth: even a ready deployment head the database records, with ``blocked``
    cleared behind the protocol's back, never releases a scope of a fenced incarnation."""
    w = world
    for scope in w.scopes:
        opened = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
        assert opened.run() == "completed"
        opened.session.close()
    assert all(_released(w, other_conn))
    fence = w.exclusive(control_conn)
    assert global_deny(fence, w.controller()) is not None
    fence.close()
    ready = replace(_head(w), phase="ready", revision=_head(w).revision + 1, mutation_nonce="r")
    etag = w.witness.put(ready)
    control_conn.execute(
        b"UPDATE j1_contract.recovery_incarnation SET blocked=false, revision=%s,"
        b" witness_etag=%s WHERE deployment_id=%s",
        (ready.revision, etag, w.deployment),
    )
    control_conn.commit()
    assert _fenced(w, other_conn)
    assert not any(_released(w, other_conn))


def test_global_deny_records_the_fence_evidence_before_its_head_write(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """A lost fence write still leaves the incarnation fenced; so does an unreadable head (a
    lost-context marker is recorded, ADR-117 §3), but nothing is written to the witness."""
    w = world
    session = w.exclusive(control_conn)
    w.witness.drop_next()
    assert global_deny(session, w.controller()) is None  # the head write's answer is unknown
    assert _fenced(w, other_conn) and _head(w).phase == "ready"
    back = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    assert _refused(back) == "recovery_fenced"
    session.close()

    other = ControlWorld(other_conn, "x")
    session = other.exclusive(other_conn)
    other.witness.read_fault = lambda key, nonce: None
    assert global_deny(session, other.controller()) is None
    session.close()
    # ADR-117 §3 (flagged): the unreadable head now leaves the incarnation fenced (it was "only
    # the ordinary denial", which a plain unblock lifted). Kept: nothing is written.
    assert _deployment(other, other_conn)[1] is True and _fenced(other, other_conn)
    assert other.witness.writes == []


def test_the_frontier_is_read_only_under_a_recorded_fence(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    registry = RecoveryRegistry(database_identity(control_conn), "endpoint", INCARNATION,
                                frozenset(w.scopes), "binding")  # fmt: skip
    control_conn.rollback()
    blocked = replace(_head(w), phase="blocked", mutation_nonce="unrecorded")
    w.witness.put(blocked)  # a blocked head no fence evidence records
    control_conn.execute(b"UPDATE j1_contract.recovery_incarnation SET blocked=true"
                         b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
    control_conn.commit()
    with pytest.raises(ControlRefusal, match="fence_not_current"):
        capture_frontier(session, w.controller(), registry, fence_nonce="unrecorded",
                         request_nonce="r")  # fmt: skip
    session.close()


# --- MAJOR 2: RB7 runs only from exactly the fence its decision read -------------------------


def test_rb7_needs_the_recovery_fence_not_a_revoke_or_a_stopped_run(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    revoke = w.deployment_request(operation="revoke", available=False)
    assert DeploymentMutation(session, w.controller(), revoke, w.claim).run() == "completed"
    assert _deployment(w, other_conn)[1] is True and _head(w).phase == "ready"
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    for fence in (None, _head(w).mutation_nonce):
        dm = DeploymentMutation(session, w.controller(), rb7, w.claim, recovery_fence=fence)
        assert _refused(dm) == "recovery_fence_absent" and _evidence(control_conn, w, dm) == 0
    session.close()
    assert _deployment(w, other_conn)[:2] == (INCARNATION, True)


def test_rb7_runs_only_from_the_current_fence_its_decision_read(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    first = global_deny(session, w.controller())
    second = global_deny(session, w.controller())  # fenced again: the first is no longer current
    assert first is not None and second is not None and first != second
    for stale in (first, None, "never-a-fence"):
        rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
        dm = DeploymentMutation(session, w.controller(), rb7, w.claim, recovery_fence=stale)
        assert _refused(dm) == "fence_differs" and _evidence(control_conn, w, dm) == 0
    # A blocked head with a nonce no fence evidence records is not a fence either.
    forged = replace(_head(w), mutation_nonce="forged", revision=_head(w).revision + 1)
    etag = w.witness.put(forged)
    control_conn.execute(b"UPDATE j1_contract.recovery_incarnation SET revision=%s,"
                         b" witness_etag=%s WHERE deployment_id=%s",
                         (forged.revision, etag, w.deployment))  # fmt: skip
    control_conn.commit()
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), rb7, w.claim, recovery_fence="forged")
    assert _refused(dm) == "fence_differs" and _evidence(control_conn, w, dm) == 0
    second = global_deny(session, w.controller())  # the current, recorded fence
    assert second is not None
    unblock = w.deployment_request()
    named = DeploymentMutation(session, w.controller(), unblock, w.claim, recovery_fence=second)
    assert _refused(named) == "invalid_mutation"  # only readmission names a fence
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=second).run() == "completed"  # fmt: skip
    session.close()
    # ADR-116: a faithful RB7 reopens the new incarnation (it stayed denied in place, ADR-115 §5).
    assert _deployment(w, other_conn)[:2] == (NEW, False)


def test_rb7_never_readmits_into_an_incarnation_fenced_before(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    nonce = global_deny(session, w.controller())
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=nonce).run() == "completed"  # fmt: skip
    nonce = global_deny(session, w.controller())
    back = w.deployment_request(old_incarnation=NEW, next_incarnation=INCARNATION, operation=RB7)
    dm = DeploymentMutation(session, w.controller(), back, w.claim, recovery_fence=nonce)
    assert _refused(dm) == "incarnation_reused"
    session.close()


# --- MAJOR 4: one code-point order -----------------------------------------------------------


def test_mixed_case_and_punctuation_scopes_run_cross_scope_and_rb7(
    control_conn: Connection, other_conn: Connection
) -> None:
    """Code point order (``B`` < ``a``; ``-`` < ``_``) is the database's ``COLLATE "C"`` order
    too, whatever the database collation sorts first."""
    w = ControlWorld(control_conn, "a", "B", "a_x", "a-x")
    assert w.inventory() == tuple(sorted(w.scopes))
    session = w.exclusive(control_conn)
    assert DeploymentMutation(session, w.controller(), w.deployment_request(),
                              w.claim).run() == "completed"  # fmt: skip
    nonce = global_deny(session, w.controller())
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=nonce).run() == "completed"  # fmt: skip
    session.close()
    # ADR-116: a faithful RB7 reopens the new incarnation (it stayed denied in place, ADR-115 §5).
    assert _deployment(w, other_conn)[:2] == (NEW, False)


class _Recording:
    """A connection proxy that records the scope rows a finalize locks, in order."""

    def __init__(self, conn: Connection, seen: list[str]) -> None:
        self._conn, self._seen = conn, seen

    def execute(self, query: Any, params: Any = None) -> Any:
        text = bytes(query).decode() if isinstance(query, bytes | bytearray) else str(query)
        if "FOR UPDATE" in text and "g2_contract.control_scope" in text:
            self._seen.append(params[0])
        elif "FOR UPDATE" in text and "recovery_incarnation" in text:
            self._seen.append("@deployment")
        return self._conn.execute(query, params)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)


def test_the_finalize_locks_scope_rows_in_code_point_order_then_the_deployment(
    control_conn: Connection,
) -> None:
    w = ControlWorld(control_conn, "a", "B", "c")
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    while dm.state != "deployment_ready":
        dm.step()
    seen: list[str] = []
    original = session.transaction

    @contextmanager
    def recording() -> Iterator[Any]:
        with original() as conn:
            yield _Recording(conn, seen)

    session.transaction = recording  # type: ignore[method-assign]
    assert dm.step() == "completed"
    session.transaction = original  # type: ignore[method-assign]
    session.close()
    assert seen[: len(w.scopes) + 1] == [*sorted(w.scopes), "@deployment"]


# --- the deny's per-scope and direct-head checks ---------------------------------------------


def test_a_stale_scope_revision_refuses_before_the_global_deny(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    moved = Mutation(w.session(control_conn, w.scopes[1]), w.controller(),
                     w.context(w.scopes[1]), w.claim)  # fmt: skip
    assert moved.run() == "completed"
    moved.session.close()
    writes = len(w.witness.writes)
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(dm) == "revision_conflict"
    session.close()
    assert _evidence(control_conn, w, dm) == 0 and len(w.witness.writes) == writes
    assert _deployment(w, other_conn)[1] is False and w.released(other_conn, w.scopes[1])


def _renonced(context: RequestContext, nonce: str) -> RequestContext:
    intended = replace(context.intended, mutation_nonce=nonce)
    fingerprint = request_fingerprint(context.mutation, intended,
                                      context.intended_control_available)  # fmt: skip
    return RequestContext(replace(context.mutation, fingerprint=fingerprint),
                          replace(intended, request_fingerprint=fingerprint), context.snapshot,
                          context.intended_control_available)  # fmt: skip


def test_a_reused_deployment_or_scope_nonce_is_refused_before_the_global_deny(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    current = _renonced(request.deployment, _head(w).mutation_nonce)
    scope = w.witness.head(HeadKey(w.deployment, w.scopes[2]))[1].mutation_nonce
    session = w.exclusive(control_conn)
    for forged in (
        DeploymentRequest(current, request.scopes),
        DeploymentRequest(request.deployment, (*request.scopes[:2],
                                               _renonced(request.scopes[2], scope))),
    ):  # fmt: skip
        dm = DeploymentMutation(session, w.controller(), forged, w.claim)
        assert _refused(dm) == "nonce_reused" and _evidence(control_conn, w, dm) == 0
    session.close()
    assert w.witness.writes == [] and _deployment(w, other_conn)[1] is False


def test_a_recorded_etag_or_direct_head_other_than_expected_refuses_before_the_deny(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    control_conn.execute(b"UPDATE j1_contract.recovery_incarnation SET witness_etag='other'"
                         b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
    control_conn.commit()
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(dm) == "revision_conflict"  # the database records another head
    control_conn.execute(b"UPDATE j1_contract.recovery_incarnation SET witness_etag=%s"
                         b" WHERE deployment_id=%s", (w.deployment_etag, w.deployment))  # fmt: skip
    control_conn.commit()
    w.witness.read_fault = lambda key, nonce: None
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(dm) == "witness_unavailable"  # no fresh direct head: nothing written
    w.witness.read_fault = None
    w.witness.put(_head(w))  # the direct head moved (a new ETag) behind the record
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(dm) == "revision_conflict"
    session.close()
    assert _evidence(control_conn, w, dm) == 0 and _deployment(w, other_conn)[1] is False


def test_a_single_scope_mutation_on_a_denied_deployment_refuses_at_t1(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    revoke = w.deployment_request(operation="revoke", available=False)
    assert DeploymentMutation(session, w.controller(), revoke, w.claim).run() == "completed"
    session.close()
    writes = len(w.witness.writes)
    scope = w.scopes[0]
    single = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
    with pytest.raises(ControlRefusal, match="deployment_denied"):
        single.run()
    single.session.close()
    assert single.state == "new" and len(w.witness.writes) == writes
    assert scope_state(control_conn, scope)[4] is None  # no intent was opened


# --- the remaining review/audit mutants -------------------------------------------------------


def test_a_scope_context_of_another_actor_is_refused(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    request, other = w.deployment_request(), w.deployment_request(actor="actor-2")
    mixed = DeploymentRequest(request.deployment, (other.scopes[0], *request.scopes[1:]))
    session = w.exclusive(control_conn)
    with pytest.raises(ControlRefusal, match="scope_request_mismatch"):
        DeploymentMutation(session, w.controller(), mixed, w.claim).deny()
    session.close()


def test_a_stale_claim_is_refused_before_the_deny(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(),
                            replace(w.claim, fence=w.claim.fence + 7))  # fmt: skip
    assert _refused(dm, "deny") == "stale_fence"
    session.close()
    assert _evidence(control_conn, w, dm) == 0 and _deployment(w, other_conn)[1] is False


def test_the_request_shape_is_one_sorted_unique_nonempty_manifest(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    a, b, c = request.scopes
    now = w.clock()
    for scopes in ((a, a, b, c), (b, a, c), ()):
        assert "scopes_not_sorted_unique" in DeploymentRequest(request.deployment,
                                                               scopes).problems(now)  # fmt: skip
    d = request.deployment
    wrong = replace(d.intended, coverage_manifest_digest="d" * 64)
    assert "coverage_manifest_mismatch" in DeploymentRequest(
        RequestContext(d.mutation, wrong, d.snapshot, d.intended_control_available),
        request.scopes).problems(now)  # fmt: skip
    assert "coverage_manifest_mismatch" in DeploymentRequest(
        RequestContext(d.mutation, d.intended, d.snapshot + b" ", d.intended_control_available),
        request.scopes).problems(now)  # fmt: skip
    assert request.problems(now) == []


def test_a_scope_with_a_merely_prepared_intent_blocks_the_deny(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    prepared = Mutation(w.session(control_conn, w.scopes[1]), w.controller(),
                        w.context(w.scopes[1]), w.claim)  # fmt: skip
    prepared.prepare()
    prepared.session.close()
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(dm, "deny") == "open_intent" and dm.state == "new"  # the deny itself refuses
    session.close()


def test_a_request_naming_another_last_scope_is_coverage_incomplete(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    stray = f"z-{w.uid}"  # a head the witness holds, but no scope this deployment mirrors
    w.witness.put(replace(w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1], scope_id=stray))
    request = w.deployment_request(scopes=(*w.inventory()[:2], stray))
    session = w.exclusive(control_conn)
    with pytest.raises(ControlRefusal, match="coverage_incomplete"):
        DeploymentMutation(session, w.controller(), request, w.claim).deny()
    session.close()


def test_a_cross_scope_restriction_keeps_the_deployment_denied(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    restrict = w.deployment_request(operation="restrict", available=False)
    assert DeploymentMutation(session, w.controller(), restrict, w.claim).run() == "completed"
    session.close()
    assert _deployment(w, other_conn)[:2] == (INCARNATION, True)
    assert [scope_state(other_conn, s)[:2] for s in w.scopes] == [(False, False)] * 3
    assert not any(_released(w, other_conn))


@pytest.mark.parametrize("operation", ["unblock", "revoke"])
def test_a_finalize_that_never_committed_is_not_completed(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, operation: str
) -> None:
    """The finalize transaction fails after its checks (nothing commits): the outcome is not
    completed, even for a revoke whose committed row would look the same but for its ETag."""
    w = world
    request = w.deployment_request(operation=operation, available=operation == "unblock")
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), request, w.claim)
    while dm.state != "deployment_ready":
        dm.step()
    original = dm._require_direct_ready

    def lost() -> None:
        original()
        raise RuntimeError("the finalize's commit was lost")

    dm._require_direct_ready = lost  # type: ignore[method-assign]
    assert dm.step() == "deployment_ready"
    dm._require_direct_ready = original  # type: ignore[method-assign]
    assert _deployment(w, other_conn)[1] is True and not any(_released(w, other_conn))
    assert dm.step() == "completed"  # the same session finishes it
    dm.session.close()


def test_an_epoch_or_control_change_of_a_settled_scope_is_a_coverage_mismatch(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    for stop, change in (
        ("scopes_settled", b"UPDATE g2_contract.control_scope SET policy_epoch=policy_epoch+1"
                           b" WHERE scope_id=%s"),
        ("deployment_ready", b"UPDATE g2_contract.control_scope SET control_available=false"
                             b" WHERE scope_id=%s"),
    ):  # fmt: skip
        fresh = ControlWorld(control_conn, "a", "b")
        dm = DeploymentMutation(fresh.exclusive(control_conn), fresh.controller(),
                                fresh.deployment_request(), fresh.claim)  # fmt: skip
        while dm.state != stop:
            dm.step()
        other_conn.execute(change, (fresh.scopes[1],))
        other_conn.commit()
        with pytest.raises(ControlRefusal, match="coverage_mismatch"):
            dm.step()
        dm.session.close()
        assert _deployment(fresh, other_conn)[1] is True
    del w


def test_a_settled_scope_whose_intent_was_fenced_meanwhile_is_a_coverage_mismatch(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    while dm.state != "scopes_settled":
        dm.step()
    other_conn.execute(b"UPDATE j1_contract.control_intent SET phase='blocked' WHERE scope_id=%s",
                       (w.scopes[0],))  # fmt: skip
    other_conn.commit()
    with pytest.raises(ControlRefusal, match="coverage_mismatch"):
        dm.step()
    dm.session.close()


def test_the_first_scopes_direct_head_is_checked_at_the_finalize(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    while dm.state != "deployment_ready":
        dm.step()
    key = HeadKey(w.deployment, w.scopes[0])
    w.witness.put(replace(w.witness.head(key)[1], mutation_nonce="changed"))
    with pytest.raises(ControlRefusal, match="coverage_mismatch"):
        dm.step()
    dm.session.close()
    assert _deployment(w, other_conn)[1] is True


def test_authority_lost_between_the_pending_write_and_its_record_is_refused(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    writer = w.witness.writer()

    class FlipsAfterWriting:
        def compare_and_set(self, key: HeadKey, expected: str, envelope: Any) -> Any:
            result = writer.compare_and_set(key, expected, envelope)
            w.authority.answer = False  # the actor's authority ends right after this write
            return result

    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(writer=FlipsAfterWriting()),
                            w.deployment_request(), w.claim)  # fmt: skip
    assert dm.step() == "denied"
    before = _deployment(w, other_conn)
    with pytest.raises(ControlRefusal, match="authority_not_current"):
        dm.step()
    dm.session.close()
    assert _deployment(w, other_conn) == before  # the pending head was never recorded


def test_the_hold_rechecks_its_incarnation(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, pg_cluster: Any,
    control_db: Any,
) -> None:  # fmt: skip
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    with pg_cluster.role_conn(control_db.name, None) as admin:  # moved behind the hold's back
        admin.execute(b"UPDATE j1_contract.recovery_incarnation SET active_incarnation='inc-x'"
                      b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
        admin.execute(b"UPDATE j1_contract.control_mirror SET incarnation='inc-x'"
                      b" WHERE deployment_id=%s", (w.deployment,))  # fmt: skip
        admin.commit()
    with pytest.raises(ControlRefusal, match="deployment_not_held"):
        dm.step()
    dm.session.close()


def test_a_scope_step_under_a_hold_takes_only_the_holds_incarnations(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    moved = w.context(w.scopes[0], next_incarnation="inc-9")
    with pytest.raises(ControlRefusal, match="invalid_mutation"):
        Mutation(dm.session, w.controller(), moved, w.claim, hold=dm)
    dm.session.close()


# --- the deployment writes after a lost answer ------------------------------------------------


@pytest.mark.parametrize("stop", ["denied", "scopes_settled"])
def test_a_lost_deployment_write_that_never_landed_is_written_again(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, stop: str
) -> None:
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    while dm.state != stop:
        dm.step()
    unknown = "pending_unknown" if stop == "denied" else "ready_unknown"
    w.witness.drop_next()  # the write never lands and its answer is lost
    assert dm.step() == unknown
    w.witness.read_fault = lambda key, nonce: None  # unreadable: it stays unknown
    assert dm.step() == unknown
    w.witness.read_fault = None
    assert dm.run() == "completed"  # the old head is read back: the same write again
    dm.session.close()
    assert _deployment(w, other_conn)[1] is False


@contextmanager
def _lost_commit_ack(session: ControlSession, which: int) -> Iterator[None]:
    """The ``which``-th transaction of ``session`` commits, then its acknowledgement is lost."""
    original, count = session.transaction, [0]

    @contextmanager
    def transaction() -> Iterator[Any]:
        count[0] += 1
        if count[0] != which:
            with original() as conn:
                yield conn
            return
        with session.conn.transaction():
            yield session.conn
        raise psycopg.OperationalError("commit acknowledgement lost (injected)")

    session.transaction = transaction  # type: ignore[method-assign]
    try:
        yield
    finally:
        session.transaction = original  # type: ignore[method-assign]


def test_a_lost_pending_record_commit_is_resolved_in_the_same_session(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    assert dm.step() == "denied"
    recorded = dm._recorded
    dm._recorded = lambda: None  # type: ignore[method-assign]
    with _lost_commit_ack(session, which=2):  # 1: the recheck; 2: the record (committed, lost)
        assert dm.step() == "pending_unknown"
    dm._recorded = recorded  # type: ignore[method-assign]
    assert dm.step() == "deployment_pending"  # resolved, not wedged
    assert dm.run() == "completed"
    session.close()
    assert _deployment(w, other_conn)[1] is False


def test_a_late_ready_write_after_abandonment_stays_denied_until_rb7(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """Recorded fail-closed (ADR-115): the abandoned mutation's late ready write lands, so the
    direct head no longer matches the record; every new request is a conflict, nothing is
    released, and the exit is the recovery fence and RB7."""
    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    while dm.state != "scopes_settled":
        dm.step()
    w.witness.delay_next()
    assert dm.step() == "ready_unknown"
    session.close()
    w.witness.land_delayed()
    assert _head(w).phase == "ready" and not any(_released(w, other_conn))
    session = w.exclusive(control_conn)
    again = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    assert _refused(again) == "revision_conflict"
    nonce = global_deny(session, w.controller())
    assert nonce is not None
    plain = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    assert _refused(plain) == "recovery_fenced"
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=nonce).run() == "completed"  # fmt: skip
    session.close()


# --- MAJOR 5: RB7 retires the old scopes and readmits new ones (ADR-116; was in place) ------


def test_rb7_never_serves_the_old_scopes_and_reopens_only_the_new_ones(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """ADR-116 replaces ADR-115 §5's in-place readmission (which stayed offline): RB7 retires
    every old scope and readmits new scope IDs, so the new incarnation is not fenced and serves
    only the new scopes; a later plain cross-scope mutation on it runs. Defence in depth: an old
    scope cleared to available behind the protocol's back is still never released."""
    w = world
    session = w.exclusive(control_conn)
    nonce = global_deny(session, w.controller())
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=nonce).run() == "completed"  # fmt: skip
    session.close()
    assert _deployment(w, other_conn)[:2] == (NEW, False) and not _fenced(w, other_conn, NEW)
    assert all(w.released(other_conn, s) for s in rb7.scope_ids)
    plain = w.deployment_request(old_incarnation=NEW)  # an unblock: the deployment stays open
    assert plain.scope_ids == rb7.scope_ids  # the inventory is the new scopes only
    session = w.exclusive(control_conn)
    assert DeploymentMutation(session, w.controller(), plain, w.claim).run() == "completed"
    session.close()
    control_conn.execute(b"UPDATE g2_contract.control_scope SET control_available=true"
                         b" WHERE scope_id = ANY(%s)", (list(w.scopes),))  # fmt: skip
    control_conn.execute(b"UPDATE j1_contract.control_mirror SET pending=false"
                         b" WHERE scope_id = ANY(%s)", (list(w.scopes),))  # fmt: skip
    control_conn.commit()
    for scope in w.scopes:  # and a ready head on the new incarnation that matches each mirror
        key = HeadKey(w.deployment, scope)
        w.witness.put(replace(w.witness.head(key)[1], phase="ready", incarnation=NEW))
    assert all(w.released(other_conn, s) for s in plain.scope_ids)  # the deployment is open
    assert not any(_released(w, other_conn))  # only the retirement evidence denies them now


# --- the audit's held probes, kept as regression tests -----------------------------------------


@pytest.mark.parametrize("commit", [True, False])
def test_a_lost_deny_acknowledgement_is_resolved_from_the_record(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, commit: bool
) -> None:
    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    original = session.transaction

    @contextmanager
    def lost() -> Iterator[Any]:
        session.transaction = original  # type: ignore[method-assign]
        with session.conn.transaction() as tx:
            yield session.conn
            if not commit:
                raise psycopg.Rollback(tx)
        raise psycopg.OperationalError("commit acknowledgement lost (injected)")

    session.transaction = lost  # type: ignore[method-assign]
    if commit:
        assert dm.deny() == "denied" and _deployment(w, other_conn)[1] is True
    else:
        assert _refused(dm, "deny") == "outcome_unknown"
        assert _deployment(w, other_conn)[1] is False
    session.close()


@pytest.mark.parametrize("commit", [True, False])
def test_a_lost_finalize_acknowledgement_is_resolved_from_the_record(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, commit: bool
) -> None:
    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    while dm.state != "deployment_ready":
        dm.step()
    with _lost_commit_ack(session, which=1) if commit else _rolled_back(session):
        state = dm.step()
    if commit:
        assert state == "completed"
    else:
        assert state == "deployment_ready" and _deployment(w, other_conn)[1] is True
        assert dm.step() == "completed"
    session.close()
    assert _deployment(w, other_conn)[1] is False


@contextmanager
def _rolled_back(session: ControlSession) -> Iterator[None]:
    """The next transaction rolls back, then its acknowledgement is lost."""
    original = session.transaction

    @contextmanager
    def transaction() -> Iterator[Any]:
        session.transaction = original  # type: ignore[method-assign]
        with session.conn.transaction() as tx:
            yield session.conn
            raise psycopg.Rollback(tx)
        raise psycopg.OperationalError("commit acknowledgement lost (injected)")

    session.transaction = transaction  # type: ignore[method-assign]
    try:
        yield
    finally:
        session.transaction = original  # type: ignore[method-assign]


def test_replayed_and_foreign_requests_are_refused(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    request = w.deployment_request()
    assert DeploymentMutation(session, w.controller(), request, w.claim).run() == "completed"
    replay = DeploymentMutation(session, w.controller(), request, w.claim)
    assert _refused(replay) in ("already_prepared", "revision_conflict")
    revoke = w.deployment_request(operation="revoke", available=False)
    DeploymentMutation(session, w.controller(), revoke, w.claim).deny()
    session.close()
    session = w.exclusive(control_conn)
    lost = DeploymentMutation(session, w.controller(), revoke, w.claim)
    assert _refused(lost) == "already_prepared"  # a lost deny never runs twice
    other = ControlWorld(other_conn, "x")
    graft = DeploymentRequest(revoke.deployment, other.deployment_request().scopes)
    assert _refused(DeploymentMutation(session, w.controller(), graft, w.claim), "deny") in (
        "context_invalid", "coverage_incomplete")  # fmt: skip
    with pytest.raises(ControlRefusal, match="invalid_session"):
        DeploymentMutation(session, w.controller(), other.deployment_request(), w.claim)
    session.close()


def test_an_inventory_change_mid_run_is_coverage_incomplete(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), w.deployment_request(),
                            w.claim)  # fmt: skip
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    late = f"late-{w.uid}"
    other_conn.execute(b"INSERT INTO g2_contract.control_scope (scope_id, policy_epoch,"
                       b" control_basis_ref, review_at, barrier_installed, control_available)"
                       b" VALUES (%s, 0, 'basis', now(), false, true)", (late,))  # fmt: skip
    other_conn.execute(b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, 'n0', %s,"
                       b" %s, false, 0, 0)", (late, w.deployment, INCARNATION, "a" * 64,
                                              "b" * 64))  # fmt: skip
    other_conn.commit()
    with pytest.raises(ControlRefusal, match="coverage_incomplete"):
        dm.run()
    dm.session.close()
    assert _deployment(w, other_conn)[1] is True


def test_rb7_never_replays_nor_runs_for_another_deployment(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    nonce = global_deny(session, w.controller())
    rb7 = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert DeploymentMutation(session, w.controller(), rb7, w.claim,
                              recovery_fence=nonce).run() == "completed"  # fmt: skip
    again = DeploymentMutation(session, w.controller(), rb7, w.claim, recovery_fence=nonce)
    assert _refused(again) in ("already_prepared", "revision_conflict")
    second = w.deployment_request(next_incarnation="inc-3", operation=RB7)
    assert _refused(DeploymentMutation(session, w.controller(), second, w.claim,
                                       recovery_fence=nonce)) == "revision_conflict"  # fmt: skip
    other = ControlWorld(other_conn, "x")
    with pytest.raises(ControlRefusal, match="invalid_session"):
        DeploymentMutation(session, w.controller(),
                           other.deployment_request(next_incarnation=NEW, operation=RB7),
                           w.claim)  # fmt: skip
    session.close()


@pytest.mark.parametrize("kind", ["stale", "foreign_identity", "replayed_response", "other_key"])
def test_a_stale_or_foreign_witness_read_at_the_finalize_never_completes(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, kind: str
) -> None:
    from datetime import timedelta

    from tests.support.current_control import InProcessWitness

    w = world
    session = w.exclusive(control_conn)
    dm = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    while dm.state != "deployment_ready":
        dm.step()
    store, saved = w.witness, {}

    def fault(key: HeadKey, nonce: str) -> Any:
        real = InProcessWitness.read(store, key, nonce)
        assert real is not None
        if kind == "stale":
            return replace(real, read_at=real.read_at - timedelta(seconds=3),
                           received_at=real.received_at - timedelta(seconds=3))  # fmt: skip
        if kind == "foreign_identity":
            return replace(real, controller_identity="controller:other")
        if kind == "replayed_response":
            first = saved.setdefault("first", real)
            return real if first is real else replace(real, response_nonce=first.response_nonce)
        other = HeadKey(w.deployment, w.scopes[0]) if key.scope_id == "@deployment" else key
        return replace(real, envelope=store.head(other)[1])

    store.read_fault = fault
    with pytest.raises(ControlRefusal):
        dm.step()
    store.read_fault = None
    session.close()
    assert dm.state != "completed" and _deployment(w, other_conn)[1] is True
