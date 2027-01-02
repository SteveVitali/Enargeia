"""Builders of the repair route tests: ``RepairRouteWorld`` signs in the owner account and a
principal of another tenant and mounts the owner that ``build`` makes for the first one's tenant."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.repair_runs import ControlReceipt, Receipt
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.repair_routes import (
    OBLIGATIONS,
    PATHS,
    RUNS,
    MountedRepairs,
    RepairsProvider,
    command_target,
    context_body,
)
from tests.support.repair_runs import BARRIER, CLEANED, CONTROL, node_plan
from tests.support.schemas import reaching_by_name

WIRES = (*(f"Wire_res_c09_{n}" for n in (1, 2, 3)), *(f"Wire_res_c14_{n}" for n in (1, 2, 3, 4)),
         "CommandContext", "ControlInput", "WorkDisposition", "Operation", "Problem")  # fmt: skip


D202 = "urn:enargeia:engine-phase2:D202:contracts:1"
REQUEST, PAUSE, RESUME, CANCEL, REPLAN, DISPOSE = (
    "res_c09_4", "res_c09_5", "res_c09_6", "res_c09_7", "res_c09_8", "res_c14_5",
)  # fmt: skip
ONE = "repair-1"
CLEANED_REF = {"schema_uri": D202, **CLEANED}


class RepairRouteWorld:
    def __init__(self, mount: Any, client: Any, build: Callable[[str], MountedRepairs]) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = build(self.tenant)
        self.world, self.store = self.mounted.world, self.mounted.owner.store
        self.me = str(context.principal_id)
        self.mounted.member(self.me)
        self.owner = mount.repairs = self.mounted.owner
        self.provider = mount.command_provider = RepairsProvider(None, repairs=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0

    def get(self, path: str = RUNS, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = RUNS, who: str = "author") -> Any:
        """A read that must answer, by its closed wire."""
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        assert response["Cache-Control"] == "no-store, private"
        found = json.loads(response.content)
        assert wire_valid(found, f"Wire_{_read_of(path)}") == []
        return found

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    def _precondition(self, operation: str, identifier: str | None, who: str) -> Any:
        session, context = self.sessions[who]
        return session.precondition(command_target(operation, context.tenant_id, identifier))

    def admission(self, operation: str, identifier: str | None = None) -> str:
        """The ``If-Match`` of a command that is not sent yet."""
        admitted = self._precondition(operation, identifier, "author")
        assert admitted.status_code == 200, admitted.content
        return str(json.loads(admitted.content)["admission_etag"])

    def send(
        self, operation: str, body: Any, identifier: str | None = None, *, key: str | None = None,
        if_match: str | None = None, who: str = "author", reason: str | None = None,
        evidence: Any = (), **guard: Any,
    ) -> Any:  # fmt: skip
        """One command, sent exactly as a client does."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = self._precondition(operation, identifier, who)
            if admitted.status_code != 200:
                return admitted
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        sent["context"]["evidence_refs"] = list(evidence)
        if reason is not None:
            sent["context"]["reason"] = reason
        assert wire_valid(sent["context"], "CommandContext") == []
        self.sent = (if_match, key or f"key-{self.keys}")
        path = PATHS[operation].replace("{id}", identifier or "")
        return session.post(path, sent, HTTP_IDEMPOTENCY_KEY=self.sent[1], HTTP_IF_MATCH=if_match)

    def done(self, operation: str, body: Any, identifier: str | None = None, **more: Any) -> Any:
        """The receipt of a command that must be accepted."""
        response = self.send(operation, body, identifier, **more)
        receipt = json.loads(response.content)
        assert response.status_code == 202, receipt
        assert wire_valid(receipt, "Operation") == []
        return receipt


def of(ref: Any) -> dict[str, Any]:
    """A reference of a repair's record as the wire has it."""
    return {"schema_uri": D202, **ref}


def before_it(routes: RepairRouteWorld) -> Any:
    return routes.world.written(), dict(routes.world.conn.jobs)


def kept(routes: RepairRouteWorld, response: Any, before: Any) -> tuple[int, str]:
    """A refusal that left every row as it was, and no job behind."""
    assert before_it(routes) == before
    return routes.problem(response)


def decided(routes: RepairRouteWorld) -> Any:
    """``repair-2`` with the receipt of a repair by control alone."""
    run = routes.mounted.begin("another", "repair-2", containment=node_plan(complete=True))
    routes.world.fixture.control = ControlReceipt(CONTROL, "repair-2-effect", BARRIER)
    ready = routes.world.ready(run)
    return routes.world.go(ready, "propagating", receipt=Receipt("control_only", CONTROL))


def _read_of(path: str) -> str:
    place, _, _ = path.partition("?")
    root, operations = (RUNS, "res_c09") if place.startswith(RUNS) else (OBLIGATIONS, "res_c14")
    rest = place.removeprefix(root)
    if rest.endswith("/obligations"):
        return "res_c14_4"
    return f"{operations}_{1 if not rest else 3 if rest.endswith('/history') else 2}"


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    registry = schema_registry().extend("REPAIRS-TEST-ORACLE", selections)
    return reaching_by_name(SchemaValidator(registry))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201_DOCUMENT.uri, f"/$defs/{definition}", version=E201_DOCUMENT.version,
        digest=E201_DOCUMENT.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]
