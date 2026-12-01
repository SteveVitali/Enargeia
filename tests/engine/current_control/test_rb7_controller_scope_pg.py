"""RB7 keeps the controller's own budget scope and gives it a fresh baseline (ADR-118 §1).

The controller's original root budget lives in its own scope and runs every later recovery (G5
``loss_or_expiry``: no fresh budget), so RB7 never retires it (ADR-117 §1). G5 still forbids
using a lost-context abandoned intent for selective continuity and RB7 restores no old data for
service, so:

* RB7's global deny refuses while that scope has an open intent (``open_intent``), and refuses a
  request that does not keep it (``coverage_incomplete``);
* RB7 rebaselines it in the same run: T1 resets its control row from a ``ScopeDefinition`` citing
  current decisions with its policy epoch advanced, then pending → T2 → ready → T3 on the new
  incarnation, so the new incarnation never serves its pre-loss control state;
* afterwards a request naming the old incarnation is refused, and the readmission record names
  it as kept.

One database per test: the controller's scope is mirrored by exactly one deployment per database.
Isolated fixture layer over local PostgreSQL and the in-process test witness (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    fence_abandoned,
    global_deny,
    readmission_record,
    scope_retired,
)
from tests.support.current_control import INCARNATION, OPS_SCOPE, ControlWorld, row, scope_state
from tests.support.postgres import RowSecurityDb

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"


@pytest.fixture
def control_db(control_db_factory: Callable[[], RowSecurityDb]) -> RowSecurityDb:
    """One database per test: the controller's own scope is mirrored by one deployment."""
    return control_db_factory()


def _code(run: Callable[[], Any]) -> str:
    try:
        return f"ok:{run()}"
    except ControlRefusal as refusal:
        return refusal.code


def _mirror_ops(w: ControlWorld, conn: Connection) -> None:
    """Make the controller's own scope part of this deployment's inventory, with a ready head."""
    head = w.witness.head(HeadKey(w.deployment, w.scopes[0]))[1]
    w.witness.put(replace(head, scope_id=OPS_SCOPE, mutation_nonce="n-ops"))
    conn.execute(
        b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, %s, 'n-ops', %s, %s, false,"
        b" 0, 0)",
        (OPS_SCOPE, w.deployment, INCARNATION, head.revision, head.snapshot_digest,
         head.coverage_manifest_digest),
    )  # fmt: skip
    conn.commit()


def _control_row(conn: Connection, scope: str) -> Any:
    return row(conn, "SELECT policy_epoch, control_basis_ref, review_at, barrier_installed"
               " FROM g2_contract.control_scope WHERE scope_id=%s", scope)  # fmt: skip


def test_rb7_never_retires_the_controllers_own_budget_scope(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """The controller's original root budget lives in its own scope and runs every later
    recovery (G5: no fresh budget), so RB7 keeps it: it is not retired, and naming it refuses.
    (Moved from ``test_rb7_resumption_pg.py``, whose module-wide database holds earlier tests'
    root jobs in the controller scope under other ledgers: pre-loss work, ADR-120 §1.)"""
    w = ControlWorld(control_conn, "a", "b", "c")
    _mirror_ops(w, control_conn)
    assert OPS_SCOPE in w.inventory()

    def rb7(**changes: Any) -> DeploymentMutation:
        session = w.exclusive(connect_writer())
        fence = global_deny(session, w.controller())
        assert fence is not None
        request = w.deployment_request(operation=RB7, next_incarnation=NEW, **changes)
        return DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)

    # ADR-118 §1 (flagged): a request retiring it keeps nothing (else it is ``scope_reused``).
    named = rb7(retired=tuple(sorted((*w.scopes, OPS_SCOPE))), kept=())
    assert _code(named.deny) == "controller_scope"
    named.session.close()
    dm = rb7()
    assert OPS_SCOPE not in dm.request.retired
    assert dm.run() == "completed"
    dm.session.close()
    assert not scope_retired(other_conn, OPS_SCOPE)
    other_conn.rollback()
    assert row(other_conn, "SELECT incarnation FROM j1_contract.control_mirror WHERE"
               " scope_id=%s", OPS_SCOPE) == NEW  # fmt: skip
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None and OPS_SCOPE not in (*record.retired, *record.admitted)
    assert record.kept == (OPS_SCOPE,)  # ADR-118 §1: kept and rebaselined


def test_an_open_controller_intent_refuses_rb7_and_the_scope_is_rebaselined_not_reopened(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """Review round 4, MAJOR 1 / audit F2: the controller scope had an abandoned open intent
    (its session lost after the pending write). RB7 completed and an ordinary unblock then
    released the scope's pre-loss state on the new incarnation. Now the deny refuses while the
    intent is open, the request must keep the scope, and RB7 gives it a fresh baseline."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    assert w.released(other_conn, OPS_SCOPE)  # served before the loss
    before = _control_row(other_conn, OPS_SCOPE)
    conn = connect_writer()
    restrict = w.context(OPS_SCOPE, operation="restrict", available=False)
    lost = Mutation(w.session(conn, OPS_SCOPE), w.controller(), restrict, w.claim)
    assert [lost.step(), lost.step()] == ["DB_prepare_denied", "witness_pending"]
    conn.close()  # the session is lost: an open intent on the controller scope, context lost
    assert scope_state(other_conn, OPS_SCOPE)[4] is not None
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    writes = len(w.witness.writes)
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    assert request.kept == (OPS_SCOPE,) and OPS_SCOPE not in request.retired
    keeping = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert (_code(keeping.deny), keeping.state) == ("open_intent", "new")
    old_style = w.deployment_request(next_incarnation=NEW, operation=RB7, kept=())
    dropping = DeploymentMutation(session, w.controller(), old_style, w.claim,
                                  recovery_fence=fence)  # fmt: skip
    assert (_code(dropping.deny), dropping.state) == ("coverage_incomplete", "new")
    assert len(w.witness.writes) == writes  # nothing written by either refusal
    # The new custodian fences the abandoned intent; an ordinary unblock of the old scope is
    # refused (the deployment is denied), and only RB7 moves.
    assert fence_abandoned(session, w.controller(), OPS_SCOPE) == "blocked"
    session.close()
    conn2 = connect_writer()
    unblock = Mutation(w.session(conn2, OPS_SCOPE), w.controller(), w.context(OPS_SCOPE), w.claim)
    assert _code(unblock.run) == "deployment_denied"
    conn2.close()
    session = w.exclusive(connect_writer())
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    kept = next(d for d in request.definitions if d.scope_id == OPS_SCOPE)
    context = next(c for c in request.scopes if c.mutation.scope_id == OPS_SCOPE)
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert dm.run() == "completed"
    session.close()
    # The fresh baseline: its control row is the definition's (epoch advanced), its mirror and
    # head are the rebaseline's ready head on the new incarnation, never the pre-loss head.
    assert _control_row(other_conn, OPS_SCOPE) == (
        kept.policy_epoch,
        kept.control_basis_ref,
        kept.review_at,
        kept.barrier_installed,
    )
    assert kept.policy_epoch == before[0] + 1
    ready = context.head("ready", context.intended.mutation_nonce)
    assert w.witness.head(HeadKey(w.deployment, OPS_SCOPE))[1] == ready
    assert row(other_conn, "SELECT incarnation, witness_revision, mutation_nonce, snapshot_digest,"
               " coverage_digest, pending FROM j1_contract.control_mirror WHERE scope_id=%s",
               OPS_SCOPE) == (NEW, ready.revision, ready.mutation_nonce, ready.snapshot_digest,
                              request.manifest_digest, False)  # fmt: skip
    assert not scope_retired(other_conn, OPS_SCOPE)
    other_conn.rollback()
    assert w.released(other_conn, OPS_SCOPE)  # served again only from its fresh baseline
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None
    assert (record.kept, OPS_SCOPE in record.admitted) == ((OPS_SCOPE,), False)
    # Nothing names the pre-loss incarnation any more: an unblock citing it is refused.
    conn3 = connect_writer()
    stale = Mutation(w.session(conn3, OPS_SCOPE), w.controller(), w.context(OPS_SCOPE), w.claim)
    assert _code(stale.run) == "revision_conflict"
    conn3.close()


def test_the_kept_scope_needs_an_advanced_epoch_at_the_deny(
    control_conn: Connection, connect_writer: Callable[[], Connection], other_conn: Connection
) -> None:
    """A kept scope's definition must advance its policy epoch, and its context must be over the
    scope's mirrored head: both refused at the deny, before anything is written (a baseline
    reusing an epoch could match pre-loss consumer state)."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    epoch = _control_row(other_conn, OPS_SCOPE)[0]
    kept = w.kept_definition(OPS_SCOPE, policy_epoch=epoch)
    flat = w.deployment_request(next_incarnation=NEW, operation=RB7, definitions=(kept,))
    dm = DeploymentMutation(session, w.controller(), flat, w.claim, recovery_fence=fence)
    writes = len(w.witness.writes)
    assert (_code(dm.deny), dm.state, len(w.witness.writes)) == (
        "policy_epoch_not_advanced", "new", writes)  # fmt: skip
    # The kept scope's expected head is its mirror's, checked at the deny too.
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    control_conn.execute(
        b"UPDATE j1_contract.control_mirror SET witness_revision = witness_revision + 1"
        b" WHERE scope_id=%s", (OPS_SCOPE,))  # fmt: skip
    control_conn.commit()
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert (_code(dm.deny), dm.state, len(w.witness.writes)) == (
        "revision_conflict", "new", writes)  # fmt: skip
    session.close()


@pytest.mark.parametrize("change", ["epoch", "citation"])
def test_the_kept_scopes_t1_rechecks_its_epoch_and_citations_under_its_row_lock(
    pg_cluster: Any, control_db: RowSecurityDb, control_conn: Connection,
    connect_writer: Callable[[], Connection], other_conn: Connection, change: str,
) -> None:  # fmt: skip
    """The epoch moves, or the kept scope's own cited decision is superseded, between the deny
    and the kept scope's T1 (after the admissions before it): T1 refuses under the scope's row
    lock, rolls back, and the deployment stays denied."""
    w = ControlWorld(control_conn, "a")
    _mirror_ops(w, control_conn)
    cited, successor = f"ops-cite-{w.uid}", f"ops-succ-{w.uid}"
    body = {"id": cited, "result": "permit", "valid_until": "2999-01-01T00:00:00Z"}
    with pg_cluster.role_conn(control_db.name, None) as admin:
        for storage, revision in ((cited, 0), (successor, 1)):
            admin.execute(
                b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
                b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
                b" body_sha256, validator_contract_sha256, validated_at,"
                b" retention_disposition_ref) VALUES (%s, 'F1.UseEvaluation', %s, '', %s, 't1',"
                b" 's1', 1, %s::jsonb, repeat('a', 64), repeat('b', 64), now(), 'retention')",
                (storage, cited, revision, json.dumps(body)),
            )
            if storage == cited:
                admin.execute(
                    b"INSERT INTO g2_contract.semantic_head VALUES ('s1', 'F1.UseEvaluation',"
                    b" %s, '', %s)", (cited, cited))  # fmt: skip
        admin.commit()
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    kept = w.kept_definition(OPS_SCOPE, refs=(cited,))
    request = w.deployment_request(next_incarnation=NEW, operation=RB7, definitions=(kept,))
    dm = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    with pg_cluster.role_conn(control_db.name, None) as admin:
        if change == "epoch":
            admin.execute(b"UPDATE g2_contract.control_scope SET policy_epoch=%s"
                          b" WHERE scope_id=%s", (kept.policy_epoch, OPS_SCOPE))  # fmt: skip
        else:
            admin.execute(b"UPDATE g2_contract.semantic_head SET storage_id=%s"
                          b" WHERE object_id=%s", (successor, cited))  # fmt: skip
            admin.execute(b"INSERT INTO g2_contract.record_edge VALUES (%s, %s, 'supersedes')",
                          (successor, cited))  # fmt: skip
        admin.commit()
    expected = "policy_epoch_not_advanced" if change == "epoch" else "citation_invalid"
    assert _code(dm.step) == expected
    admitted = [s for s in request.scope_ids if s != OPS_SCOPE]
    assert dm.scope_mutations[admitted[0]].state == "completed"  # the refusal is the kept T1's
    assert dm.scope_mutations[OPS_SCOPE].state == "new"
    assert scope_state(other_conn, OPS_SCOPE)[4] is None  # T1 rolled back: no intent
    assert not w.released(other_conn, OPS_SCOPE)
    session.close()


def test_only_the_rb7_hold_rebaselines_and_only_the_scope_it_keeps(
    control_conn: Connection, connect_writer: Callable[[], Connection]
) -> None:
    """A definition over an existing scope's head is a rebaseline only for a scope the RB7 hold
    keeps (refused at construction, before any database work); and the hold keeps exactly the
    controller's own scope (a request keeping a data scope is ``coverage_incomplete``)."""
    w = ControlWorld(control_conn, "a", "b")
    _mirror_ops(w, control_conn)
    session = w.exclusive(connect_writer())
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7)
    hold = DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)
    ops = next(c for c in request.scopes if c.mutation.scope_id == OPS_SCOPE)
    unkept = replace(request, kept=())  # the same contexts, but nothing kept
    other = DeploymentMutation(session, w.controller(), unkept, w.claim, recovery_fence=fence)
    definition = other.admission(OPS_SCOPE)
    assert definition is not None and not other.rebaselines(OPS_SCOPE)
    with pytest.raises(ControlRefusal) as refused:
        Mutation(session, w.controller(), ops, w.claim, hold=other, admit=definition)
    assert refused.value.code == "invalid_mutation"
    assert (
        hold.rebaselines(OPS_SCOPE)
        and Mutation(
            session, w.controller(), ops, w.claim, hold=hold, admit=hold.admission(OPS_SCOPE)
        ).rebaseline
    )
    keeps_data = w.deployment_request(
        next_incarnation=NEW, operation=RB7, retired=w.scopes[1:], kept=(w.scopes[0], OPS_SCOPE)
    )
    assert keeps_data.problems(w.clock()) == []
    # The request itself: kept scopes are a sorted subset of its scopes, each over its current
    # head; only RB7 keeps.
    now = w.clock()
    admitted = next(s for s in request.scope_ids if s != OPS_SCOPE)
    assert "kept_not_sorted_subset" in replace(request, kept=("zz",)).problems(now)
    assert f"not_a_rebaseline:{admitted}" in replace(
        request, kept=(admitted, OPS_SCOPE)).problems(now)  # fmt: skip
    plain = w.deployment_request()
    assert "retirement_outside_readmission" in replace(plain, kept=plain.scope_ids[:1]).problems(
        now
    )
    dm = DeploymentMutation(session, w.controller(), keeps_data, w.claim, recovery_fence=fence)
    assert (_code(dm.deny), dm.state) == ("coverage_incomplete", "new")
    session.close()
