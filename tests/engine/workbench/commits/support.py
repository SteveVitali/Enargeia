"""Builders of the ARCH-C03 route tests.

``CommitRouteWorld`` signs in the owner account and a principal of another tenant, mounts the
commit owner of ``tests.support.commit_routes.mount_commits`` over a fresh storage database seeded
for the owner's tenant (the fixture witness and use gate, the trusted handler subtype validator
unless ``installed`` is false) and connects the fixture ``CommitsProvider``. ``command`` runs one
command exactly as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.canonical_commits import CurrentGates
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.canonical_commits import CommitWorld, FixtureUse
from tests.support.commit_routes import (
    COMMITS,
    CommitsProvider,
    command_target,
    context_body,
    mount_commits,
)
from tests.support.postgres import PgCluster, StorageDb

OTHER_MAILBOX = "other-tenant@example.invalid"


class CommitRouteWorld:
    def __init__(
        self,
        mount: Any,
        client: Any,
        cluster: PgCluster,
        db: StorageDb,
        *,
        installed: bool = True,
        use: FixtureUse | None = None,
        current: CurrentGates | None = None,
    ) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.cluster, self.db = mount, cluster, db
        self.tenant = context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.owner, self.store = mount_commits(
            cluster, db, self.tenant, installed=installed, use=use, current=current
        )
        self.provider = CommitsProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.commits = self.owner
        self.keys = 0

    def connect(self) -> Any:
        return self.cluster.connect(self.db.name, role=self.db.migrator)

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def world(self) -> CommitWorld:
        """A rolled-back view of the committed state (close it with ``conn.close()``)."""
        conn = self.connect()
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (self.tenant,))
        return CommitWorld(conn, tenant=self.tenant)

    def command(
        self,
        body: Any,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> tuple[Any, str, str]:
        """``(response, if_match, key)`` of one commit sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        tenant = None if self.provider.platform else context.tenant_id
        if if_match is None:
            pre = session.precondition(command_target(tenant))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(tenant, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(COMMITS, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key
