"""Builders of the relation plan route tests: ``PlanRouteWorld`` signs in the owner account and a
principal of another tenant and mounts the owner of ``tests.support.relation_plan_routes`` for the
first one's tenant. ``ScriptedApplication`` is an apply whose act is scripted: what the real one
checks is ``tests/engine/relation_planning/test_applying.py``."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from functools import cache
from typing import Any

from engine.canonical_commits import CommitOutcomeUnknown
from engine.evaluation_design import E201
from engine.relation_planning import PLAN, Plan, PlanApplication, PlanRelease, RelationPlans
from engine.schemas import C202, D202, SchemaDocument, SchemaValidator, Selection, schema_registry
from engine.semantic_proposals import ProposalRefusal
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from tests.engine.evaluation_design.support import E201_DOCUMENT, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.relation_plan_routes import (
    PLANS,
    MountedPlans,
    PlansProvider,
    command_target,
    context_body,
)

CREATE, APPLY = "res_c07_4", "res_c07_5"
WIRES = ("Wire_res_c07_1", "Wire_res_c07_2", "Wire_res_c07_3", "Operation", "Problem",
         "ResourceState")  # fmt: skip
RECEIPT = {"kind": "CommitGroupReceipt", "id": "receipt:g", "version": "1", "digest": "e" * 64}


class ScriptedApplication(PlanApplication):
    """Applies by the next of ``script``: an exception to raise, or ``None``. Without a script it
    applies. A change whose outcome is unknown stays so until it is applied."""

    script: list[BaseException | None]

    def __init__(self, plans: RelationPlans, release: PlanRelease) -> None:
        unused: Any = object()
        super().__init__(plans, release, unused, unused, unused, unused)
        self.script, self.asked = [], list[Any]()

    def apply(
        self, conn: Any, realm: str, request: Any, *, tenant_id: str, actor: str
    ) -> tuple[Plan, Any]:
        self.asked.append(request)
        plan = self.plans.recorded(realm, request.plan, tenant_id=tenant_id)
        if plan is None:
            raise ProposalRefusal("absent", "plan_absent")
        error = self.script.pop(0) if self.script else None
        if isinstance(error, CommitOutcomeUnknown):
            self.plans.sending(plan, object())
        if error is not None:
            raise error
        self.plans.mark_applied(realm, plan, RECEIPT, actor, plan.state.head.recorded_at)
        found = self.plans.plan(realm, plan.plan_id, tenant_id=tenant_id)
        assert found is not None
        return found, RECEIPT


class PlanRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount, self.tenant = mount, context.tenant_id
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, "other-tenant@example.invalid")
        self.mounted = MountedPlans(
            tenant=self.tenant, start=T0 - timedelta(hours=1), clock=lambda: mount.now(),
            application=ScriptedApplication,
        )  # fmt: skip
        self.world, self.use = self.mounted.world, self.mounted.use
        self.application: Any = self.mounted.acts
        self.owner = mount.relation_planning = self.mounted.owner
        self.provider = mount.command_provider = PlansProvider(None, relation_plans=self.owner)
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        self.keys = 0
        self.contract = self.world.contract()
        self.facts = self.world.facts(self.contract)

    def now(self) -> datetime:
        found: datetime = self.mount.now()
        return found

    # --- reads ----------------------------------------------------------------------------------

    def get(self, path: str = PLANS, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str = PLANS, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def problem(self, response: Any) -> tuple[int, str]:
        body = json.loads(response.content)
        assert wire_valid(body, "Problem") == []
        return response.status_code, body["code"]

    # --- commands -------------------------------------------------------------------------------

    def body(self, **changes: Any) -> dict[str, Any]:
        return self.world.with_effect(self.world.body(self.contract, **changes))

    def admission(self, operation: str, plan: str | None = None, who: str = "author") -> Any:
        session, context = self.sessions[who]
        return session.precondition(command_target(operation, plan, context.tenant_id))

    def send(
        self, operation: str, body: Any, plan: str | None = None, who: str = "author",
        key: str | None = None, if_match: str | None = None, **guard: Any,
    ) -> tuple[Any, str, str]:  # fmt: skip
        """``(response, if_match, key)`` of one command, sent exactly as a client does."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            admitted = self.admission(operation, plan, who)
            assert admitted.status_code == 200, admitted.content
            if_match = str(json.loads(admitted.content)["admission_etag"])
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        path = PLANS if plan is None else f"{PLANS}/{plan}/apply"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key

    def created(self, body: Any = None, **options: Any) -> str:
        """The ID of a plan that must be recorded."""
        response, _, _ = self.send(CREATE, self.body() if body is None else body, **options)
        assert response.status_code == 202, response.content
        return str(json.loads(response.content)["target_ref"]["id"])

    def request(self, plan: str, **changes: Any) -> dict[str, Any]:
        """The E201 ``ApplyPlanRequest`` of the recorded plan."""

        def other(name: str) -> dict[str, Any]:
            return {"schema_uri": E201, "kind": "FixtureEvidence", "id": name, "version": "1",
                    "digest": "3" * 64}  # fmt: skip

        head = {"scope_id": "A", "kind": "scope", "object_id": "A", "version": "1", "revision": 1}
        return {
            "plan_ref": self.json(f"{PLANS}/{plan}")["state"]["ref"],
            "validation_ref": other("validation"), "review_refs": [], "evaluation_refs": [],
            "impact_ref": other("impact"), "expected_heads": [head],
            "activation_binding_ref": other("activation") | {"schema_uri": C202.uri}, **changes,
        }  # fmt: skip

    def without_effect(self) -> dict[str, Any]:
        return self.body() | {"effect": None}

    def unsure(self) -> None:
        """Nobody can say whether the frame is complete."""
        self.world.pairs.add(replace(self.facts, complete=None))


@cache
def _oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("RELATION-PLANS-TEST-ORACLE", selections))


def _issues(instance: Any, document: SchemaDocument, definition: str) -> list[str]:
    found = _oracle().validate(
        instance, document.uri, f"/$defs/{definition}", version=document.version,
        digest=document.sha256,
    )  # fmt: skip
    return [f"{i.instance_path}: {i.message}" for i in found.issues]


def wire_valid(instance: Any, definition: str) -> list[str]:
    """The wire's validation messages (empty: valid). A plan names D201 by its file, which the
    validator resolves only from D202's own base: each is validated there, and the rest of the
    wire without it."""
    if definition == WIRES[0]:
        found = [i for plan in instance["items"] for i in _issues(plan, D202, PLAN)]
        return found + _issues(instance | {"items": []}, E201_DOCUMENT, definition)
    if definition == WIRES[1]:
        assert set(instance) == {"state", "document"}
        found = _issues(instance["document"], D202, PLAN)
        return found + _issues(instance["state"], E201_DOCUMENT, "ResourceState")
    return _issues(instance, E201_DOCUMENT, definition)


__all__ = ["APPLY", "CREATE", "RECEIPT", "PlanRouteWorld", "wire_valid"]
