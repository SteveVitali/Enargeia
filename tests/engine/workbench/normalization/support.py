"""Builders of the normalization route tests.

``NormalizationRouteWorld`` signs in the owner account and a principal of another tenant and mounts
the owner of ``tests.support.normalization_routes`` for the first one's tenant. ``command`` sends
one command exactly as a client does: the precondition read, then the POST with its key and
If-Match.
"""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import D202, SchemaValidator, Selection, schema_registry, schema_validator
from engine.semantic_rules import plain
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.normalization_routes import (
    PATHS,
    RUNS,
    NormalizationProvider,
    command_target,
    context_body,
    mount_normalization,
)

PREVIEW, EXECUTE = "res_c01_5", "e201_semantic_execute"
RUN = "d202-normalize-AB"
WIRES = ("Wire_res_c01_1", "Wire_res_c01_2", "Wire_res_c01_3", "Operation", "Problem")


class NormalizationRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = mount_normalization(self.tenant)
        self.world, self.records = self.mounted.world, self.mounted.records
        self.owner = self.mounted.owner
        self.provider = NormalizationProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.normalization = self.owner
        self.keys = 0

    @property
    def request(self) -> dict[str, Any]:
        return copy.deepcopy(self.world.request)

    def get(self, path: str = "", who: str = "author") -> Any:
        return self.sessions[who][0].get(RUNS + path)

    def json(self, path: str = "", who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def admission(self, operation: str, who: str = "author") -> str:
        session, context = self.sessions[who]
        pre = session.precondition(command_target(operation, context.tenant_id))
        assert pre.status_code == 200, pre.content
        return str(json.loads(pre.content)["admission_etag"])

    def command(
        self, operation: str, body: Any = None, who: str = "author", key: str | None = None,
        if_match: str | None = None, **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one command."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if_match = if_match or self.admission(operation, who)
        sent = {
            "context": context_body(context.tenant_id, **guard),
            "input": self.request if body is None else body,
        }
        key = key or f"key-{self.keys}"
        response = session.post(
            PATHS[operation], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
        )
        return response, if_match, key

    def accepted(self, operation: str, body: Any = None, **options: Any) -> Any:
        """The receipt of one command that must succeed."""
        response, _, _ = self.command(operation, body, **options)
        assert response.status_code == 202, response.content
        return json.loads(response.content)

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    def recorded(self) -> dict[str, Any]:
        """The result of the last committed record, as the kernel made it."""
        found: dict[str, Any] = plain(self.records.rows[-1][1].run.result)
        return found

    def kept(self) -> list[tuple[str, str]]:
        """Each committed record as ``(mode, run ID)``."""
        return [(k.mode, k.request["run_id"]) for _, k in self.records.rows]


@cache
def wire_oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("NORMALIZATION-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid). The one validator resolves D202's own
    references from D202 only, so each ``NormalizeResult`` is judged there and the E201 members
    around it here."""
    results: list[Any] = []
    if definition == "Wire_res_c01_1":
        results, instance = instance["items"], instance | {"items": []}
    if definition == "Wire_res_c01_2":
        assert instance.keys() == {"state", "document"}
        results, instance, definition = [instance["document"]], instance["state"], "ResourceState"
    issues = [
        *wire_oracle().validate(
            instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
        ).issues,
        *(i for r in results for i in schema_validator().validate(
            r, D202.uri, "/$defs/NormalizeResult", version=D202.version, digest=D202.sha256
        ).issues),
    ]  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in issues]
