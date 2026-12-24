"""Builders of the C201-UI13 route tests.

``AcceptanceRouteWorld`` signs in the owner account and a principal of another tenant, builds the
native intake world of ``tests.support.native_acceptance`` for the owner's tenant (a stream
qualified for ``snapshot``), commits the run's budget root job in a fresh storage installation for
that tenant, installs the native acceptance owner's handlers on the mounted runtime's command
registry with the real kernel bridge (``KernelAcceptances``) and the batch store over that
installation, and connects the fixture ``AcceptanceProvider`` and a permitting identity witness.
``command`` runs one command exactly as a client does: the precondition read, then the POST with
its key and If-Match; ``decide`` claims the deciding job, runs the scheduler's handler and records
its outcome (``finish``), as the one scheduler does. The mounting is
``tests.support.native_acceptance_routes.AcceptanceMount`` (shared with the browser test server).
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.native_acceptance import StagedBatch
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.native_acceptance import NATIVE_ACCEPTANCE_PURPOSE
from engine.workbench.routes import NATIVE_ACCEPTANCE_ROUTES
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.native_acceptance import AcceptanceProvider, IntakeWorld
from tests.support.native_acceptance_routes import AcceptanceMount
from tests.support.postgres import PgCluster, StorageFactory
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in NATIVE_ACCEPTANCE_ROUTES if method == "POST"}
COVERAGE = "/v1/engine/coverage"
DECISIONS = "/v1/engine/acceptance-decisions"
BATCHES = "/v1/engine/native-batches"


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic native acceptance fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": NATIVE_ACCEPTANCE_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str, operation_id: str) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": NATIVE_ACCEPTANCE_PURPOSE,
    }


class AcceptanceRouteWorld:
    def __init__(self, mount: Any, client: Any, cluster: PgCluster, factory: StorageFactory):
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        mounted = AcceptanceMount(cluster, factory("native_acceptance_routes"), self.tenant, T0)
        self.mounted = mounted
        self.connect = mounted.connect
        self.world: IntakeWorld = mounted.world
        self.jobs = mounted.jobs
        self.owner = mounted.owner
        self.provider = AcceptanceProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.native_acceptance = self.owner
        self.keys = 0

    def staged(self) -> StagedBatch:
        """A staged intake of a complete comparable frame of two permits."""
        return self.mounted.staged()

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def request_body(self, staged: StagedBatch, **changes: Any) -> dict[str, Any]:
        return self.mounted.request_body(staged, **changes)

    def command(
        self,
        operation_id: str,
        body: Any,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(POSTS[operation_id], sent, HTTP_IDEMPOTENCY_KEY=key,
                                HTTP_IF_MATCH=if_match)  # fmt: skip
        return response, if_match, key, sent

    def decide(self, job_id: str) -> Any:
        """Claim the deciding job and run the scheduler's handler for it (its outcome)."""
        return self.mounted.decide(job_id)
