"""Builders of the SEM-C06/SEM-C13 task route tests.

``TaskRunWorld`` signs in the owner account and a principal of another tenant, builds the
in-process semantic task world of ``tests.support.semantic_tasks`` for the owner's tenant (real
task configuration registry and semantic intake, a deterministic procedure, a scripted gateway
and the kernel-bridge stand-in), installs the task owner's handlers on the mounted runtime's
command registry and connects the fixture ``SemanticTasksProvider`` and a permitting identity
witness. ``command`` runs one command exactly as a client does: the precondition read, then the
POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.evaluation_design import EvaluationDesigns
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.evaluation_design import MilestonePhases
from engine.workbench.routes import SEMANTIC_TASKS_ROUTES
from engine.workbench.semantic_tasks import SEMANTIC_TASKS_PURPOSE, SemanticTasksOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.evaluation_design import FixtureAuthorities, FixtureEvidence
from tests.support.semantic_tasks import (
    SemanticTasksProvider,
    SemanticTaskWorld,
    semantic_task_world,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM
from tests.support.task_configuration import unshared

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in SEMANTIC_TASKS_ROUTES if method == "POST"}
TASKS = "/v1/engine/semantic/tasks"
OPERATIONS = "/v1/engine/semantic/operations"


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic semantic task fixture; no live authority, no model",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": SEMANTIC_TASKS_PURPOSE,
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
        "purpose": SEMANTIC_TASKS_PURPOSE,
    }


class TaskRunWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.world: SemanticTaskWorld = semantic_task_world(tenant=self.tenant, start=T0)
        designs = EvaluationDesigns(FixtureAuthorities(), FixtureEvidence())
        self.owner = SemanticTasksOwner(
            self.world.tasks, catalog(), MilestonePhases(designs, catalog())
        )
        self.provider = SemanticTasksProvider(None, tasks_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.semantic_tasks = self.owner
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def invocation(self, policy: Any = None, **changes: Any) -> dict[str, Any]:
        policy = policy or self.world.policy()
        return self.world.invocation(policy, budget_root_id=BUDGET_ROOT) | changes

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

    def invoke(self, body: Any = None) -> dict[str, Any]:
        response, _, _, _ = self.command("sem_c06_4", body or self.invocation())
        assert response.status_code == 202, response.content
        target: dict[str, Any] = json.loads(response.content)["target_ref"]
        return target

    def run(self, task_id: str) -> Any:
        task = self.world.tasks.task(REALM, task_id, tenant_id=self.tenant)
        assert task is not None
        return self.world.run(task)

    def control(self, target: dict[str, Any], **changes: Any) -> dict[str, Any]:
        return {"target_ref": target, "checkpoint_ref": None, "basis_refs": []} | changes

    def head(self, task_id: str) -> dict[str, Any]:
        body = self.json(f"{TASKS}/{task_id}")
        ref: dict[str, Any] = body["state"]["ref"]
        return ref
