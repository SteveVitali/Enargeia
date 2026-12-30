"""Builders of the E201 economic scenario and cost readout route tests.

``EconomicsRouteWorld`` signs in the owner account and a principal of another tenant, builds one
``ScenarioBook`` under the F201 allocation policy reference, installs the owner's handler on the
mounted runtime's command registry and connects ``EconomicsProvider``, the catalog provider with
the ``cost accounting`` purpose's own operations and permissions. ``command`` sends one command as
a client does, one second after the last: the precondition read, then the POST with its key and
If-Match. Every number
sent is exactly a binary float (the shared transport carries no other, D-SEM03A-5).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import cache
from typing import Any

from engine.economics import ScenarioBook
from engine.schemas import SchemaValidator, Selection, schema_registry
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.economics import COMMANDS, ECONOMICS_PURPOSE, READS, EconomicsOwner
from tests.engine.evaluation_design.support import E201_DOCUMENT, E201_SHA256, ROOTS, closure
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.economics import ALLOCATION_POLICY, E201, scenario_body
from tests.support.source_catalog import BUDGET_ROOT, REALM, CatalogProvider, grant

OTHER_MAILBOX = "other-tenant@example.invalid"
SCENARIOS = "/v1/engine/cost-scenarios"
READOUTS = "/v1/engine/cost-readouts"


def economics_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == ECONOMICS_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class EconomicsProvider(CatalogProvider):
    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = economics_grant(
            context.principal_id, context.tenant_id, context.principal_scope_ref, now, purpose,
            policy_epoch=self.epoch,
        )  # fmt: skip
        return replace(scope, permissions=scope.permissions - self.removed)


@dataclass
class FixtureActualReadouts:
    """The actual readouts seam: answers exactly the documents and the omissions beside them that
    the test put there."""

    readouts: dict[tuple[str, str], Mapping[str, Any]] = field(default_factory=dict)
    omissions: dict[tuple[str, str], set[str]] = field(default_factory=dict)

    def readout(
        self, realm: str, tenant_id: str, readout_id: str, now: datetime
    ) -> tuple[Mapping[str, Any] | None, set[str]]:
        key = (tenant_id, readout_id)
        return self.readouts.get(key), self.omissions.get(key, set())


def actual_readout(**changes: Any) -> dict[str, Any]:
    """An actual readout of one attempt (cost unknown) and one paid cash entry (binary floats)."""
    receipt = {"schema_uri": "urn:enargeia:phase2:J1:contracts:1", "kind": "J1.CashEntry",
               "id": "cash-1"}  # fmt: skip
    body = {
        "basis": "actual",
        "period_start": "2026-01-01T00:00:00Z",
        "period_end": "2026-01-31T00:00:00Z",
        "root_refs": [{"schema_uri": E201, "kind": "BudgetLedger", "id": "root-1"}],
        "lines": [
            {"line_id": "attempt-1", "effect_key": "e1", "attempt_id": "a1", "scenario_ref": None,
             "stage": "semantic", "cash": None, "currency": None, "active_seconds": None,
             "wait_seconds": None, "basis": "unknown", "receipt_ref": None},
            {"line_id": "cash-1", "effect_key": None, "attempt_id": None, "scenario_ref": None,
             "stage": "hosting", "cash": 12.5, "currency": "USD", "active_seconds": None,
             "wait_seconds": None, "basis": "actual", "receipt_ref": receipt},
        ],
        "known_subtotals": [{"currency": "USD", "amount": 12.5}],
        "unpriced_categories": ["semantic"],
        "whole_cost_known": False,
        "correct_useful_count": None,
        "cost_per_correct_useful": None,
        "allocation_policy_ref": dict(ALLOCATION_POLICY),
    }  # fmt: skip
    body.update(changes)
    return body


def context_body(tenant_id: str | None) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic economics fixture; no live authority, no price",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {"tenant_id": tenant_id, "realm": REALM, "purpose": ECONOMICS_PURPOSE,
                      "source_refs": [], "module_refs": []},
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
        },
        "evidence_refs": [],
    }  # fmt: skip


def http_scenario(**changes: Any) -> dict[str, Any]:
    """The one-rate scenario with binary-float numbers only: 12 attempts at 0.25 USD."""
    rate = dict(scenario_body()["rates"][0], cash_per_unit=0.25)
    return scenario_body(rates=[rate], **changes)


class EconomicsRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.tenant: str = signed.tenant_id
        self.actual = FixtureActualReadouts()
        self.book = ScenarioBook(ALLOCATION_POLICY)
        self.owner = EconomicsOwner(self.book, catalog(), self.actual)
        self.provider = EconomicsProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.economics = self.owner
        mount.now = lambda: T0
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def command(self, body: Any, who: str = "author") -> Any:
        self.keys += 1
        # One admission admits one command: each command is admitted at its own instant.
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        target = {
            "operation_id": "e201_economicscenario_propose",
            "path_parameters": [],
            "realm": REALM,
            "tenant_id": signed.tenant_id,
            "purpose": ECONOMICS_PURPOSE,
        }
        pre = session.precondition(target)  # fmt: skip
        assert pre.status_code == 200, pre.content
        sent = {"context": context_body(signed.tenant_id), "input": body}
        return session.post(SCENARIOS, sent, HTTP_IDEMPOTENCY_KEY=f"key-{self.keys}",
                            HTTP_IF_MATCH=json.loads(pre.content)["admission_etag"])  # fmt: skip


WIRES = ("Wire_e201_economicscenario_inspect", "Wire_e201_cost_inspect")


@cache
def wire_oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the E201 closure of the wires."""
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, *WIRES, "Operation"))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    return SchemaValidator(schema_registry().extend("ECONOMICS-TEST-ORACLE", selections))


def wire_valid(instance: Any, definition: str) -> list[str]:
    result = wire_oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return [f"{i.instance_path}: {i.message}" for i in result.issues]
