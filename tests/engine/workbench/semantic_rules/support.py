"""Builders of the SEM-C05 route tests.

``RulesRouteWorld`` signs in the owner account and a principal of another tenant, builds the
fixture artifacts of ``tests.support.semantic_rules`` pinned for both tenants, installs the SEM-C05
owner's handlers on the mounted runtime's command registry and connects the fixture
``SemanticRulesProvider`` and a permitting identity witness. ``command`` runs one command exactly
as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.semantic_rules import SemanticRules
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.routes import SEMANTIC_RULES_ROUTES
from engine.workbench.semantic_rules import SEMANTIC_RULES_PURPOSE, SemanticRulesOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.semantic_rules import (
    FixtureArtifacts,
    SemanticRulesProvider,
    pinned_refs,
    unshared,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in SEMANTIC_RULES_ROUTES if method == "POST"}
GETS = {op: path for path, method, op in SEMANTIC_RULES_ROUTES if method == "GET"}
RULES = "/v1/engine/semantic/rules"
TRANSFORMS = "/v1/engine/semantic/transforms"
REGISTRIES = "/v1/engine/semantic/operator-registries"
RULE_POST, TRANSFORM_POST, REGISTRY_POST = (
    "e201_semantic_rules_post",
    "e201_semantic_transforms_post",
    "e201_semantic_operator_registries_post",
)


class LosingRules(SemanticRules):
    """A registry whose next create is recorded and then loses its answer."""

    lose_next: bool = False

    def create(self, *args: Any, **kwargs: Any) -> Any:
        recorded = super().create(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the rule registry's answer was lost after its effect")
        return recorded


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic semantic rule fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": SEMANTIC_RULES_PURPOSE,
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
        "purpose": SEMANTIC_RULES_PURPOSE,
    }


class RulesRouteWorld:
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
        self.artifacts = FixtureArtifacts()
        for tenant in (self.tenant, self.other_tenant):
            for ref in pinned_refs():
                self.artifacts.pin(tenant, ref)
        self.rules = LosingRules(self.artifacts, clock=lambda: T0)
        self.owner = SemanticRulesOwner(self.rules)
        self.provider = SemanticRulesProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.semantic_rules = self.owner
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
            pre = session.precondition(command_target(signed.tenant_id, operation_id))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id), "input": unshared(body)}
        key = key or f"key-{self.keys}"
        response = session.post(
            POSTS[operation_id], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
        )
        return response, if_match, key, sent

    def raw_command(self, operation_id: str, body: Any, number: str) -> Any:
        """One command whose body's ``"__NUMBER__"`` texts are written as the JSON number text
        ``number`` (exactly as a client writes it, never through a float)."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions["author"]
        pre = session.precondition(command_target(signed.tenant_id, operation_id))
        assert pre.status_code == 200, pre.content
        if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id), "input": body}
        data = json.dumps(sent).replace('"__NUMBER__"', number).encode()
        return session.post(
            POSTS[operation_id],
            data,
            HTTP_IDEMPOTENCY_KEY=f"raw-{self.keys}",
            HTTP_IF_MATCH=if_match,
        )

    def created(self, operation_id: str, body: Any, who: str = "author") -> dict[str, Any]:
        response, _, _, _ = self.command(operation_id, body, who)
        assert response.status_code == 202, response.content
        target: dict[str, Any] = json.loads(response.content)["target_ref"]
        return target


def artifact(target: dict[str, Any]) -> dict[str, Any]:
    """The C202 ``ArtifactRef`` of an E201 target ref of a C202 kind (schema version 1)."""
    return {k: target[k] for k in ("id", "version", "kind", "digest")} | {"schema_version": "1"}
