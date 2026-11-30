"""Builders of the recovery and barrier tests: the signed-in session and the operations world.

``OperationsWorld`` seeds a ``ControlWorld`` (one deployment, scopes ``a`` and ``b``) in the
committed control database, builds the real ``DatabaseControlState`` and ``OperationsOwner`` over
the controller, installs the owner's handlers on the mounted runtime's registry and connects the
fixture ``OperationsProvider``. ``command`` runs one command through the shared protocol exactly
as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.current_control import RecoveryRegistry, database_identity
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.operations import DatabaseControlState, OperationsOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.current_control import INCARNATION, ControlWorld
from tests.support.operations import (
    LiveRequestBook,
    OperationsProvider,
    command_target,
    context_body,
    operations_grant,
)


def signed_in_session(mount, client):
    active(mount, client)
    token = Fields(client.get("/workbench").content).csrf
    context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
    mount.identity.control = ControlWitness()
    return Session(client, token, ORIGIN), context


ROUTES = {
    "arch_c15_4": "/v1/engine/recovery/{id}/validate",
    "arch_c15_5": "/v1/engine/recovery/{id}/cutover",
    "arch_c15_6": "/v1/engine/recovery/rehearsals",
    "arch_c16_5": "/v1/engine/barrier-actions",
}


class OperationsWorld:
    def __init__(self, mount, signed_in, connect) -> None:
        self.session, self.context = signed_in
        self.tenant = self.context.tenant_id
        self.mount = mount
        self.control = ControlWorld(connect(), "a", "b")
        self.scopes = self.control.scopes
        conn = self.control.conn
        # The rest of this deployment's registered inventory (the seeded scopes) is mirrored too.
        others = [r[0] for r in conn.execute(
            b"SELECT scope_id FROM g2_contract.control_scope WHERE scope_id NOT IN"
            b" (SELECT scope_id FROM j1_contract.control_mirror)").fetchall()]  # fmt: skip
        for scope in others:
            conn.execute(
                b"INSERT INTO j1_contract.control_mirror VALUES (%s, %s, %s, 0, 'n0', %s, %s,"
                b" false, 0, 0)",
                (scope, self.control.deployment, INCARNATION, "a" * 64, "b" * 64),
            )
        conn.commit()
        self.requests = LiveRequestBook(self.control.claim)
        registry = RecoveryRegistry(
            provider_database_id=database_identity(connect()),
            endpoint="fixture", original_incarnation=INCARNATION,
            scope_ids=frozenset((*self.scopes, *others)), binding_ref="binding-1",
        )  # fmt: skip
        self.visible = set(self.scopes)
        self.state = DatabaseControlState(
            connect, self.control.controller(), self.control.deployment, registry,
            self.requests, lambda grant: frozenset(self.visible),
        )  # fmt: skip
        self.owner = OperationsOwner(self.state, catalog())
        c = self.context
        self.provider = OperationsProvider(
            operations_grant(c.principal_id, c.tenant_id, c.principal_scope_ref, T0), self.owner
        )
        # The admitted budget root is the controller's own root ledger.
        self.provider.root_id = self.control.ledger
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.operations = self.owner
        self.keys = 0

    def get(self, path: str):
        return self.session.get(path)

    def json(self, path: str) -> Any:
        response = self.get(path)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def command(self, operation_id: str, body: Any, identifier: str | None = None,
                key: str | None = None, **guard: Any):  # fmt: skip
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        # Each command is admitted at its own instant (an admission admits one key).
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        target = command_target(self.tenant, operation_id, identifier)
        pre = self.session.precondition(target)
        assert pre.status_code == 200, pre.content
        if_match = json.loads(pre.content)["admission_etag"]
        if key is None:
            key = f"key-{self.keys}"
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        guard.setdefault("budget_root_id", self.control.ledger)
        sent = {"context": context_body(self.tenant, **guard), "input": body}
        response = self.session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key
