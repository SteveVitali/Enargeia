"""Builders of the ONT-REG route tests: two signed-in principals over one mounted registry.

``OntologyWorld`` signs in the author (the workbench owner account) and an independent reviewer
(a second account, its own tenant: the registry is tenantless within its realm), installs the
registry owner's handlers on the mounted runtime's command registry, connects the fixture
``MeaningProvider`` and a permitting identity witness. ``command`` runs one command exactly as a
client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from django.test import Client

from engine.ontology import OntologyRegistry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.ontology_registry import MEANING_PURPOSE, OntologyRegistryOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import (
    ORIGIN,
    PASSWORD,
    T0,
    ControlWitness,
    Fields,
    active,
    form,
    post,
)
from tests.support.ontology import BUDGET_ROOT, REALM, MeaningProvider

REVIEWER_MAILBOX = "reviewer@example.invalid"
ROUTES = {
    "ont_reg_4": "/v1/engine/ontology/modules",
    "ont_reg_5": "/v1/engine/ontology/modules/{id}/revisions",
    "ont_reg_6": "/v1/engine/ontology/modules/{id}/review",
    "ont_reg_7": "/v1/engine/ontology/modules/{id}/activate",
    "ont_reg_8": "/v1/engine/ontology/modules/{id}/suspend",
    "ont_reg_9": "/v1/engine/ontology/modules/{id}/retire",
}


def context_body(tenant_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic ontology registry fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": MEANING_PURPOSE,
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
        "purpose": MEANING_PURPOSE,
    }


def _second_session(mount: Any) -> tuple[Session, Any]:
    client = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    proof = mount.identity.begin_signup(REVIEWER_MAILBOX, T0, "local")
    mount.identity.verify_mailbox(proof.code, PASSWORD, "restricted", T0)
    data = form(client, "/signin")
    signed = post(client, "/signin", {**data, "email": REVIEWER_MAILBOX, "password": PASSWORD})
    assert signed.status_code == 200
    token = Fields(client.get("/workbench").content).csrf
    context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
    return Session(client, token, ORIGIN), context


class OntologyWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["reviewer"] = _second_session(mount)
        self.registry = OntologyRegistry()
        self.owner = OntologyRegistryOwner(self.registry, catalog())
        self.provider = MeaningProvider(self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.ontology = self.owner
        self.keys = 0

    def principal(self, who: str) -> str:
        return str(self.sessions[who][1].principal_id)

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def state(self, module_id: str, who: str = "author") -> dict[str, Any]:
        return self.json(f"/v1/engine/ontology/modules/{module_id}", who)["state"]

    def cited(self, module_id: str, operation_id: str, who: str) -> list[dict[str, Any]]:
        """The exact prerequisite refs the module state names for ``operation_id``."""
        actions = self.state(module_id, who)["actions"]
        return next(a for a in actions if a["operation_id"] == operation_id)["prerequisite_refs"]

    def review_input(
        self, module_id: str, operation_id: str, who: str, decision: str = "approve"
    ) -> dict[str, Any]:
        """A ``ReviewInput`` citing exactly the published prerequisites, as a client builds it."""
        state = self.state(module_id, who)
        cited = self.cited(module_id, operation_id, who)
        target = state["ref"]
        if operation_id == "ont_reg_7":
            version = next(
                link["resource_id"] for link in state["links"] if link["rel"] == "activation_target"
            )
            target = self._version_ref(module_id, version)
        elif operation_id == "ont_reg_8":
            version = next(
                link["resource_id"] for link in state["links"] if link["rel"] == "active_version"
            )
            target = self._version_ref(module_id, version)
        return {
            "candidate_ref": target,
            "decision": decision,
            "rubric_ref": cited[0],
            "readout_refs": cited[2:],
            "impact_ref": cited[1],
            "remaining_obligation_refs": [],
        }

    def _version_ref(self, module_id: str, version: str) -> dict[str, Any]:
        page = self.json(f"/v1/engine/ontology/modules?filter_ref={module_id}")
        record = self.registry.module(REALM, module_id)
        assert record is not None
        found = next(v for v in record.versions if v.version.version == version)
        assert found.version.document() in page["items"]
        return found.ref.to_json()

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        pre = session.precondition(command_target(context.tenant_id, operation_id, identifier))
        assert pre.status_code == 200, pre.content
        if_match = json.loads(pre.content)["admission_etag"]
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        response = session.post(
            path, sent, HTTP_IDEMPOTENCY_KEY=key or f"key-{self.keys}", HTTP_IF_MATCH=if_match
        )
        return response, if_match, key or f"key-{self.keys}"
