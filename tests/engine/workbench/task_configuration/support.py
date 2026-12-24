"""Builders of the SEM-C06 configuration route tests.

``TaskRouteWorld`` signs in the owner account and a principal of another tenant, builds the
in-process task world of ``tests.support.task_configuration`` for both tenants, installs the
configuration owner's handlers on the mounted runtime's command registry and connects the fixture
``TaskConfigurationProvider`` and a permitting identity witness. ``command`` runs one command
exactly as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.task_configuration import TaskConfigurations
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import TASK_CONFIGURATION_ROUTES
from engine.workbench.task_configuration import TASK_CONFIGURATION_PURPOSE, TaskConfigurationOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.source_catalog import BUDGET_ROOT, REALM
from tests.support.task_configuration import (
    TaskConfigurationProvider,
    TaskWorld,
    program_body,
    prompt_body,
    task_world,
    unshared,
)

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in TASK_CONFIGURATION_ROUTES if method == "POST"}
POLICIES = "/v1/engine/semantic/task-policies"
PROGRAMS = "/v1/engine/semantic/model-programs"
PROMPTS = "/v1/engine/semantic/prompts"
MODELS = "/v1/engine/semantic/models"


class LosingConfigurations(TaskConfigurations):
    """Configurations whose next create is recorded and then loses its answer."""

    lose_next: bool = False

    def create(self, *args: Any, **kwargs: Any) -> Any:
        recorded = super().create(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the configuration's answer was lost after its effect")
        return recorded


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic task configuration fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": TASK_CONFIGURATION_PURPOSE,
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
        "purpose": TASK_CONFIGURATION_PURPOSE,
    }


class TaskRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.other_tenant: str = self.sessions["other"][1].tenant_id
        world = task_world(T0)
        world.tenant = self.tenant
        for tenant in (self.tenant, self.other_tenant):
            world.admit_for(tenant)
        world.configurations = LosingConfigurations(
            world.budgets, world.processor, world.references, world.knowledge.packages
        )
        self.world: TaskWorld = world
        self.owner = TaskConfigurationOwner(world.configurations, catalog())
        self.provider = TaskConfigurationProvider(None, configuration_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.task_configuration = self.owner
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
        sent = {"context": context_body(signed.tenant_id), "input": unshared(body)}
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent

    def created(self, operation_id: str, body: Any) -> dict[str, Any]:
        response, _, _, _ = self.command(operation_id, body)
        assert response.status_code == 202, response.content
        target: dict[str, Any] = json.loads(response.content)["target_ref"]
        return target

    def prompt(self, **changes: Any) -> dict[str, Any]:
        return self.created("sem_c06_20", prompt_body(**changes))

    def program(self, **changes: Any) -> dict[str, Any]:
        prompt = self.prompt()
        ref = {k: prompt[k] for k in ("id", "version", "kind", "digest")} | {"schema_version": "1"}
        return self.created("sem_c06_15", program_body(ref, **changes))


def artifact(target: dict[str, Any]) -> dict[str, Any]:
    """The C202 ``ArtifactRef`` of an E201 target ref of a C202 kind (schema version 1)."""
    return {k: target[k] for k in ("id", "version", "kind", "digest")} | {"schema_version": "1"}
