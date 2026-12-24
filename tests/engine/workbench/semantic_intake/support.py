"""Builders of the C201-UI14 and SEM-C01 route tests.

``SemanticRouteWorld`` signs in the owner account and a principal of another tenant, builds the
in-process intake world of ``tests.support.semantic_intake`` for the owner's tenant on the mount's
clock, installs the semantic intake owner's handlers on the mounted runtime's command registry,
and connects the fixture ``SemanticIntakeProvider`` and a permitting identity witness. ``command``
runs one command exactly as a client does: the precondition read (with the item's path
parameter), then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.semantic_intake import EvidenceViews, ViewState
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import SEMANTIC_INTAKE_ROUTES
from engine.workbench.semantic_intake import SEMANTIC_INTAKE_PURPOSE, SemanticIntakeOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.semantic_intake import IntakeWorld, SemanticIntakeProvider, intake_world
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in SEMANTIC_INTAKE_ROUTES if method == "POST"}
INPUTS = "/v1/engine/semantic-inputs"
VIEWS = "/v1/engine/semantic/evidence-packets"


class LosingViews(EvidenceViews):
    """Views whose next assembly is recorded and then loses its answer (a lost acknowledgement
    after the effect: the shared protocol records the outcome unknown)."""

    lose_next: bool = False

    def assemble(self, *args: Any, **kwargs: Any) -> ViewState:
        recorded = super().assemble(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the evidence view's answer was lost after its effect")
        return recorded


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic semantic intake fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {"tenant_id": tenant_id, "realm": REALM, "purpose": SEMANTIC_INTAKE_PURPOSE,
                      "source_refs": [], "module_refs": []},
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }  # fmt: skip


def command_target(tenant_id: str, operation_id: str, identifier: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": SEMANTIC_INTAKE_PURPOSE,
    }


class SemanticRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.world: IntakeWorld = intake_world(T0, tenant=self.tenant)
        self.views = LosingViews(self.world.intake, self.world.inbox)
        self.world.views = self.views
        self.owner = SemanticIntakeOwner(self.world.intake, self.views, catalog(),
                                         clock=lambda: mount.now())  # fmt: skip
        self.provider = SemanticIntakeProvider(None, intake_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.semantic_intake = self.owner
        self.keys = 0

    def delivered(self, **changes: Any) -> Any:
        """One packet delivered to the owner's tenant (the producer's library act)."""
        return self.world.deliver(self.world.packet(**changes))

    def hold(self) -> None:
        """A source hold on R1, then the mount's clock moved past it (reads judge use then)."""
        self.world.hold()
        moment = self.world.tick()
        self.mount.now = lambda: moment
        self.keys = int((moment - T0).total_seconds())  # later commands move on from here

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
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent
