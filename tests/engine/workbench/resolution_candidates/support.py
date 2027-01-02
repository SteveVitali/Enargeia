"""Builders of the candidate route tests: ``CandidateRouteWorld`` signs in the owner account and a
principal of another tenant and mounts the owner of ``tests.support.resolution_candidate_routes``
for the first one's tenant."""

from __future__ import annotations

import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import D202, SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.resolution_candidate_routes import (
    CANDIDATES,
    RUNS,
    CandidatesProvider,
    MountedCandidates,
    command_target,
    context_body,
    task,
)
from tests.support.resolution_candidates import UNREGISTERED, schema_problems
from tests.support.schemas import reaching_by_name

RUN = "res_c02_5"
WIRES = ("Wire_res_c02_1", "Wire_res_c02_2", "Wire_res_c02_3", "CommandContext", "Operation",
         "Problem")  # fmt: skip


class CandidateRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedCandidates(tenant=self.tenant, clock=lambda: mount.now())
        self.records = self.mounted.records
        self.owner = mount.resolution_candidates = self.mounted.owner
        self.provider = mount.command_provider = CandidatesProvider(None, candidates=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0

    def get(self, path: str = CANDIDATES, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = CANDIDATES, who: str = "author") -> Any:
        """A read that must answer, by its closed wire."""
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        assert response["Cache-Control"] == "no-store, private"
        found = json.loads(response.content)
        place = path.partition("?")[0].removeprefix(CANDIDATES)
        wire = "1" if not place else "3" if place.endswith("/history") else "2"
        assert wire_valid(found, f"Wire_res_c02_{wire}") == []
        return found

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    def send(
        self, body: Any = None, *, key: str | None = None, if_match: str | None = None,
        who: str = "author", **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one command, sent exactly as a client does."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = session.precondition(command_target(RUN, context.tenant_id))
            assert admitted.status_code == 200, admitted.content
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard),
                "input": task() if body is None else body}  # fmt: skip
        # ``Wire_res_c02_5`` is exactly these two; its own body has an annotation that no registry
        # takes. A test that sends another input says itself what is wrong with it.
        assert wire_valid(sent["context"], "CommandContext") == []
        assert body is not None or schema_problems(sent["input"], "ResolutionTask") == []
        key = key or f"key-{self.keys}"
        response = session.post(RUNS, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires and what
    of D202 they name."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    selections += [
        Selection(D202, f"/$defs/{name}")
        for name in UNREGISTERED
        if f"{D202.uri}#/$defs/{name}" not in registered
    ]
    registry = schema_registry().extend("CANDIDATES-TEST-ORACLE", selections)
    return reaching_by_name(SchemaValidator(registry))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201_DOCUMENT.uri, f"/$defs/{definition}", version=E201_DOCUMENT.version,
        digest=E201_DOCUMENT.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]
