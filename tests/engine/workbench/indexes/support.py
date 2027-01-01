"""Builders of the index route tests: ``IndexRouteWorld`` signs in the owner account and a principal
of another tenant and mounts the owner of ``tests.support.index_routes`` for the first one's
tenant."""

from __future__ import annotations

import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.index_routes import (
    INDEXES,
    IndexesProvider,
    MountedIndexes,
    command_target,
    context_body,
)

REBUILD, VALIDATE = "arch_c10_4", "arch_c10_5"
PARTS = {REBUILD: "rebuild", VALIDATE: "validate"}
WIRES = ("Wire_arch_c10_1", "Wire_arch_c10_2", "Wire_arch_c10_3", "Wire_arch_c04_7",
         "Operation", "Problem", "ResourceState")  # fmt: skip


class IndexRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedIndexes(tenant=self.tenant, clock=lambda: mount.now())
        self.records = self.mounted.records
        self.owner = mount.indexes = self.mounted.owner
        self.provider = mount.command_provider = IndexesProvider(None, indexes=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0

    # --- reads ----------------------------------------------------------------------------------

    def get(self, path: str = INDEXES, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = INDEXES, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def index(self, name: str = "key", who: str = "author") -> Any:
        found = self.json(f"{INDEXES}/{name}", who)
        assert wire_valid(found, "Wire_arch_c10_2") == []
        return found

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    # --- commands -------------------------------------------------------------------------------

    def body(self, name: str = "key", **changes: Any) -> dict[str, Any]:
        """The E201 ``ControlInput`` for the index as it is now."""
        ref = self.index(name)["state"]["ref"]
        return {"target_ref": ref, "checkpoint_ref": None, "basis_refs": [], **changes}

    def admission(self, operation: str, name: str = "key", who: str = "author") -> Any:
        session, context = self.sessions[who]
        return session.precondition(command_target(operation, name, context.tenant_id))

    def send(
        self, operation: str = REBUILD, name: str = "key", body: Any = None,
        key: str | None = None, if_match: str | None = None, who: str = "author", **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one command, sent exactly as a client does."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = self.admission(operation, name, who)
            assert admitted.status_code == 200, admitted.content
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard),
                "input": self.body(name) if body is None else body}  # fmt: skip
        key = key or f"key-{self.keys}"
        path = f"{INDEXES}/{name}/{PARTS[operation]}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key

    def operated(self, operation: str = REBUILD, name: str = "key", code: str | None = None) -> Any:
        """The receipt of one command that must be admitted, and its job ends."""
        response, _, _ = self.send(operation, name)
        assert response.status_code == 202, response.content
        self.records.finish(code)
        return json.loads(response.content)


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("INDEXES-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201_DOCUMENT.uri, f"/$defs/{definition}", version=E201_DOCUMENT.version,
        digest=E201_DOCUMENT.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]


__all__ = ["REBUILD", "VALIDATE", "IndexRouteWorld", "wire_valid"]
