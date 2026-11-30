"""ARCH-C16 barriers through the mounted HTTP routes over the real controller (PostgreSQL).

Every read and command enters the same shared handlers the browser uses; the controller and the
in-process witness are the only current-control authority. A control command drives the whole G5
protocol; an unknown witness answer stays denied and is reported as ``outcome_unknown``; a refusal
before the durable denial is a typed Problem and writes nothing.
"""

from __future__ import annotations

import json

import pytest

from tests.support.current_control import scope_state
from tests.support.operations import request_ref

pytestmark = pytest.mark.pg


def _control(world, scope, operation="unblock", available=True, **changes):
    changes.setdefault("actor", world.context.principal_id)
    context = world.control.context(scope, operation=operation, available=available, **changes)
    world.requests.put(context)
    return {"target_ref": request_ref(context).wire(), "checkpoint_ref": None, "basis_refs": []}


def test_the_barrier_list_and_inspection_show_current_control(operations_world):
    a, b = operations_world.scopes
    page = operations_world.json("/v1/engine/barriers")
    assert [item["id"] for item in page["items"]] == [a, b]
    # Never-controlled scopes: obligations and installation time are declared unknown.
    assert page["completeness"] == "partial" and page["policy_epoch"] == "7"
    assert page["omission_codes"] == [
        "barrier_installed_at_unknown", "required_obligations_unavailable",
    ]  # fmt: skip
    inspected = operations_world.json(f"/v1/engine/barriers/{a}")
    state = inspected["state"]
    assert state["lifecycle"] == "denied"
    actions = {x["operation_id"]: x for x in state["actions"]}
    assert actions["arch_c16_5"]["state"] == "available"
    assert actions["arch_c16_4"] == {
        "operation_id": "arch_c16_4", "state": "unsupported",
        "reason_code": "impact_provider_unavailable", "prerequisite_refs": [],
        "owner_role": "semantic impact provider", "precondition_operation_id": None,
    }  # fmt: skip
    assert "impact_unavailable" in state["omissions"]
    assert "recovery_floor_absent" in state["omissions"]
    assert inspected["document"]["current_generation"] == 0
    assert inspected["document"]["reopen_eligible"] is True
    assert operations_world.json(f"/v1/engine/barriers/{a}/history")["items"] == []


def test_a_control_command_runs_the_whole_protocol_and_its_history(operations_world):
    a = operations_world.scopes[0]
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert (receipt["state"], receipt["producer_state"]) == ("succeeded", "succeeded")
    assert receipt["progress"] == {"completed": 5, "total": 5, "unit": "G5 control step",
                                   "basis_ref": None}  # fmt: skip
    assert scope_state(operations_world.control.conn, a) == (True, False, 1, 1, None)
    inspected = operations_world.json(f"/v1/engine/barriers/{a}")
    assert inspected["state"]["lifecycle"] == "available"
    assert inspected["document"]["current_generation"] == 1
    assert inspected["document"]["reopen_eligible"] is False
    blocked, _, _ = operations_world.command(
        "arch_c16_5", _control(operations_world, a, "restrict", False)
    )
    assert json.loads(blocked.content)["state"] == "succeeded"
    assert scope_state(operations_world.control.conn, a) == (False, False, 2, 2, None)
    history = operations_world.json(f"/v1/engine/barriers/{a}/history")["items"]
    assert [(h["sequence"], h["action"]) for h in history] == [
        (1, "unblock (completed)"), (2, "restrict (completed)"),
    ]  # fmt: skip
    assert history[0]["operation_id"] == receipt["operation_id"]
    assert history[0]["evidence_refs"][0]["kind"] == "G5.ControlMutation"
    # The same key and body replays the original receipt; nothing runs twice.
    status = operations_world.get(f"/v1/engine/operations/{receipt['operation_id']}")
    assert json.loads(status.content) == receipt


def test_a_lost_witness_answer_stays_denied_and_blocks_further_control(operations_world):
    a = operations_world.scopes[0]
    operations_world.control.witness.lose_next()
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    receipt = json.loads(response.content)
    assert response.status_code == 202
    assert (receipt["state"], receipt["progress"]["completed"]) == ("outcome_unknown", 1)
    assert scope_state(operations_world.control.conn, a) == (False, True, 1, 0, "pending_unknown")
    state = operations_world.json(f"/v1/engine/barriers/{a}")["state"]
    assert state["lifecycle"] == "pending_unknown"
    control = next(x for x in state["actions"] if x["operation_id"] == "arch_c16_5")
    assert (control["state"], control["reason_code"]) == ("blocked", "open_intent")
    second, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    assert second.status_code == 409
    assert json.loads(second.content)["code"] == "conflict"


def test_a_refusal_before_the_denial_is_a_problem_and_writes_nothing(operations_world):
    a = operations_world.scopes[0]
    operations_world.control.authority.answer = False
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    assert (response.status_code, json.loads(response.content)["code"]) == (403, "forbidden")
    assert scope_state(operations_world.control.conn, a) == (False, False, 0, 0, None)


def test_an_unknown_or_changed_control_request_is_refused(operations_world):
    a = operations_world.scopes[0]
    body = _control(operations_world, a)
    changed = {**body, "target_ref": {**body["target_ref"], "digest": "d" * 64}}
    response, _, _ = operations_world.command("arch_c16_5", changed)
    assert (response.status_code, json.loads(response.content)["code"]) == (409, "conflict")
    absent = {**body, "target_ref": {**body["target_ref"], "id": "never-prepared"}}
    response, _, _ = operations_world.command("arch_c16_5", absent)
    assert response.status_code == 404
    assert scope_state(operations_world.control.conn, a) == (False, False, 0, 0, None)


def test_a_scope_outside_the_grant_is_absent_everywhere(operations_world):
    a, b = operations_world.scopes
    operations_world.visible.discard(b)
    assert [i["id"] for i in operations_world.json("/v1/engine/barriers")["items"]] == [a]
    assert operations_world.get(f"/v1/engine/barriers/{b}").status_code == 404
    assert operations_world.get(f"/v1/engine/barriers/{b}/history").status_code == 404
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, b))
    assert response.status_code == 404
    assert scope_state(operations_world.control.conn, b) == (False, False, 0, 0, None)


def test_the_actual_scoped_permission_is_repeated_on_every_action(operations_world):
    a = operations_world.scopes[0]
    grant = operations_world.provider.grant
    operations_world.provider.grant = grant.__class__(**{
        **{f: getattr(grant, f) for f in grant.__slots__},
        "permissions": grant.permissions - {"engine.operations.control"},
    })  # fmt: skip
    state = operations_world.json(f"/v1/engine/barriers/{a}")["state"]
    control = next(x for x in state["actions"] if x["operation_id"] == "arch_c16_5")
    assert (control["state"], control["reason_code"]) == ("disabled", "permission_denied")
    assert operations_world.json(f"/v1/engine/barriers/{a}")["document"]["reopen_eligible"] is False
    target = {"operation_id": "arch_c16_5", "path_parameters": [], "realm": "synthetic",
              "tenant_id": operations_world.tenant, "purpose": "operations control"}  # fmt: skip
    pre = operations_world.session.precondition(target)
    assert pre.status_code == 403
    assert scope_state(operations_world.control.conn, a) == (False, False, 0, 0, None)


def test_paging_and_query_bounds(operations_world):
    a, b = operations_world.scopes
    first = operations_world.json("/v1/engine/barriers?limit=1")
    assert [i["id"] for i in first["items"]] == [a] and first["next_cursor"] == a
    second = operations_world.json(f"/v1/engine/barriers?limit=1&cursor={a}")
    assert [i["id"] for i in second["items"]] == [b] and second["next_cursor"] is None
    only = operations_world.json(f"/v1/engine/barriers?filter_ref={b}")
    assert [i["id"] for i in only["items"]] == [b]
    for query in ("limit=0", "limit=201", "limit=x", "other=1", "limit=1&limit=2"):
        response = operations_world.get(f"/v1/engine/barriers?{query}")
        assert response.status_code == 400, query
    response = operations_world.get("/v1/engine/barriers")
    assert response["Cache-Control"] == "no-store, private"


class _StoppedMutation:
    """A mutation that stops with ``code`` after reaching ``state`` (the real one is replaced)."""

    def __init__(self, code, state):
        self.code, self.stop = code, state

    def __call__(self, session, controller, context, claim):
        self.state, self.prepare_generation = "new", None
        return self

    def run(self):
        from engine.current_control import ControlRefusal

        self.state = self.stop
        raise ControlRefusal(self.code, "stopped by the test")


@pytest.mark.parametrize(
    ("code", "reached", "shown"),
    [
        ("session_lost", "new", "outcome_unknown"),  # T1's commit answer was lost
        ("outcome_unknown", "witness_pending", "outcome_unknown"),
        ("invalid_witness", "witness_pending", "blocked"),
        ("authority_not_current", "witness_pending", "blocked"),  # listed, but after T1
        ("budget_exhausted", "DB_prepare_denied", "blocked"),
    ],
)
def test_a_refusal_that_may_follow_the_denial_is_never_a_problem(
    operations_world, monkeypatch, code, reached, shown
):
    from engine.workbench.operations import database

    monkeypatch.setattr(database, "Mutation", _StoppedMutation(code, reached))
    a = operations_world.scopes[0]
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    assert response.status_code == 202, response.content
    assert json.loads(response.content)["state"] == shown


def test_the_caller_must_be_the_requests_actor_and_root(operations_world):
    a = operations_world.scopes[0]
    other = _control(operations_world, a, actor="someone-else")
    response, _, _ = operations_world.command("arch_c16_5", other)
    assert (response.status_code, json.loads(response.content)["code"]) == (403, "forbidden")
    root = _control(operations_world, a, ledger="another-root")
    response, _, _ = operations_world.command("arch_c16_5", root)
    assert (response.status_code, json.loads(response.content)["code"]) == (409, "conflict")
    checkpoint = {**_control(operations_world, a), "checkpoint_ref": {
        "schema_uri": "urn:x", "kind": "Checkpoint", "id": "c"}}  # fmt: skip
    response, _, _ = operations_world.command("arch_c16_5", checkpoint)
    assert response.status_code == 422
    assert scope_state(operations_world.control.conn, a) == (False, False, 0, 0, None)


def test_an_installed_barrier_is_not_reopenable_without_impact(operations_world):
    a = operations_world.scopes[0]
    conn = operations_world.control.conn
    conn.execute(
        b"UPDATE g2_contract.control_scope SET barrier_installed=true WHERE scope_id=%s", (a,)
    )
    conn.commit()
    inspected = operations_world.json(f"/v1/engine/barriers/{a}")
    assert inspected["state"]["lifecycle"] == "barrier_installed"
    assert inspected["document"]["reopen_eligible"] is False
    control = next(x for x in inspected["state"]["actions"] if x["operation_id"] == "arch_c16_5")
    assert (control["state"], control["reason_code"]) == ("blocked", "impact_provider_unavailable")


def test_a_database_failure_on_a_read_is_a_typed_503(operations_world, monkeypatch):
    import psycopg

    def broken():
        raise psycopg.OperationalError("database unavailable")

    monkeypatch.setattr(operations_world.state, "_connect", broken)
    response = operations_world.get("/v1/engine/barriers")
    assert (response.status_code, json.loads(response.content)["code"]) == (
        503, "current_authority_unknown",
    )  # fmt: skip


def test_barrier_documents_state_what_they_cannot_know(operations_world):
    """``installed_at`` is the recorded time of the scope's latest control evidence (its T1);
    without one the page says the installation time is unknown, and ``required_obligations``
    is always declared unavailable while the impact provider is (ADR-113 §7)."""
    a = operations_world.scopes[0]
    response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    assert response.status_code == 202, response.content
    recorded = operations_world.control.conn.execute(
        b"SELECT to_char(d.created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS')"
        b" FROM j1_contract.control_intent c JOIN j1_contract.document d"
        b" ON d.document_id = c.evidence_id WHERE c.scope_id=%s", (a,)).fetchone()[0]  # fmt: skip
    operations_world.control.conn.execute(  # a review time that is not the installation time
        b"UPDATE g2_contract.control_scope SET review_at='2001-01-01T00:00:00Z' WHERE scope_id=%s",
        (a,),
    )
    operations_world.control.conn.commit()
    page = operations_world.json(f"/v1/engine/barriers?filter_ref={a}")
    assert page["items"][0]["installed_at"].startswith(recorded)
    assert page["omission_codes"] == ["required_obligations_unavailable"]
    state = operations_world.json(f"/v1/engine/barriers/{a}")["state"]
    assert "required_obligations_unavailable" in state["omissions"]
    assert "barrier_installed_at_unknown" not in state["omissions"]
    fresh = operations_world.scopes[1]
    assert "barrier_installed_at_unknown" in operations_world.json(
        f"/v1/engine/barriers/{fresh}")["state"]["omissions"]  # fmt: skip


def test_a_t1_lock_timeout_is_a_refusal_and_writes_nothing(operations_world, pg_cluster):
    """T1 waits at most the 2 s lock timeout for its scope row; when it gives up, its
    transaction rolled back, so the answer is a typed 503 refusal, never ``outcome_unknown``."""
    a = operations_world.scopes[0]
    holder = operations_world.state._connect()  # another writer of the row
    holder.execute(b"SELECT 1 FROM g2_contract.control_scope WHERE scope_id=%s FOR UPDATE", (a,))
    try:
        response, _, _ = operations_world.command("arch_c16_5", _control(operations_world, a))
    finally:
        holder.rollback()
    problem = json.loads(response.content)
    assert (response.status_code, problem["code"]) == (503, "current_authority_unknown"), problem
    assert scope_state(operations_world.control.conn, a) == (False, False, 0, 0, None)
    assert operations_world.control.witness.writes == []


def test_a_request_whose_live_context_is_lost_fences_the_open_intent(operations_world):
    """The handler's session ends with its request, so a lost pending answer leaves the intent
    open; a later request naming exactly that open intent (no live context any more) runs the
    abandoned-intent fencing: blocked head, intent ``blocked``, scope still denied."""
    from engine.current_control import HeadKey

    w = operations_world
    a = w.scopes[0]
    body = _control(w, a)
    w.control.witness.lose_next()
    response, _, _ = w.command("arch_c16_5", body)
    assert json.loads(response.content)["state"] == "outcome_unknown"
    assert scope_state(w.control.conn, a)[4] == "pending_unknown"
    w.requests.requests.clear()  # the operator's live context is gone
    response, _, _ = w.command("arch_c16_5", body)
    assert response.status_code == 202, response.content
    receipt = json.loads(response.content)
    assert (receipt["state"], receipt["producer_state"]) == ("blocked", "blocked")
    assert scope_state(w.control.conn, a) == (False, True, 1, 0, None)
    assert w.control.witness.head(HeadKey(w.control.deployment, a))[1].phase == "blocked"
    response, _, _ = w.command("arch_c16_5", body)  # nothing is open any more
    assert (response.status_code, json.loads(response.content)["code"]) == (404, "absent")
    other = {**body, "target_ref": {**body["target_ref"], "digest": "0" * 64}}
    response, _, _ = w.command("arch_c16_5", other)
    assert response.status_code == 404
