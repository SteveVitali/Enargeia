"""Builders of the artifact lineage route tests: ``LineageRouteWorld`` signs in the owner account
and a principal of another tenant and mounts the owner of ``tests.support.lineage_routes`` for the
first one's tenant."""

from __future__ import annotations

import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.causal_lineage import assertion
from tests.support.lineage_routes import (
    ARTIFACTS,
    LineageProvider,
    MountedLineage,
    command_target,
    context_body,
    graph_input,
    path_id,
)

IMPACT, LINEAGE = "res_c10_4", "res_c10_5"
PARTS = {IMPACT: "impact", LINEAGE: "lineage"}
WIRES = ("Wire_res_c10_1", "Wire_res_c10_2", "Wire_res_c10_3", "Operation", "Problem",
         "BarrierInspection", "ResourceState")  # fmt: skip


class LineageRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedLineage(tenant=self.tenant)
        self.world, self.records = self.mounted.world, self.mounted.world.records
        self.owner = mount.causal_lineage = self.mounted.owner
        self.provider = mount.command_provider = LineageProvider(None, lineage=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0
        for name, *rests in ("a", "ba", "cb", "dc", "e"):
            self.mounted.accept(name, *map(assertion, rests))

    # --- reads ----------------------------------------------------------------------------------

    def get(self, path: str = ARTIFACTS, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = ARTIFACTS, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def document(self, name: str) -> Any:
        return self.json(f"{ARTIFACTS}/{path_id(name)}")["document"]

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    # --- questions ------------------------------------------------------------------------------

    def ref(self, name: str) -> Any:
        return self.document(name)["state"]["ref"]

    def cut(self, name: str = "e") -> Any:
        """The receipt of the group that ``name`` was accepted in."""
        return self.document(name)["related_refs"][0]

    def question(self, name: str, direction: str = "outbound", **members: Any) -> dict[str, Any]:
        return graph_input([self.ref(name)], self.cut(), direction, **members)

    def admission(self, operation: str, name: str, who: str = "author") -> Any:
        session, context = self.sessions[who]
        return session.precondition(command_target(operation, name, context.tenant_id))

    def ask(
        self, operation: str, name: str, body: Any = None, who: str = "author",
        key: str | None = None, if_match: str | None = None, **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one question, sent exactly as a client does."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = self.admission(operation, name, who)
            assert admitted.status_code == 200, admitted.content
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard),
                "input": self.question(name) if body is None else body}  # fmt: skip
        key = key or f"key-{self.keys}"
        path = f"{ARTIFACTS}/{path_id(name)}/{PARTS[operation]}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key

    def answered(self, operation: str, name: str, body: Any = None, **options: Any) -> Any:
        """The receipt of one question that must be answered."""
        response, _, _ = self.ask(operation, name, body, **options)
        assert response.status_code == 202, response.content
        return json.loads(response.content)


def ids(receipt: Any) -> list[str]:
    return [ref["id"] for ref in receipt["result_refs"]]


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("LINEAGE-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return [f"{i.instance_path}: {i.message}" for i in found.issues]
