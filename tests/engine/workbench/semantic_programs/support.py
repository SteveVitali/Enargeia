"""Builders of the SEM-C05 program route tests.

``ProgramRouteWorld`` signs in the owner account and a principal of another tenant, builds the
in-process programs world of ``tests.support.semantic_programs`` in the owner's tenant on the
mount's clock, installs the semantic programs owner's compile handler on the mounted runtime's
command registry and connects the fixture ``ProgramsProvider`` and a permitting identity witness.
``command`` runs the compile exactly as a client does: the precondition read on the path's
proposal, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.semantic_programs import SemanticPrograms
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import SEMANTIC_PROGRAMS_ROUTES
from engine.workbench.semantic_programs import SEMANTIC_PROGRAMS_PURPOSE, SemanticProgramsOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.semantic_programs import ProgramsProvider, ProgramsWorld, programs_world
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
PROGRAMS = "/v1/engine/semantic/programs"
COMPILE = next(path for path, method, _ in SEMANTIC_PROGRAMS_ROUTES if method == "POST")


class LosingPrograms(SemanticPrograms):
    """A registry whose next compile is recorded and then loses its answer."""

    lose_next: bool = False

    def compile(self, *args: Any, **kwargs: Any) -> Any:
        recorded = super().compile(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the compile's answer was lost after its effect")
        return recorded


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic semantic programs fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {"tenant_id": tenant_id, "realm": REALM,
                      "purpose": SEMANTIC_PROGRAMS_PURPOSE, "source_refs": [], "module_refs": []},
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }  # fmt: skip


def command_target(tenant_id: str, identifier: str) -> dict[str, Any]:
    return {
        "operation_id": "sem_c05_6",
        "path_parameters": [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": SEMANTIC_PROGRAMS_PURPOSE,
    }


class ProgramRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.world: ProgramsWorld = programs_world(
            T0 - timedelta(hours=1), tenant=self.tenant, clock=lambda: mount.now()
        )
        world = self.world
        world.programs = LosingPrograms(world.compiler, clock=lambda: mount.now())
        self.owner = SemanticProgramsOwner(world.programs)
        self.provider = ProgramsProvider(None, programs_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.semantic_programs = self.owner
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def ready(self) -> tuple[Any, dict[str, Any]]:
        """A proposed mapping of the owner's tenant and the compile request over its pinned
        drafted closure."""
        mapping = self.world.proposed_mapping()
        manifest = self.world.pin(self.world.draft(mapping))
        return mapping, self.world.request(mapping, manifest.ref)

    def command(
        self,
        body: Any,
        identifier: str,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one compile sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id), "input": body}
        key = key or f"key-{self.keys}"
        path = COMPILE.replace("{id}", identifier)
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent
