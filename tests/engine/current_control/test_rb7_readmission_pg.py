"""G5's faithful RB7 reset and readmission (ADR-116, DEFERRALS D-OPS01-11).

RB7 retires every old scope (retirement evidence, then its blocked head) and readmits new scope
IDs and a new baseline through the per-scope protocol (T1 → create-if-absent pending write → T2 →
ready write → T3) on the new incarnation, recording the lost history and replay. The deployment
reopens only when every new scope matches the one readmission manifest; the release gate then
serves only the new scopes, never a retired one or a partial subset. Every fault between
retirements, between retirement and admission and between new scopes refuses (or stays unknown),
writes nothing further and keeps the deployment denied. Isolated fixture layer over local
PostgreSQL and the in-process test witness: not staging, live or human evidence (D-OPS01-10).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import psycopg
import pytest

from engine.current_control import (
    ABSENT_HEAD,
    HISTORY_LOSS,
    CasResult,
    ControlRefusal,
    DeploymentMutation,
    HeadKey,
    Mutation,
    deployment_evidence_id,
    global_deny,
    readmission_record,
)
from tests.support.current_control import INCARNATION, ControlWorld, row

pytestmark = pytest.mark.pg

Connection = psycopg.Connection[Any]
NEW = "inc-2"
RB7 = "recover_incarnation"


@pytest.fixture
def world(control_conn: Connection) -> ControlWorld:
    return ControlWorld(control_conn, "a", "b", "c")


def _deployment(w: ControlWorld, conn: Connection) -> Any:
    query = ("SELECT active_incarnation, blocked FROM j1_contract.recovery_incarnation"
             " WHERE deployment_id=%s")  # fmt: skip
    return row(conn, query, w.deployment)


def _snapshot(w: ControlWorld, conn: Connection, ids: tuple[str, ...]) -> Any:
    """Every row RB7 may write for ``ids`` (scope, mirror, intents) and the document count."""
    rows = conn.execute(
        b"SELECT s.scope_id, s.control_available, m.incarnation, m.witness_revision,"
        b" m.mutation_nonce, m.pending, m.prepare_generation, m.settled_generation,"
        b" (SELECT array_agg(c.phase ORDER BY c.prepare_generation) FROM"
        b"  j1_contract.control_intent c WHERE c.scope_id = s.scope_id)"
        b" FROM g2_contract.control_scope s LEFT JOIN j1_contract.control_mirror m"
        b" USING (scope_id) WHERE s.scope_id = ANY(%s) ORDER BY 1",
        (list(ids),),
    ).fetchall()
    documents = conn.execute(b"SELECT count(*) FROM j1_contract.document").fetchone()
    conn.rollback()
    return rows, documents


def _retirements(conn: Connection, scope: str) -> int:
    found: int = row(conn, "SELECT count(*) FROM j1_contract.document WHERE record_type ="
                     " 'G5.WitnessEnvelope' AND starts_with(document_id, 'retired-scope:')"
                     " AND body->>'scope_id' = %s", scope)  # fmt: skip
    return found


def _fenced_rb7(w: ControlWorld, conn: Connection, **changes: Any) -> DeploymentMutation:
    session = w.exclusive(conn)
    fence = global_deny(session, w.controller())
    assert fence is not None
    request = w.deployment_request(next_incarnation=NEW, operation=RB7, **changes)
    return DeploymentMutation(session, w.controller(), request, w.claim, recovery_fence=fence)


def _nothing_released(w: ControlWorld, conn: Connection, dm: DeploymentMutation) -> bool:
    return not any(w.released(conn, s) for s in (*w.scopes, *dm.request.scope_ids))


# --- success: retire, admit, reopen; the loss is recorded ---------------------------------------


def test_rb7_retires_every_old_scope_and_serves_only_the_new_scopes(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    dm = _fenced_rb7(w, control_conn)
    request = dm.request
    assert request.retired == tuple(sorted(w.scopes)) and not set(request.scope_ids) & set(w.scopes)
    assert dm.run() == "completed"
    dm.session.close()
    assert _deployment(w, other_conn) == (NEW, False)
    assert w.inventory() == request.scope_ids  # the retired scopes are no longer inventory
    assert not any(w.released(other_conn, s) for s in w.scopes)  # old data is never served
    assert all(w.released(other_conn, s) for s in request.scope_ids)
    for old in w.scopes:  # each old head fenced to blocked, its retirement evidence recorded
        assert w.witness.head(HeadKey(w.deployment, old))[1].phase == "blocked"
        assert _retirements(other_conn, old) == 1
    for new, definition in zip(request.scope_ids, request.definitions, strict=True):
        head = w.witness.head(HeadKey(w.deployment, new))[1]
        assert (head.phase, head.incarnation, head.revision) == ("ready", NEW, 1)
        assert head.coverage_manifest_digest == request.manifest_digest
        assert row(other_conn, "SELECT policy_epoch, review_at, barrier_installed FROM"
                   " g2_contract.control_scope WHERE scope_id=%s", new) == (
            definition.policy_epoch, definition.review_at,
            definition.barrier_installed)  # fmt: skip
    # The explicit loss record: the readmission record names the retired and readmitted scopes
    # and the manifest every new head carries, which states the lost history and replay.
    record = readmission_record(other_conn, w.deployment)
    other_conn.rollback()
    assert record is not None
    assert (record.old_incarnation, record.new_incarnation) == (INCARNATION, NEW)
    assert (record.retired, record.admitted) == (request.retired, request.scope_ids)
    assert record.lost == HISTORY_LOSS == ("history", "replay")
    assert record.manifest_digest == request.manifest_digest
    manifest = json.loads(request.manifest)
    assert manifest["readmission"]["lost"] == ["history", "replay"]
    assert manifest["readmission"]["retired_scope_ids"] == list(request.retired)
    assert manifest["scope_ids"] == list(request.scope_ids)
    # (The frontier of the new incarnation excludes the retired scopes:
    # test_recovery_pg.py::test_after_rb7_the_frontier_counts_only_the_new_incarnations_intents.)


def test_no_scope_is_released_until_the_deployment_reopens(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    """Released only after the finalize: through every step the deployment is denied, and no
    old or new scope (no partial subset) passes the gate's database checks."""
    w = world
    dm = _fenced_rb7(w, control_conn)
    states = []
    while dm.state != "completed":
        states.append(dm.step())
        if dm.state != "completed":
            assert _deployment(w, other_conn) == (INCARNATION, True)
            # The gate's database side (the exclusive session is held, so ask it directly).
            open_rows = row(other_conn, "SELECT count(*) FROM g2_contract.control_scope s JOIN"
                            " j1_contract.recovery_incarnation i ON i.deployment_id=%s"
                            " WHERE s.scope_id = ANY(%s) AND s.control_available AND NOT"
                            " i.blocked", w.deployment,
                            [*w.scopes, *dm.request.scope_ids])  # fmt: skip
            assert open_rows == 0
    assert states == ["denied", "deployment_pending", "scopes_settled", "deployment_ready",
                      "completed"]  # fmt: skip
    dm.session.close()
    assert all(w.released(other_conn, s) for s in dm.request.scope_ids)


# --- refusals before the global deny: nothing is written ----------------------------------------


def _refused_at_deny(dm: DeploymentMutation, conn: Connection, w: ControlWorld) -> ControlRefusal:
    writes = len(w.witness.writes)
    with pytest.raises(ControlRefusal) as refused:
        dm.deny()
    dm.session.close()
    evidence = deployment_evidence_id(w.deployment, dm.request.deployment.mutation.mutation_id)
    assert row(conn, "SELECT count(*) FROM j1_contract.document WHERE document_id=%s",
               evidence) == 0  # fmt: skip
    assert len(w.witness.writes) == writes
    return refused.value


def test_an_rb7_that_reuses_an_old_scope_id_is_refused(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    reused = (w.scopes[0], f"fresh-{w.uid}")
    refusal = _refused_at_deny(_fenced_rb7(w, control_conn, scopes=reused), other_conn, w)
    assert refusal.code == "context_invalid" and "scope_reused" in refusal.detail
    # An ID any other scope already has (here the controller's own operations scope) too.
    taken = _refused_at_deny(_fenced_rb7(w, control_conn, scopes=("ops",)), other_conn, w)
    assert taken.code == "scope_reused"
    assert _deployment(w, other_conn) == (INCARNATION, True)
    assert all(_retirements(other_conn, s) == 0 for s in w.scopes)


def test_a_scope_retired_by_an_earlier_rb7_is_never_readmitted(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    first = _fenced_rb7(w, control_conn)
    assert first.run() == "completed"
    first.session.close()
    session = w.exclusive(control_conn)
    fence = global_deny(session, w.controller())
    back = w.deployment_request(old_incarnation=NEW, next_incarnation="inc-3", operation=RB7,
                                scopes=(w.scopes[0],))  # fmt: skip
    dm = DeploymentMutation(session, w.controller(), back, w.claim, recovery_fence=fence)
    assert _refused_at_deny(dm, other_conn, w).code == "scope_reused"


def test_a_decision_citation_no_registry_holds_is_refused(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    ids = tuple(sorted(f"{s}.{NEW}" for s in w.scopes))
    bad = tuple(w.definition(s, refs=("vr-policy", "vr-unknown")) for s in ids)
    refusal = _refused_at_deny(_fenced_rb7(w, control_conn, definitions=bad), other_conn, w)
    assert refusal.code == "citation_invalid" and "vr-unknown" in refusal.detail


@pytest.mark.parametrize(
    "change, problem",
    [
        ("definition_basis", "definition_mismatch"),
        ("definitions_order", "definitions_mismatch"),
        ("not_an_admission", "not_an_admission"),
        ("retired_unsorted", "retired_not_sorted_unique"),
        ("retirement_in_unblock", "retirement_outside_readmission"),
    ],
)
def test_an_inconsistent_rb7_request_is_refused_before_anything_is_written(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, change: str,
    problem: str,
) -> None:  # fmt: skip
    w = world
    dm = _fenced_rb7(w, control_conn)
    request = dm.request
    if change == "definition_basis":
        bad = replace(request.definitions[0], control_basis_ref="another-basis")
        dm.request = replace(request, definitions=(bad, *request.definitions[1:]))
    elif change == "definitions_order":
        dm.request = replace(request, definitions=request.definitions[::-1])
    elif change == "not_an_admission":
        first = request.scopes[0]
        old = replace(first.mutation, expected_etag="etag-1")
        dm.request = replace(request, scopes=(replace(first, mutation=old), *request.scopes[1:]))
    elif change == "retired_unsorted":
        dm.request = replace(request, retired=request.retired[::-1])
    else:
        unblock = w.deployment_request()
        carrying = replace(unblock, retired=(w.scopes[0],))
        dm = DeploymentMutation(dm.session, w.controller(), carrying, w.claim)
    refusal = _refused_at_deny(dm, other_conn, w)
    assert refusal.code == "context_invalid" and problem in refusal.detail


def test_an_rb7_must_retire_exactly_the_inventory(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    partial = _fenced_rb7(w, control_conn, retired=tuple(sorted(w.scopes))[:2])
    assert _refused_at_deny(partial, other_conn, w).code == "coverage_incomplete"


def test_admission_runs_only_on_an_rb7_hold_and_only_for_an_absent_head(
    world: ControlWorld, control_conn: Connection
) -> None:
    w = world
    dm = _fenced_rb7(w, control_conn)
    context, definition = dm.request.scopes[0], dm.request.definitions[0]
    with pytest.raises(ControlRefusal, match="invalid_mutation"):  # no hold: never a new scope
        Mutation(dm.session, w.controller(), context, w.claim, admit=definition)
    with pytest.raises(ControlRefusal, match="invalid_mutation"):  # an admission needs admit
        Mutation(dm.session, w.controller(), context, w.claim, hold=dm)
    ordinary = w.context(w.scopes[0], old_incarnation=INCARNATION, next_incarnation=NEW)
    with pytest.raises(ControlRefusal, match="invalid_mutation"):  # an existing head is not new
        Mutation(dm.session, w.controller(), ordinary, w.claim, hold=dm,
                 admit=w.definition(w.scopes[0]))  # fmt: skip
    dm.session.close()
    # The witness writer never treats the absent marker as an ETag, and a create never
    # overwrites a head.
    key = HeadKey(w.deployment, w.scopes[0])
    head = w.witness.head(key)[1]
    assert w.witness.writer().compare_and_set(key, ABSENT_HEAD, head).state == (
        "precondition_failed"
    )
    assert w.witness.writer().create_if_absent(key, head).state == "precondition_failed"


def test_an_admission_t1_refuses_a_citation_no_registry_holds(
    world: ControlWorld,
    control_conn: Connection,
    other_conn: Connection,
    pg_cluster: Any,
    control_db: Any,
) -> None:
    """T1 checks the citations again (defence in depth behind the global deny's check): a
    decision corrected between the deny and T1 is no longer current. (ADR-117, flagged: the
    admission now runs only its hold's own definition, so the citation changes in the registry
    instead of in a substituted definition.)"""
    w = world
    use = f"use-{w.uid}"
    with pg_cluster.role_conn(control_db.name, None) as admin:
        for storage in (use, f"fix-{w.uid}"):
            admin.execute(
                b"INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
                b" version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
                b" body_sha256, validator_contract_sha256, validated_at,"
                b" retention_disposition_ref) VALUES (%s, 'F1.UseEvaluation', %s, '', 0, 't1',"
                b" 's1', 1, %s::jsonb, repeat('a', 64), repeat('b', 64), now(), 'retention')",
                (storage, storage, json.dumps({"id": storage, "result": "permit",
                                               "valid_until": "2999-01-01T00:00:00Z"})),
            )  # fmt: skip
            admin.execute(b"INSERT INTO g2_contract.semantic_head VALUES ('s1',"
                          b" 'F1.UseEvaluation', %s, '', %s)", (storage, storage))  # fmt: skip
        admin.commit()
    ids = tuple(sorted(f"{s}.{NEW}" for s in w.scopes))
    # ADR-119 §4 (flagged): the retention citation is the world's fresh one, not the seeded
    # ``CITED_RETENTION``, which predates every fence.
    retain = next(r for r in w.citations() if r.startswith("retain-"))
    defs = tuple(w.definition(i, refs=tuple(sorted((retain, use)))) for i in ids)
    dm = _fenced_rb7(w, control_conn, definitions=defs)
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    with pg_cluster.role_conn(control_db.name, None) as admin:
        admin.execute(b"INSERT INTO g2_contract.record_edge VALUES (%s, %s, 'corrects')",
                      (f"fix-{w.uid}", use))  # fmt: skip
        admin.commit()
    context, definition = dm.request.scopes[0], dm.request.definitions[0]
    admission = Mutation(dm.session, w.controller(), context, w.claim, hold=dm, admit=definition)
    with pytest.raises(ControlRefusal, match="citation_invalid"):
        admission.prepare()
    dm.session.close()
    assert row(other_conn, "SELECT count(*) FROM g2_contract.control_scope WHERE scope_id=%s",
               context.mutation.scope_id) == 0  # fmt: skip


def test_a_written_answer_carrying_the_absent_marker_is_unknown(world: ControlWorld) -> None:
    w = world

    class Marker:
        def compare_and_set(self, key: HeadKey, expected: str, envelope: Any) -> CasResult:
            return CasResult("written", ABSENT_HEAD)

        def create_if_absent(self, key: HeadKey, envelope: Any) -> CasResult:
            return CasResult("written", ABSENT_HEAD)

    controller = w.controller(writer=Marker())
    head = w.witness.head(HeadKey.deployment(w.deployment))[1]
    for expected in (ABSENT_HEAD, "etag"):
        assert controller.cas(head.key, expected, head).state == "unknown"


# --- faults at each step: refused, nothing written further, still denied ------------------------


def _forge(conn: Connection, query: str, *params: object) -> None:
    conn.execute(query.encode(), params or None)
    conn.commit()


def _put(w: ControlWorld, key: HeadKey, **changes: Any) -> None:
    w.witness.put(replace(w.witness.head(key)[1], **changes))


def _authority_lost(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    w.authority.answer = False


def _deployment_head_changed(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    _put(w, HeadKey.deployment(w.deployment), mutation_nonce="forged")


def _recorded_head_changed(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    _forge(o, "UPDATE j1_contract.recovery_incarnation SET witness_etag='forged'"
           " WHERE deployment_id=%s", w.deployment)  # fmt: skip


def _session_lost(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    dm.session.conn.close()


def _new_id_taken(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    _forge(o, "INSERT INTO g2_contract.control_scope (scope_id, policy_epoch, control_basis_ref,"
           " review_at) VALUES (%s, 0, 'basis', now())", dm.request.scope_ids[1])  # fmt: skip


def _retired_reopened(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    _forge(o, "UPDATE g2_contract.control_scope SET control_available=true WHERE scope_id=%s",
           dm.request.retired[0])  # fmt: skip


def _retired_head_changed(w: ControlWorld, o: Connection, dm: DeploymentMutation) -> None:
    _put(w, HeadKey(w.deployment, dm.request.retired[-1]), phase="pending")


AFTER_RETIRE, BEFORE_ADMIT, BETWEEN_NEW, BEFORE_FINALIZE = (
    "after_first_retirement", "between_retire_and_admit", "between_new_scopes",
    "before_finalize",
)  # fmt: skip
Inject = Callable[[ControlWorld, Connection, DeploymentMutation], None]
FAULTS: dict[str, tuple[str, Inject, frozenset[str]]] = {
    "authority_lost_between_retirements": (AFTER_RETIRE, _authority_lost,
                                           frozenset({"authority_not_current"})),
    "deployment_head_changed_between_retirements": (
        AFTER_RETIRE, _deployment_head_changed, frozenset({"deployment_head_changed"})),
    "recorded_head_changed_between_retirements": (
        AFTER_RETIRE, _recorded_head_changed, frozenset({"deployment_not_held"})),
    "session_lost_between_retirements": (AFTER_RETIRE, _session_lost,
                                         frozenset({"session_lost"})),
    "authority_lost_between_retire_and_admit": (
        BEFORE_ADMIT, _authority_lost, frozenset({"authority_not_current"})),
    "deployment_head_changed_between_retire_and_admit": (
        BEFORE_ADMIT, _deployment_head_changed, frozenset({"deployment_head_changed"})),
    "recorded_head_changed_between_retire_and_admit": (
        BEFORE_ADMIT, _recorded_head_changed, frozenset({"deployment_not_held"})),
    "session_lost_between_retire_and_admit": (
        BEFORE_ADMIT, _session_lost, frozenset({"session_lost", "prepare_not_committed"})),
    "authority_lost_between_new_scopes": (BETWEEN_NEW, _authority_lost,
                                          frozenset({"authority_not_current"})),
    "deployment_head_changed_between_new_scopes": (
        BETWEEN_NEW, _deployment_head_changed, frozenset({"deployment_head_changed"})),
    "new_scope_id_taken_between_new_scopes": (BETWEEN_NEW, _new_id_taken,
                                              frozenset({"scope_reused"})),
    "session_lost_between_new_scopes": (
        BETWEEN_NEW, _session_lost, frozenset({"session_lost", "prepare_not_committed"})),
    "retired_scope_reopened_before_finalize": (
        BEFORE_FINALIZE, _retired_reopened, frozenset({"coverage_mismatch"})),
    "retired_head_changed_before_finalize": (
        BEFORE_FINALIZE, _retired_head_changed, frozenset({"coverage_mismatch"})),
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(FAULTS))
def test_a_fault_at_each_rb7_step_refuses_writes_nothing_further_and_stays_denied(
    name: str, world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    when, inject, expected = FAULTS[name]
    dm = _fenced_rb7(w, control_conn)
    ids = (*w.scopes, *dm.request.scope_ids)
    seen: dict[str, Any] = {}

    def fault() -> None:
        inject(w, other_conn, dm)
        seen["writes"], seen["rows"] = len(w.witness.writes), _snapshot(w, other_conn, ids)

    retire, mutations = dm._retire, dm.scope_mutations

    def retire_then(scope: str) -> str:
        state = retire(scope)
        if when == AFTER_RETIRE and scope == dm.request.retired[0]:
            fault()
        if when == BEFORE_ADMIT and scope == dm.request.retired[-1]:
            fault()
        return state

    dm._retire = retire_then  # type: ignore[method-assign]
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    if when == BETWEEN_NEW:
        first = Mutation(dm.session, dm.controller, dm.request.scopes[0], w.claim, hold=dm,
                         admit=dm.request.definitions[0])  # fmt: skip
        completed = first.run

        def run_then_fault(max_steps: int = 16) -> str:
            state = completed(max_steps)
            fault()
            return state

        first.run = run_then_fault  # type: ignore[method-assign]
        mutations[first.context.mutation.scope_id] = first
    if when == BEFORE_FINALIZE:
        while dm.state != "deployment_ready":
            dm.step()
        fault()
    with pytest.raises(ControlRefusal) as refused:
        dm.step()
    assert refused.value.code in expected, refused.value
    # Nothing was written after the fault: no witness write, no scope, mirror, intent or document.
    assert len(w.witness.writes) == seen["writes"]
    assert _snapshot(w, other_conn, ids) == seen["rows"]
    if not dm.session.conn.closed:
        dm.session.close()
    assert dm.state != "completed"
    assert _deployment(w, other_conn)[0] == INCARNATION and _deployment(w, other_conn)[1]
    w.authority.answer = True
    assert _nothing_released(w, other_conn, dm)  # no old scope and no partial new subset


# --- lost acknowledgements and replay -------------------------------------------------------------


@pytest.mark.parametrize("fault", ["lose", "drop", "delay"])
def test_a_lost_retirement_write_is_resumed_in_the_session(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, fault: str
) -> None:
    w = world
    dm = _fenced_rb7(w, control_conn)
    first = dm.request.retired[0]
    assert [dm.step(), dm.step()] == ["denied", "deployment_pending"]
    getattr(w.witness, f"{fault}_next")()
    assert dm.step() == "retire_unknown"
    assert _retirements(other_conn, first) == 1  # retired from its evidence, before the write
    assert first not in w.inventory()
    assert _nothing_released(w, other_conn, dm)
    if fault == "delay":
        w.witness.land_delayed()  # the delayed write lands late: the resume reads it as ours
    assert dm.run() == "completed"
    dm.session.close()
    writes = [k for k, _, _ in w.witness.writes if k == HeadKey(w.deployment, first)]
    # Lost or delayed: our write landed once and the resume recorded it; dropped: written again
    # with its own new evidence.
    assert (len(writes), _retirements(other_conn, first)) == ((1, 2) if fault == "drop" else (1, 1))
    assert _deployment(w, other_conn) == (NEW, False)
    assert not w.released(other_conn, first)


@pytest.mark.parametrize("fault", ["lose", "drop", "delay"])
def test_a_lost_create_answer_is_resumed_and_counted_once(
    world: ControlWorld, control_conn: Connection, other_conn: Connection, fault: str
) -> None:
    w = world
    dm = _fenced_rb7(w, control_conn)
    new = dm.request.scope_ids[0]
    retire = dm._retire

    def retire_then(scope: str) -> str:
        state = retire(scope)
        if scope == dm.request.retired[-1]:
            getattr(w.witness, f"{fault}_next")()  # the first admission's create-if-absent
        return state

    dm._retire = retire_then  # type: ignore[method-assign]
    assert [dm.step(), dm.step(), dm.step()] == ["denied", "deployment_pending", "pending_unknown"]
    assert _nothing_released(w, other_conn, dm)
    if fault == "delay":
        w.witness.land_delayed()
    assert dm.run() == "completed"
    dm.session.close()
    assert row(other_conn, "SELECT prepare_generation, settled_generation FROM"
               " j1_contract.control_mirror WHERE scope_id=%s", new) == (1, 1)  # fmt: skip
    creates = [e for k, _, e in w.witness.writes if k == HeadKey(w.deployment, new)]
    assert [e.phase for e in creates] == ["pending", "ready"]  # the create landed exactly once
    assert w.released(other_conn, new)


def test_a_completed_rb7_is_never_replayed(
    world: ControlWorld, control_conn: Connection, other_conn: Connection
) -> None:
    w = world
    dm = _fenced_rb7(w, control_conn)
    assert dm.run() == "completed"
    with pytest.raises(ControlRefusal, match=r"already_prepared|revision_conflict"):
        DeploymentMutation(dm.session, w.controller(), dm.request, w.claim,
                           recovery_fence=dm.recovery_fence).deny()  # fmt: skip
    dm.session.close()
    assert _deployment(w, other_conn) == (NEW, False)
    assert not any(w.released(other_conn, s) for s in w.scopes)
