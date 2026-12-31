"""Builders of the reconciliation route tests: ``ReconciliationRouteWorld`` signs in the owner
account and a principal of another tenant and mounts the owner of
``tests.support.reconciliation_routes`` for the first one's tenant."""

from __future__ import annotations

import json
from functools import cache
from typing import Any

from engine.evaluation_design import E201
from engine.schemas import D202, SchemaValidator, Selection, schema_registry
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.paths import REPO_ROOT
from tests.support.reconciliation_routes import (
    QUESTIONS,
    MountedReconciliation,
    ReconciliationProvider,
    assertion_path,
)

WIRES = tuple(f"Wire_res_c08_{n}" for n in (1, 2, 3, 4))


class ReconciliationRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedReconciliation(tenant=self.tenant)
        self.world, self.records = self.mounted.world, self.mounted.world.records
        self.owner = mount.reconciliation = self.mounted.owner
        self.provider = mount.command_provider = ReconciliationProvider(None)

    def paths(self, name: str = "a") -> dict[str, str]:
        """The four reads of the question that the assertion ``name`` states."""
        held = next(h for h in self.records.held if h.row.identity.assertion_id == name)
        question = f"{QUESTIONS}/{held.row.question_id}"
        return {"list": QUESTIONS, "inspect": question, "history": f"{question}/history",
                "assertion": assertion_path(name)}  # fmt: skip

    def get(self, path: str = QUESTIONS, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = QUESTIONS, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]


def _named(body: Any) -> set[str]:
    """The definitions of its own document that ``body`` refers to."""
    if isinstance(body, list):
        return set().union(*map(_named, body))
    if not isinstance(body, dict):
        return set()
    found = set().union(*map(_named, body.values()))
    ref = body.get("$ref", "")
    return found | {ref.removeprefix("#/$defs/")} if ref.startswith("#/$defs/") else found


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with what the wires refer to: E201's own
    definitions, and D202's ``PairAssessment`` with its own."""
    defs = json.loads((REPO_ROOT / D202.path).read_text())["$defs"]
    pending, pairs = {"PairAssessment"}, set[str]()
    while pending:
        pairs |= pending
        pending = set().union(*(_named(defs[name]) for name in pending)) - pairs
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(document, f"/$defs/{name}")
        for document, uri, names in (
            (E201_DOCUMENT, E201, closure((*ROOTS, *WIRES, "Problem"))),
            (D202, D202.uri, sorted(pairs)),
        )
        for name in names
        if f"{uri}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("RECONCILIATION-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid)."""
    found = _oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return [f"{i.instance_path}: {i.message}" for i in found.issues]
