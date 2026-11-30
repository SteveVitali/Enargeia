"""Every protocol step rechecks the current epoch, the controller's G4 claim and the budget.

G5 ``request_context.live_continuation`` and the OPS01 contract: a changed policy epoch or
current snapshot, a lost lease or fence, a cancelled generation, a released reservation or an
exhausted root budget injected before T1, the pending write, T2, the ready write or T3 refuses
that step inside its own transaction. Nothing external is written at that step, the durable
state does not move and the scope stays denied (no partial or shortcut success). The policy
epoch has no field in the G5 request, so its baseline is the scope row T1 locks (ADR-113 §2): a
change before T1 is simply T1's baseline, and T1 itself holds the row lock.
"""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from engine.current_control import ControlRefusal, Mutation
from engine.execution.vocabulary import BUDGET_DIMENSIONS
from tests.support.current_control import OPS_SCOPE, Connection, ControlWorld, row, scope_state

pytestmark = pytest.mark.pg

STEPS = ("T1", "pending", "T2", "ready", "T3")


def _to(m: Mutation, step: str) -> None:
    """Drive ``m`` to just before ``step``."""
    for done, call in (("pending", m.prepare), ("T2", m.write_pending), ("ready", m.apply),
                       ("T3", m.write_ready)):  # fmt: skip
        if STEPS.index(step) < STEPS.index(done):
            return
        call()


def _run(m: Mutation, step: str) -> object:
    return {"T1": m.prepare, "pending": m.write_pending, "T2": m.apply, "ready": m.write_ready,
            "T3": m.finalize}[step]()  # fmt: skip


def _commit(conn: Connection, query: str, *params: object) -> None:
    conn.execute(query.encode(), params or None)
    conn.commit()


def _epoch(w: ControlWorld, conn: Connection) -> None:
    _commit(conn, "UPDATE g2_contract.control_scope SET policy_epoch=policy_epoch+1"
            " WHERE scope_id=%s", w.scopes[0])  # fmt: skip


def _fence(w: ControlWorld, conn: Connection) -> None:  # another holder took the lease
    _commit(conn, "UPDATE j1_contract.lease_scope SET fence=fence+1 WHERE scope_id=%s"
            " AND current_job_id=%s", OPS_SCOPE, w.root_job)  # fmt: skip


def _lease(w: ControlWorld, conn: Connection) -> None:
    _commit(conn, "UPDATE j1_contract.lease_scope SET lease_until=clock_timestamp()"
            " - interval '1 second' WHERE scope_id=%s AND current_job_id=%s",
            OPS_SCOPE, w.root_job)  # fmt: skip


def _cancel(w: ControlWorld, conn: Connection) -> None:
    _commit(conn, "UPDATE j1_contract.cancellation_scope SET generation=generation+1"
            " WHERE cancellation_scope_id=(SELECT cancellation_scope_id FROM j1_contract.job"
            " WHERE job_id=%s)", w.root_job)  # fmt: skip


def _budget(w: ControlWorld, conn: Connection) -> None:  # another consumer spent the rest
    limits = row(conn, "SELECT d.body FROM j1_contract.root_budget r JOIN j1_contract.document d"
                 " ON d.document_id = r.approved_limits_id WHERE r.ledger_id=%s",
                 w.ledger)  # fmt: skip
    left = {**{n: limits[n] for n in BUDGET_DIMENSIONS}, "cash_minor_units": None}
    left["attempts"] -= 1  # the controller's own attempt stays reserved
    _commit(conn, "UPDATE j1_contract.root_budget SET cumulative_spent=%s::jsonb"
            " WHERE ledger_id=%s", json.dumps(left), w.ledger)  # fmt: skip


def _reservation(w: ControlWorld, conn: Connection) -> None:  # the attempt was settled elsewhere
    _commit(conn, "UPDATE j1_contract.root_budget SET outstanding_reserved='{}'::jsonb"
            " WHERE ledger_id=%s", w.ledger)  # fmt: skip


def _snapshot(w: ControlWorld, conn: Connection) -> None:  # the current snapshot changed
    _commit(conn, "UPDATE j1_contract.control_mirror SET snapshot_digest=%s WHERE scope_id=%s",
            "f" * 64, w.scopes[0])  # fmt: skip


FAULTS: dict[str, tuple[Callable[[ControlWorld, Connection], None], str]] = {
    "epoch": (_epoch, "policy_epoch_changed"),
    "fence": (_fence, "stale_fence"),
    "lease": (_lease, "lease_expired"),
    "cancel": (_cancel, "cancelled"),
    "budget": (_budget, "budget_exhausted"),
    "reservation": (_reservation, "reservation_absent"),
    "snapshot": (_snapshot, "mirror_mismatch"),
}
CASES = [
    (step, fault)
    for step in STEPS
    for fault in FAULTS
    if step != "T1" or fault not in ("epoch", "snapshot")  # T1 reads both as its baseline
]


@pytest.mark.parametrize(("step", "fault"), CASES)
def test_each_step_refuses_an_injected_change_and_stays_denied(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection,
    step: str, fault: str,
) -> None:  # fmt: skip
    w, scope = control_world, control_world.scopes[0]
    m = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
    _to(m, step)
    before, writes, state = scope_state(other_conn, scope), len(w.witness.writes), m.state
    inject, code = FAULTS[fault]
    inject(w, other_conn)
    with pytest.raises(ControlRefusal) as refused:
        _run(m, step)
    assert refused.value.code == code
    assert len(w.witness.writes) == writes  # nothing external at the refused step
    after = scope_state(other_conn, scope)
    assert after[0] is False and after[1:] == before[1:]  # denied; the durable state did not move
    assert m.state == state
    if step == "T1":
        assert after == (False, False, 0, 0, None)  # nothing was written at all


def test_a_restriction_can_never_intend_availability(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    """G5 T3 sets the *intended* state: a restrict/revoke request whose intended state is
    available is refused before T1 (``operation_state_mismatch``)."""
    w, scope = control_world, control_world.scopes[0]
    for operation in ("restrict", "revoke"):
        ctx = w.context(scope, operation=operation, available=True)
        assert "operation_state_mismatch" in ctx.problems(w.clock())
        m = Mutation(w.session(control_conn, scope), w.controller(), ctx, w.claim)
        with pytest.raises(ControlRefusal, match="operation_state_mismatch"):
            m.prepare()
        m.session.close()
    assert scope_state(control_conn, scope) == (False, False, 0, 0, None)
    assert w.context(scope, operation="revoke", available=False).problems(w.clock()) == []


def test_written_heads_carry_the_fingerprinted_intended_nonce(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    """The pending and ready heads carry exactly the intended envelope's ``mutation_nonce``,
    which the request fingerprint covers; T1 refuses a nonce the current head already has."""
    w, scope = control_world, control_world.scopes[0]
    ctx = w.context(scope)
    m = Mutation(w.session(control_conn, scope), w.controller(), ctx, w.claim)
    assert m.run() == "completed"
    nonces = {e.mutation_nonce for k, _, e in w.witness.writes if k == m.key}
    assert nonces == {ctx.intended.mutation_nonce}
    assert row(control_conn, "SELECT mutation_nonce FROM j1_contract.control_mirror"
               " WHERE scope_id=%s", scope) == ctx.intended.mutation_nonce  # fmt: skip
    m.session.close()
    reused = w.context(scope, nonce=ctx.intended.mutation_nonce)
    again = Mutation(w.session(control_conn, scope), w.controller(), reused, w.claim)
    with pytest.raises(ControlRefusal, match="nonce_reused"):
        again.prepare()


def test_a_repeated_finalization_rechecks_the_global_deny(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """A completed repeat rechecks ``recovery_incarnation.blocked`` exactly like T3."""
    w, scope = control_world, control_world.scopes[0]
    m = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
    assert m.run() == "completed"
    _commit(other_conn, "UPDATE j1_contract.recovery_incarnation SET blocked=true"
            " WHERE deployment_id=%s", w.deployment)  # fmt: skip
    with pytest.raises(ControlRefusal, match="deployment_denied"):
        m.finalize()


def test_t1_answers_authority_before_any_intent_answer(
    control_world: ControlWorld, control_conn: Connection
) -> None:
    """G5 order: authenticate first. A caller whose authority is not current learns nothing
    about an existing intent of the same identity (no ``already_prepared``/``open_intent``)."""
    w, scope = control_world, control_world.scopes[0]
    first = Mutation(w.session(control_conn, scope), w.controller(),
                     w.context(scope, mutation_id="m-x", nonce="n-x"), w.claim)  # fmt: skip
    first.prepare()
    first.session.close()
    w.authority.answer = False
    for ctx in (w.context(scope, mutation_id="m-x", nonce="n-x"), w.context(scope)):
        m = Mutation(w.session(control_conn, scope), w.controller(), ctx, w.claim)
        with pytest.raises(ControlRefusal, match="authority_not_current"):
            m.prepare()
        m.session.close()


def test_t1_itself_denies_an_available_scope_before_any_external_write(
    control_world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """On an *available* scope, T1's own commit sets ``control_available`` false (the seeded
    scopes start denied, which would hide a T1 that leaves it unchanged)."""
    w, scope = control_world, control_world.scopes[0]
    first = Mutation(w.session(control_conn, scope), w.controller(), w.context(scope), w.claim)
    assert first.run() == "completed"
    first.session.close()
    assert scope_state(other_conn, scope)[0] is True
    revoke = Mutation(w.session(control_conn, scope), w.controller(),
                      w.context(scope, operation="revoke", available=False), w.claim)  # fmt: skip
    writes = len(w.witness.writes)
    assert revoke.prepare() == "DB_prepare_denied"
    assert len(w.witness.writes) == writes
    assert scope_state(other_conn, scope) == (False, True, 2, 1, "DB_prepare_denied")
