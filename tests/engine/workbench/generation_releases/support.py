"""Builders of the release route tests: ``ReleaseRouteWorld`` signs in the owner account and a
principal of another tenant and mounts the owner of ``tests.support.release_routes`` for the first
one's tenant."""

from __future__ import annotations

import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import D201, SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.generation_releases import HOME, example
from tests.support.release_routes import (
    GENERATIONS,
    HEADS,
    RELEASES,
    MountedReleases,
    ReleasesProvider,
    approval,
    command_target,
    context_body,
)
from tests.support.schemas import reaching_by_name

VALIDATE, PUBLISH, CREATE, COMPARE = "arch_c04_4", "arch_c04_5", "arch_c04_6", "arch_c05_4"
WIRES = ("Wire_arch_c04_1", "Wire_arch_c04_2", "Wire_arch_c04_3", "Wire_arch_c05_1",
         "Wire_arch_c05_2", "Wire_arch_c05_3", "Wire_arch_c05_5", "Operation", "Problem",
         "ResourceState", "HistoryEntry")  # fmt: skip


class ReleaseRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedReleases(tenant=self.tenant, clock=lambda: mount.now())
        self.records = self.mounted.records
        self.owner = mount.generation_releases = self.mounted.owner
        self.owner.homes[self.sessions["other"][1].tenant_id] = "other-publication"
        self.provider = mount.command_provider = ReleasesProvider(None, releases=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0
        self.generation = self.records.build().generation_id

    # --- reads ----------------------------------------------------------------------------------

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, wire: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        found = json.loads(response.content)
        assert wire_valid(found, f"Wire_{wire}") == []
        return found

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    def pointers(self, response: Any) -> list[str]:
        return [e["pointer"] for e in json.loads(response.content)["field_errors"]]

    # --- commands -------------------------------------------------------------------------------

    def body(self, operation: str) -> dict[str, Any]:
        """What a client sends after it read what there is."""
        if operation == VALIDATE:
            held = self.records.generation(None, self.tenant, self.generation)
            ref = {"schema_uri": D201.uri, **held.ref.to_json()}
            return {"target_ref": ref, "checkpoint_ref": None, "basis_refs": []}
        if operation == PUBLISH:
            shown = self.json(f"{GENERATIONS}/{self.generation}", "arch_c04_2")["document"]
            return {"release_manifest": shown, "review": approval(shown)}
        if operation == COMPARE:
            names = [r.release_id for r in self.records.published]
            first, last = (self.release(name) for name in (names[0], names[-1]))
            return {"before_ref": first, "after_ref": last, "query_ref": None,
                    "temporal_mode": "as_published", "max_rows": 500}  # fmt: skip
        heads = [r for r in self.records.published if r.revision is not None]
        version, revision = (heads[0].release_id, heads[0].revision) if heads else (None, 0)
        head = {"scope_id": HOME, "kind": "release_head", "object_id": HOME, "version": version,
                "revision": revision}  # fmt: skip
        plan = {"schema_uri": E201, "kind": "ValidationPlan", "id": "row-query/1"}
        return {"scope": example()["scope_vector"][0], "component_refs": [],
                "expected_heads": [head], "validation_plan_ref": plan}  # fmt: skip

    def release(self, name: str) -> dict[str, Any]:
        """The reference of a release, as its read gives it."""
        found: dict[str, Any] = self.json(f"{RELEASES}/{name}", "arch_c05_2")["state"]["ref"]
        return found

    def path(self, operation: str) -> tuple[str | None, str]:
        name = self.generation
        return {
            VALIDATE: (name, f"{GENERATIONS}/{name}/validate"),
            PUBLISH: (name, f"{GENERATIONS}/{name}/publish"),
            CREATE: (None, GENERATIONS), COMPARE: (None, f"{RELEASES}/compare"),
        }[operation]  # fmt: skip

    def admission(self, operation: str, who: str = "author") -> Any:
        session, context = self.sessions[who]
        target = command_target(operation, self.path(operation)[0], context.tenant_id)
        return session.precondition(target)

    def send(
        self, operation: str, body: Any = None, key: str | None = None,
        if_match: str | None = None, who: str = "author", **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one command, sent exactly as a client does."""
        body = self.body(operation) if body is None else body
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = self.admission(operation, who)
            assert admitted.status_code == 200, admitted.content
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(
            self.path(operation)[1], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
        )
        return response, if_match, key

    def done(self, operation: str, code: str | None = None, **given: Any) -> Any:
        """The receipt of one command that must be admitted, and its job ends."""
        response, _, _ = self.send(operation, **given)
        assert response.status_code == 202, response.content
        receipt = json.loads(response.content)
        assert wire_valid(receipt, "Operation") == []
        if operation in (VALIDATE, PUBLISH):
            self.records.finish(code)
        return receipt

    def publish(self) -> str:
        """The generation is validated and published; the ID of its release."""
        self.done(VALIDATE)
        self.done(PUBLISH)
        return self.records.published[-1].release_id

    def publish_next(self) -> str:
        """Another generation is built, validated and published."""
        self.generation = self.records.build().generation_id
        return self.publish()


def entries(found: Any) -> list[str]:
    return [e["action"] for e in found["items"]]


def names(found: Any, member: str = "release_id") -> list[str]:
    return [row[member] for row in found["items"]]


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    registry = schema_registry().extend("RELEASES-TEST-ORACLE", selections)
    return reaching_by_name(SchemaValidator(registry))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201_DOCUMENT.uri, f"/$defs/{definition}", version=E201_DOCUMENT.version,
        digest=E201_DOCUMENT.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]


__all__ = [
    "COMPARE",
    "CREATE",
    "GENERATIONS",
    "HEADS",
    "PUBLISH",
    "RELEASES",
    "VALIDATE",
    "ReleaseRouteWorld",
    "approval",
    "entries",
    "example",
    "names",
    "wire_valid",
]
