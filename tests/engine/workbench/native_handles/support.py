"""Builders of the ARCH-C09 native handle read tests.

``NativeHandleRouteWorld`` signs in the owner account and a principal of another tenant, mounts the
native handle owner of ``tests.support.native_handle_routes.mount_native_handles`` over a fresh
row-security database with the native trace registered for the owner's tenant, and connects the
fixture ``NativeHandlesProvider``.
"""

from __future__ import annotations

import json
from typing import Any

from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.native_handle_routes import NativeHandlesProvider, mount_native_handles
from tests.support.postgres import PgCluster, RowSecurityDb

OTHER_MAILBOX = "other-tenant@example.invalid"


class NativeHandleRouteWorld:
    def __init__(self, mount: Any, client: Any, cluster: PgCluster, db: RowSecurityDb) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.cluster, self.db = mount, cluster, db
        self.tenant = context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.owner, self.registration = mount_native_handles(cluster, db, self.tenant)
        self.provider = NativeHandlesProvider(None)
        mount.command_provider = self.provider
        mount.native_handles = self.owner
        mount.now = lambda: T0

    def get(self, path: str, who: str = "author", **headers: Any) -> Any:
        return self.sessions[who][0].get(path, **headers)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def x(self, query: str, *params: object) -> None:
        with self.cluster.role_conn(self.db.name, self.db.migrator) as conn:
            conn.execute(query.encode(), params or None)
            conn.commit()
