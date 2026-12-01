"""The cross-scope (deployment-exclusive) mutation and RB7 readmission (G5 §3, D-OPS01-2).

A tenant revoke over every scope denies all of them from the committed global deny on, a
partial ready subset never reopens, the deployment reopens only when every scope matches one
coverage manifest, and an injected failure or changed state at each step of the path refuses,
writes nothing further and leaves the deployment denied. RB7 readmits every scope into a new
incarnation only from the recovery fence, with abandoned intents fenced first.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import pytest

from engine.current_control import (
    ControlMutation,
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    deployment_evidence_id,
    fence_abandoned,
    global_deny,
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


@pytest.fixture
def world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "a", "b", "c")


def _deployment(w: ControlWorld, conn: Connection) -> Any:
    """(active incarnation, blocked, recorded revision, recorded ETag)."""
    query = ("SELECT active_incarnation, blocked, revision, witness_etag FROM"
             " j1_contract.recovery_incarnation WHERE deployment_id=%s")  # fmt: skip
    return row(conn, query, w.deployment)


def _evidence(conn: Connection, w: ControlWorld, dm: DeploymentMutation) -> Any:
    document = deployment_evidence_id(w.deployment, dm.request.deployment.mutation.mutation_id)
    return row(conn, "SELECT count(*) FROM j1_contract.document WHERE document_id=%s", document)


def _open_each(w: ControlWorld, conn: Connection) -> None:
    for scope in w.scopes:
        m = Mutation(w.session(conn, scope), w.controller(), w.context(scope), w.claim)
        assert m.run() == "completed"
        m.session.close()


def _states(w: ControlWorld, conn: Connection) -> list[Any]:
    return [scope_state(conn, s) for s in w.scopes]


def test_a_tenant_revoke_over_all_scopes_denies_every_scope_from_the_global_deny(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    _open_each(w, control_conn)
    assert all(w.released(other_conn, s) for s in w.scopes)
    revoking = w.deployment_request(operation="revoke", available=False)
    first = DeploymentMutation(w.exclusive(control_conn), w.controller(), revoking, w.claim)
    writes = len(w.witness.writes)
    assert first.step() == "denied"
    assert len(w.witness.writes) == writes  # nothing external before the deny committed
    first.session.close()  # the session is lost after the deny: the denial is durable
    # Every scope is denied before its own T1, though each one's control is still available.
    assert [s[0] for s in _states(w, control_conn)] == [True, True, True]
    assert not any(w.released(other_conn, s) for s in w.scopes)
    # A single-scope mutation can never reopen one scope of a globally denied deployment.
    single = Mutation(w.session(control_conn, w.scopes[0]), w.controller(),
                      w.context(w.scopes[0]), w.claim)  # fmt: skip
    with pytest.raises(ControlRefusal, match="deployment_denied"):
        single.run()
    single.session.close()
    assert not w.released(other_conn, w.scopes[0])
    # ADR-115 §6: it refuses at its T1, before any witness write, so no intent was opened.
    assert single.state == "new" and _states(w, control_conn)[0][4] is None
    # Readmission of the abandoned deny: any lost single-scope intent is fenced first (none was
    # opened here), then a new cross-scope revoke runs over the whole inventory.
    session = w.exclusive(control_conn)
    assert fence_abandoned(session, w.controller(), w.scopes[0]) == "none"
    request = w.deployment_request(operation="revoke", available=False)
    revoke = DeploymentMutation(session, w.controller(), request, w.claim)
    assert revoke.run() == "completed"
    session.close()
    assert [s[0] for s in _states(w, control_conn)] == [False, False, False]
    assert _deployment(w, control_conn)[1] is True  # a restriction keeps the deployment denied
    assert not any(w.released(other_conn, s) for s in w.scopes)
    digest = request.manifest_digest
    for key in (HeadKey.deployment(w.deployment), *(HeadKey(w.deployment, s) for s in w.scopes)):
        head = w.witness.head(key)[1]
        assert (head.phase, head.coverage_manifest_digest) == ("ready", digest)


def test_the_deployment_reopens_only_after_every_scope_matches_one_coverage_manifest(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    request = w.deployment_request()
    dm = DeploymentMutation(w.exclusive(control_conn), w.controller(), request, w.claim)
    assert [dm.step() for _ in range(3)] == ["denied", "deployment_pending", "scopes_settled"]
    # Every scope settled with its intended control, yet the deployment is still denied.
    assert [s[:2] for s in _states(w, control_conn)] == [(True, False)] * 3
    assert _deployment(w, control_conn)[1] is True
    assert w.witness.head(HeadKey.deployment(w.deployment))[1].phase == "pending"
    assert dm.step() == "deployment_ready"
    assert _deployment(w, control_conn)[1] is True
    assert dm.step() == "completed"
    dm.session.close()
    etag, head = w.witness.head(HeadKey.deployment(w.deployment))
    assert _deployment(w, control_conn) == (INCARNATION, False, head.revision, etag)
    assert head.coverage_manifest_digest == request.manifest_digest
    assert all(w.released(other_conn, s) for s in w.scopes)


def test_a_request_must_cover_exactly_the_inventory_and_name_one_manifest(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    a, b, c = w.scopes
    scope_session = w.session(other_conn, a)  # before the exclusive lock, which it would wait on
    with pytest.raises(ControlRefusal, match="invalid_session"):
        DeploymentMutation(scope_session, w.controller(), w.deployment_request(), w.claim)
    scope_session.close()
    session = w.exclusive(control_conn)
    partial = DeploymentMutation(session, w.controller(),
                                 w.deployment_request(scopes=(a, b)), w.claim)  # fmt: skip
    with pytest.raises(ControlRefusal, match="coverage_incomplete"):
        partial.deny()
    request = w.deployment_request()
    other = w.deployment_request(scopes=(a, b))
    mixed = replace(request, scopes=(other.scopes[0], *request.scopes[1:]))
    with pytest.raises(ControlRefusal, match="scope_request_mismatch"):
        DeploymentMutation(session, w.controller(), mixed, w.claim).deny()
    # The deployment head names another manifest than the scopes it carries.
    renamed = replace(request, deployment=other.deployment)
    with pytest.raises(ControlRefusal, match="coverage_manifest_mismatch"):
        DeploymentMutation(session, w.controller(), renamed, w.claim).deny()
    with pytest.raises(ControlRefusal, match="invalid_session"):  # a hold's own scopes only
        Mutation(session, w.controller(), w.context(c), w.claim,
                 hold=DeploymentMutation(session, w.controller(), other, w.claim))  # fmt: skip
    session.close()
    assert _deployment(w, control_conn)[1] is False  # nothing was written
    assert w.witness.writes == []


def test_a_request_from_a_stale_deployment_head_is_refused_before_the_deny(
    world: ControlWorld, control_conn: Connection
) -> None:
    """The global deny commits only over the deployment head the request was prepared from: a
    request whose head moved on is refused with nothing written (no evidence, no denial)."""
    w = world
    stale = w.deployment_request()
    session = w.exclusive(control_conn)
    assert DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim).run() == (
        "completed"
    )
    late = DeploymentMutation(session, w.controller(), stale, w.claim)
    writes = len(w.witness.writes)
    with pytest.raises(ControlRefusal, match="revision_conflict"):
        late.deny()
    session.close()
    assert _evidence(control_conn, w, late) == 0
    assert _deployment(w, control_conn)[1] is False
    assert len(w.witness.writes) == writes


def test_another_mutations_deny_is_not_this_ones_hold(
    world: ControlWorld, control_conn: Connection
) -> None:
    """The hold is this mutation's own global deny: a second request over the same expected
    head sees the deployment blocked and the same recorded head, but not its own evidence."""
    w = world
    session = w.exclusive(control_conn)
    first = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    second = DeploymentMutation(session, w.controller(), w.deployment_request(), w.claim)
    assert first.deny() == "denied"
    with session.transaction() as conn:
        first.require_held(conn)
    with pytest.raises(ControlRefusal, match="deployment_not_held"), session.transaction() as conn:
        second.require_held(conn)
    session.close()


# --- an injected failure or changed state at each step stays denied ----------------------------


@dataclass
class _Fault:
    """An authority that runs ``action`` once, the first time ``scope`` is authenticated, and
    then answers ``answer`` for that scope (``True`` for every other)."""

    scope: str
    action: Callable[[], None] = lambda: None
    answer: bool = True
    fired: list[Any] = field(default_factory=list)

    def current(self, mutation: ControlMutation, now: Any) -> bool:
        if mutation.scope_id != self.scope:
            return True
        if not self.fired:
            self.fired.append(True)
            self.action()
        return self.answer


def _forge(conn: Connection, query: str, *params: object) -> Callable[[], None]:
    def run() -> None:
        conn.execute(query.encode(), params or None)
        conn.commit()

    return run


def _lose_connection(w: ControlWorld) -> Callable[[], None]:
    def run() -> None:
        w.conn.close()  # the exclusive session's own connection is gone mid-transaction

    return run


BETWEEN = "between_scopes"
# name -> (when, injection(world, other connection) -> authority or None, expected refusal codes or
# the expected stopped state).
Scenario = tuple[str, Callable[[ControlWorld, Connection], Any], frozenset[str] | str]
SCENARIOS: dict[str, Scenario] = {
    "authority_lost_between_scopes": (
        BETWEEN, lambda w, o: _Fault(w.scopes[1], answer=False),
        frozenset({"authority_not_current"}),
    ),
    "recorded_deployment_head_changed_between_scopes": (
        BETWEEN, lambda w, o: _Fault(w.scopes[1], _forge(
            o, "UPDATE j1_contract.recovery_incarnation SET witness_etag='forged'"
               " WHERE deployment_id=%s", w.deployment)),
        frozenset({"deployment_not_held"}),
    ),
    "deployment_reopened_between_scopes": (
        BETWEEN, lambda w, o: _Fault(w.scopes[1], _forge(
            o, "UPDATE j1_contract.recovery_incarnation SET blocked=false WHERE deployment_id=%s",
            w.deployment)),
        frozenset({"deployment_not_held"}),
    ),
    "deployment_head_changed_between_scopes": (
        BETWEEN, lambda w, o: w.witness.put(replace(
            w.witness.head(HeadKey.deployment(w.deployment))[1], mutation_nonce="forged")),
        frozenset({"deployment_head_changed"}),
    ),
    "session_lost_between_scopes": (
        BETWEEN, lambda w, o: _lose_connection(w)(),
        frozenset({"session_lost", "prepare_not_committed"}),
    ),
    "pending_write_lost": ("denied", lambda w, o: w.witness.drop_next(), "pending_unknown"),
    "mirror_changed_before_ready_write": (
        "scopes_settled", lambda w, o: _forge(
            o, "UPDATE j1_contract.control_mirror SET coverage_digest=%s WHERE scope_id=%s",
            "f" * 64, w.scopes[0])(),
        frozenset({"coverage_mismatch"}),
    ),
    "ready_write_lost": ("scopes_settled", lambda w, o: w.witness.drop_next(), "ready_unknown"),
    "inventory_grew_before_finalize": (
        "deployment_ready", lambda w, o: (_forge(
            o, "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
               " review_at, barrier_installed) VALUES (%s, 0, 'basis', now(), false)",
            f"late-{w.uid}")(), _forge(
            o, "INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, 'n0', %s, %s,"
               " false, 0, 0)", f"late-{w.uid}", w.deployment, INCARNATION, "a" * 64,
            "b" * 64)()),
        frozenset({"coverage_incomplete"}),
    ),
    "scope_head_changed_before_finalize": (
        "deployment_ready", lambda w, o: w.witness.put(replace(
            w.witness.head(HeadKey(w.deployment, w.scopes[2]))[1], mutation_nonce="changed")),
        frozenset({"coverage_mismatch"}),
    ),
    "deployment_head_changed_before_finalize": (
        "deployment_ready", lambda w, o: w.witness.put(replace(
            w.witness.head(HeadKey.deployment(w.deployment))[1], mutation_nonce="changed")),
        frozenset({"witness_not_ready"}),
    ),
    "authority_lost_before_finalize": (
        "deployment_ready", lambda w, o: _Fault("@deployment", answer=False),
        frozenset({"authority_not_current"}),
    ),
    "witness_unreadable_before_finalize": (
        "deployment_ready", lambda w, o: setattr(w.witness, "read_fault", lambda k, n: None),
        frozenset({"witness_unavailable"}),
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_an_injected_failure_at_each_step_refuses_writes_nothing_further_and_stays_denied(
    name: str, world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    when, inject, expected = SCENARIOS[name]
    request = w.deployment_request()
    controller = w.controller()
    dm = DeploymentMutation(w.exclusive(control_conn), controller, request, w.claim)
    seen: dict[str, Any] = {}

    def apply(found: Any) -> None:
        if isinstance(found, _Fault):
            dm.controller = replace(controller, authority=found)
        seen["writes"], seen["states"] = len(w.witness.writes), _states(w, other_conn)

    if when == BETWEEN:
        assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
        first = Mutation(dm.session, controller, request.scopes[0], w.claim, hold=dm)
        completed = first.run

        def run_then_inject(max_steps: int = 16) -> str:
            state = completed(max_steps)  # the first scope completes, then the fault lands
            apply(inject(w, other_conn))
            return state

        first.run = run_then_inject  # type: ignore[method-assign]
        dm.scope_mutations[first.context.mutation.scope_id] = first
    else:
        while dm.state != when:
            dm.step()
        apply(inject(w, other_conn))
    if isinstance(expected, str):
        assert dm.step() == expected
    else:
        with pytest.raises(ControlRefusal) as refused:
            dm.step()
        assert refused.value.code in expected, refused.value
    # Nothing was written after the fault landed: no witness write and no scope row moved.
    assert len(w.witness.writes) == seen["writes"]
    assert _states(w, other_conn) == seen["states"]
    if when == BETWEEN:
        assert seen["states"][0] == (True, False, 1, 1, None)  # the first scope completed
    if not dm.session.conn.closed:
        dm.session.close()
    w.witness.read_fault = None
    assert dm.state != "completed"
    deployment = _deployment(w, other_conn)
    assert deployment[0] == INCARNATION
    if name != "deployment_reopened_between_scopes":
        assert deployment[1] is True
    assert not any(w.released(other_conn, s) for s in w.scopes)  # no partial ready subset
    head = w.witness.head(HeadKey.deployment(w.deployment))[1]
    d = request.deployment
    assert head != d.head("ready", d.intended.mutation_nonce) or name.endswith("before_finalize")


def test_a_deployment_head_changed_during_a_scope_is_refused_at_its_finalize(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """A deployment head that changes while the last scope runs its own protocol is caught by
    that scope's T3 (no later scope's pre-check would see it): the scope stays denied."""
    w = world
    last = w.scopes[-1]
    controller = w.controller()

    def forge() -> None:
        head = w.witness.head(HeadKey.deployment(w.deployment))[1]
        w.witness.put(replace(head, mutation_nonce="forged"))

    dm = DeploymentMutation(w.exclusive(control_conn), controller, w.deployment_request(), w.claim)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    dm.controller = replace(controller, authority=_Fault(last, forge))
    with pytest.raises(ControlRefusal, match="deployment_head_changed"):
        dm.step()
    dm.session.close()
    assert dm.scope_mutations[last].state != "completed"
    assert scope_state(other_conn, last)[0] is False  # its T3 never ran
    assert _deployment(w, other_conn)[1] is True
    assert not any(w.released(other_conn, s) for s in w.scopes)


# --- RB7 reset and readmission -----------------------------------------------------------------


def _abandon(w: ControlWorld, conn: Connection, scope: str) -> Mutation:
    m = Mutation(w.session(conn, scope), w.controller(), w.context(scope), w.claim)
    m.prepare(), m.write_pending()
    m.session.close()
    return m


def test_rb7_readmits_every_scope_into_a_new_incarnation_from_the_recovery_fence(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    a = w.scopes[0]
    old = _abandon(w, control_conn, a)
    fence = w.exclusive(control_conn)
    nonce = global_deny(fence, w.controller())
    assert nonce is not None
    unfenced = w.deployment_request(next_incarnation=NEW, operation="recover_incarnation")
    with pytest.raises(ControlRefusal, match="open_intent"):  # reconcile abandoned intents first
        DeploymentMutation(fence, w.controller(), unfenced, w.claim, recovery_fence=nonce).deny()
    assert fence_abandoned(fence, w.controller(), a) == "blocked"
    request = w.deployment_request(next_incarnation=NEW, operation="recover_incarnation")
    # ADR-115 §2: RB7 names the exact recovery fence its decision read.
    readmission = DeploymentMutation(fence, w.controller(), request, w.claim,
                                     recovery_fence=nonce)  # fmt: skip
    assert readmission.run() == "completed"
    fence.close()
    # ADR-116: RB7 retires every old scope and readmits new scope IDs, so the deployment reopens
    # on the new incarnation and serves only the new scopes (ADR-115 §5's in-place readmission
    # kept it denied; ADR-114 released every old scope). The retired mirrors move too (the J1
    # foreign key) and stay retired.
    assert _deployment(w, control_conn)[:2] == (NEW, False)
    assert {row(control_conn, "SELECT incarnation FROM j1_contract.control_mirror"
                " WHERE scope_id=%s", s) for s in w.scopes} == {NEW}  # fmt: skip
    assert not any(w.released(other_conn, s) for s in w.scopes)
    assert all(w.released(other_conn, s) for s in request.scope_ids)
    # The old incarnation never serves again: the abandoned controller's late ready write is
    # fenced by ETag, and a single-scope request prepared on the old incarnation is refused.
    key = HeadKey(w.deployment, a)
    late = w.witness.writer().compare_and_set(
        key, old.pending_etag or "", old.context.head("ready", old.pending_nonce or "")
    )
    assert late.state == "precondition_failed"
    stale = Mutation(w.session(control_conn, a), w.controller(), w.context(a), w.claim)
    # ADR-116: the old scope is retired, so its T1 refuses ``scope_retired`` (it was
    # ``deployment_denied`` while the in-place readmission kept the deployment denied).
    with pytest.raises(ControlRefusal, match="scope_retired"):
        stale.prepare()
    stale.session.close()
    # ADR-116: even a restriction of the retired scope on the new incarnation refuses at T1
    # (``scope_retired``; it was ``deployment_denied``): a retired scope is never mutated again.
    current = Mutation(w.session(control_conn, a), w.controller(),
                       w.context(a, old_incarnation=NEW, available=False), w.claim)  # fmt: skip
    with pytest.raises(ControlRefusal, match="scope_retired"):
        current.run()
    current.session.close()
    assert not w.released(other_conn, a)


def test_rb7_readmission_is_refused_without_the_fence_or_a_new_incarnation(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    session = w.exclusive(control_conn)
    request = w.deployment_request(next_incarnation=NEW, operation="recover_incarnation")
    dm = DeploymentMutation(session, w.controller(), request, w.claim)
    with pytest.raises(ControlRefusal, match="recovery_fence_absent"):
        dm.deny()  # the deployment is open: readmission starts only from the recovery fence
    assert _evidence(control_conn, w, dm) == 0
    same = w.deployment_request(operation="recover_incarnation")
    with pytest.raises(ControlRefusal, match="incarnation_change_mismatch"):
        DeploymentMutation(session, w.controller(), same, w.claim).deny()
    moved = w.deployment_request(next_incarnation=NEW)  # an unblock never changes incarnation
    with pytest.raises(ControlRefusal, match="incarnation_change_mismatch"):
        DeploymentMutation(session, w.controller(), moved, w.claim).deny()
    session.close()
    assert _deployment(w, control_conn)[:2] == (INCARNATION, False)
    assert w.witness.writes == []
