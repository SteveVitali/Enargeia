"""Builders of the C201-UI17 route tests: the signed-in owner over one mounted containment owner.

``ContainmentWorld`` signs in the workbench owner account, builds an F6 authority over a
synthetic policy world (seeded lineage, a proposed barrier, a queued run), installs the
containment owner's handlers on the mounted runtime's command registry and connects the fixture
``ContainmentProvider``. ``command`` runs one command exactly as a client does: the precondition
read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.containment import CONTAINMENT_PURPOSE, ContainmentOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.containment import BUDGET_ROOT, REALM, ContainmentProvider, seed_world
from tests.support.provenance import authority
from tests.support.use_policy import World

ROUTES = {
    "c201_ui17_1": "/v1/engine/lineage-impact",
    "c201_ui17_3": "/v1/engine/containment-commands",
    "c201_ui17_4": "/v1/engine/recovery-plans",
}
E201 = "urn:enargeia:phase2:E201:contracts:1"


def context_body(tenant_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic containment fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": CONTAINMENT_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


class ContainmentWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        self.context = mount.identity.authenticate_session(
            client.session["workbench_credential"], T0
        )
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.session = Session(client, token, ORIGIN)
        self.authority = authority(World().registry)
        seed_world(self.authority, self.context.tenant_id, T0)
        self.owner = ContainmentOwner(self.authority, catalog())
        self.provider = ContainmentProvider(self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.containment = self.owner
        self.keys = 0

    def json(self, path: str) -> Any:
        response = self.session.get(path)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def runs(self) -> dict[str, Any]:
        return self.json("/v1/engine/recovery-runs")

    def command(
        self,
        operation_id: str,
        body: Any,
        key: str | None = None,
        prepare_only: bool = False,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        target = {
            "operation_id": operation_id,
            "path_parameters": [],
            "realm": REALM,
            "tenant_id": self.context.tenant_id,
            "purpose": CONTAINMENT_PURPOSE,
        }
        pre = self.session.precondition(target)
        assert pre.status_code == 200, pre.content
        if_match = json.loads(pre.content)["admission_etag"]
        used = key or f"key-{self.keys}"
        if prepare_only:
            return None, if_match, used
        sent = {"context": context_body(self.context.tenant_id, **guard), "input": body}
        response = self.session.post(
            ROUTES[operation_id], sent, HTTP_IDEMPOTENCY_KEY=used, HTTP_IF_MATCH=if_match
        )
        return response, if_match, used


def ref(kind: str, identifier: str, version: str | None = None) -> dict[str, Any]:
    out = {"schema_uri": E201, "kind": kind, "id": identifier}
    if version is not None:
        out |= {"version": version, "digest": "e" * 64}
    return out


def graph(*roots: dict[str, Any], **change: Any) -> dict[str, Any]:
    return {
        "root_refs": list(roots),
        "direction": "both",
        "edge_kinds": [],
        "max_depth": 3,
        "max_nodes": 200,
        "max_edges": 500,
        "cut_ref": ref("KnowledgeCut", "cut-now"),
    } | change


def control(kind: str, identifier: str, checkpoint: str | None, *basis: dict[str, Any]) -> Any:
    return {
        "target_ref": ref(kind, identifier),
        "checkpoint_ref": None if checkpoint is None else ref(kind, identifier, checkpoint),
        "basis_refs": list(basis),
    }
