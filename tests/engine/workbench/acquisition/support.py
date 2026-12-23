"""Builders of the C201-UI08/UI09/UI11 route tests.

``AcquisitionRouteWorld`` signs in the owner account and a principal of another tenant, builds the
qualified-stream world of ``tests.support.acquisition`` for the owner's tenant, installs the
acquisition owner's handlers on the mounted runtime's command registry with the fixture kernel
bridge (``FixtureJobs``), and connects the fixture ``AcquisitionProvider`` and a permitting
identity witness. ``command`` runs one command exactly as a client does: the precondition read,
then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.workbench.acquisition import ACQUISITION_PURPOSE, AcquisitionOwner
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import ACQUISITION_ROUTES
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.acquisition import (
    AcquisitionProvider,
    AcquisitionWorld,
    FixtureJobs,
    acquisition_world,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in ACQUISITION_ROUTES if method == "POST"}
SCHEDULES = "/v1/engine/refresh-schedules"
RUNS = "/v1/engine/runs"
EVIDENCE = "/v1/engine/evidence"


def context_body(tenant_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic acquisition fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": ACQUISITION_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str, operation_id: str, identifier: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": ACQUISITION_PURPOSE,
    }


class AcquisitionRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.world: AcquisitionWorld = acquisition_world(T0, tenant=context.tenant_id)
        self.jobs = FixtureJobs(self.world.runs)
        self.owner = AcquisitionOwner(self.world.schedules, self.world.runs, catalog(), self.jobs)
        self.provider = AcquisitionProvider(None)
        self.provider.acquisition = self.owner
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.acquisition = self.owner
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        self.world.clock_at[0] = moment
        session, context = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(context.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        path = POSTS[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key
