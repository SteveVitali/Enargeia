"""Builders of the job and budget route tests: the mounted job owner over a real database.

``JobsHttp`` connects a ``JobsWorld`` (``tests/support/jobs.py``: the kernel over a committed
core-contract database, the job owner and the one worker) to the mounted workbench runtime with
the fixture provider, and sends reads and commands exactly as a client does: ``command`` reads
the precondition, then POSTs with its key and ``If-Match``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from engine.execution import Limits
from engine.workbench.routes import JOB_ROUTES
from tests.engine.workbench.support import T0
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import (
    JobsProvider,
    JobsWorld,
    command_target,
    context_body,
    decision_body,
    decision_id,
    install,
    jobs_grant,
)

ROUTES = {op: path for path, method, op in JOB_ROUTES if method == "POST"}
READS = {op: path for path, method, op in JOB_ROUTES if method == "GET"}


class JobsHttp:
    """The job owner of ``world`` mounted on the signed-in runtime."""

    def __init__(self, mount, signed_in, world: JobsWorld) -> None:
        self.session, self.context = signed_in
        self.tenant = self.context.tenant_id
        self.mount = mount
        self.world = world
        c = self.context
        self.grant = jobs_grant(c.principal_id, c.tenant_id, c.principal_scope_ref, T0)
        self.provider = JobsProvider(self.grant, world.owner)
        mount.command_provider = self.provider
        mount.command_registry = install(world.owner)
        mount.jobs = world.owner
        self.keys = 0

    def regrant(self, **changes: Any) -> None:
        c = self.context
        self.provider.grant = jobs_grant(
            c.principal_id, c.tenant_id, c.principal_scope_ref, T0, **changes
        )

    def get(self, op: str, identifier: str = "", query: str = ""):
        path = READS[op].replace("{id}", identifier)
        return self.session.get(path + (f"?{query}" if query else ""))

    def json(self, op: str, identifier: str = "", query: str = "") -> Any:
        response = self.get(op, identifier, query)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def job(self, job_id: str) -> Any:
        return self.json("arch_c11_2", job_id)

    def target(self, job_id: str) -> dict[str, Any]:
        """The ``ControlInput`` naming the job's current head, as the view builds it."""
        return {"target_ref": self.job(job_id)["state"]["ref"], "checkpoint_ref": None,
                "basis_refs": []}  # fmt: skip

    def precondition(self, operation_id: str, identifier: str | None = None):
        return self.session.precondition(command_target(self.tenant, operation_id, identifier))

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        *,
        key: str | None = None,
        budget_root: str = "",
        if_match: str | None = None,
    ):
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        if if_match is None:
            pre = self.precondition(operation_id, identifier)
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        key = key or f"key-{self.keys}"
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(self.tenant, budget_root), "input": body}
        response = self.session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key


def hide_latest_decision(world: JobsWorld, root: str, approved: Limits) -> None:
    """Record revision 1 of ``root``'s decisions under a document of another tenant (a superuser
    insert): row security hides it from every reader of the root's own tenant."""
    conn = world.cluster.connect(world.db.name)
    try:
        conn.execute(
            "INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", (f"hidden-{root}",)
        )
        CoreContractRows(conn, integrated=True, seed=False).document(
            decision_id(root, 1),
            "J1.BudgetDecision",
            decision_body(root, approved, world.scope_id, 1),
            tenant_id=f"hidden-{root}",
            policy=world.authority.policy_binding_id,
            retention=world.authority.retention_disposition_id,
        )
        conn.execute(
            "INSERT INTO j1_contract.budget_decision VALUES (%s, 1, %s)",
            (root, decision_id(root, 1)),
        )
        conn.commit()
    finally:
        conn.close()


class _Counted:
    """A connection that records each statement the job store runs on it."""

    def __init__(self, conn: Any, seen: list[Any]) -> None:
        self._conn, self._seen = conn, seen

    def execute(self, query: Any, *args: Any) -> Any:
        self._seen.append(query)
        return self._conn.execute(query, *args)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)


def count_statements(http: JobsHttp, call: Callable[[], Any]) -> tuple[int, Any]:
    """``(statements the job store ran, answer)`` of ``call``."""
    store, seen = http.world.owner.store, []
    connect = store._connect
    store._connect = lambda: _Counted(connect(), seen)
    try:
        answer = call()
        return len(seen), answer
    finally:
        store._connect = connect


def problem(response) -> tuple[int, str]:
    """``(status, code)`` of a Problem response."""
    body = json.loads(response.content)
    assert body["type"] == "urn:enargeia:engine:error", body
    return response.status_code, body["code"]


def refusal_of(http: JobsHttp, operation_id: str, body: Any, identifier: str | None = None,
               *, budget_root: str = "") -> tuple[int, str]:  # fmt: skip
    """``(status, guard)`` of a command refused on the shared submit path (the exact reason the
    Problem's generic detail does not carry)."""
    from engine.workbench.commands import CommandRefusal, PathParameter, submit

    http.keys += 1
    moment = T0 + timedelta(seconds=http.keys)
    http.mount.now = lambda: moment
    pre = http.precondition(operation_id, identifier)
    assert pre.status_code == 200, pre.content
    if_match = json.loads(pre.content)["admission_etag"]
    data = json.dumps({"context": context_body(http.tenant, budget_root), "input": body}).encode()
    parameters = () if identifier is None else (PathParameter("id", identifier),)
    try:
        submit(http.mount.commands(), http.context, operation_id, parameters,
               f"key-{http.keys}", if_match, data)  # fmt: skip
    except CommandRefusal as refusal:
        return refusal.status, refusal.guard
    raise AssertionError(f"{operation_id} was admitted")
