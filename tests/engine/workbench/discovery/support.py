"""Builders of the C201-UI05/UI07 route tests.

``DiscoveryRouteWorld`` extends the admission route world (the author, a review owner of the
author's tenant, an evaluator and an outsider; the fixture ``CatalogProvider`` extended to the
discovery purpose; a permitting identity witness) with: the author tenant's seed catalog object
admitted for a metadata read through the policy registry by appointed fixture actors (library
acts, never identity evidence), a permitting ``access_document`` use review, a discovery registry
over the same desk and catalog with the synthetic portal (``tests.support.discovery``), and the
discovery owner installed on the mounted runtime's command registry. Iteration attempts are
admitted through a recording stand-in of the kernel bridge (the kernel itself is proved in
``tests/engine/discovery/test_iteration_jobs_pg.py``). ``command`` runs one command exactly as a
client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from typing import Any

from engine.discovery import DiscoveryCampaigns, IterationStart
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, StoredKinds
from engine.workbench.discovery import DISCOVERY_PURPOSE, DiscoveryOwner
from engine.workbench.routes import DISCOVERY_ROUTES
from tests.engine.workbench.admission.support import AdmissionRouteWorld
from tests.support.admission import use_scope
from tests.support.discovery import (
    SEED_URL,
    DiscoveryProvider,
    FixtureSource,
    admit_locator,
    campaign_document,
    cell,
    site,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM, catalog_object

E201 = "urn:enargeia:phase2:E201:contracts:1"
CAMPAIGNS = "/v1/engine/discovery-campaigns"
ROUTES = {op: path for path, method, op in DISCOVERY_ROUTES if method == "POST"}


def context_body(tenant_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic discovery fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": DISCOVERY_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


class DiscoveryRouteWorld(AdmissionRouteWorld):
    def __init__(self, mount: Any, client: Any) -> None:
        super().__init__(mount, client)
        base, tenant = self.base, self.tenant()
        created = base.catalog.create_object(
            REALM, catalog_object("catalog", ("NYC portal",)), "author", "cmd-seed-object",
            base.tick(), tenant_id=tenant,
        )  # fmt: skip
        base.candidate_id = created.ref.id
        admit_locator(base.catalog, created.ref.id, SEED_URL, base.tick())
        base.walk("provenance_checked")
        base.bind()
        base.triage(tenant_id=tenant)
        self.scope = use_scope(act="access_document")
        base.decide(self.scope)
        base.walk("active", decision="D-use")
        self.review = base.review(self.scope, tenant_id=tenant)
        self.source = FixtureSource(site())
        self.campaigns = DiscoveryCampaigns(base.desk, self.source)
        self.started: list[IterationStart] = []
        self.discovery = DiscoveryOwner(self.campaigns, catalog(), iterations=self.register)
        provider = DiscoveryProvider(self.catalog_owner)
        provider.admission = self.owner
        provider.discovery = self.discovery
        self.provider = provider
        mount.command_provider = provider
        # One authored-artifact lookup for both kind owners (the registry keeps exactly one).
        stored = StoredKinds((self.owner.stored_kind, self.discovery.stored_kind))
        registry = self.catalog_owner.install(CommandRegistry(catalog()))
        registry = self.owner.install(registry, stored)
        mount.command_registry = self.discovery.install(registry, stored)
        mount.discovery = self.discovery

    def register(self, start: IterationStart) -> str:
        self.started.append(start)
        return f"job-{start.iteration_id}-{start.start_ordinal}"

    def command(  # type: ignore[override]
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key)`` of one discovery command sent as a client sends it."""
        if not operation_id.startswith(("c201_ui05", "c201_ui07")):
            return super().command(operation_id, body, identifier, who, key, if_match)
        self.keys += 1
        moment = self.base.tick()
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            parameters = [] if identifier is None else [{"name": "id", "value": identifier}]
            target = {"operation_id": operation_id, "path_parameters": parameters,
                      "realm": REALM, "tenant_id": context.tenant_id,
                      "purpose": DISCOVERY_PURPOSE}  # fmt: skip
            pre = session.precondition(target)
            if pre.status_code != 200:
                return pre, None, None
            if_match = json.loads(pre.content)["admission_etag"]
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(context.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key

    def seed_body(self, **changes: Any) -> dict[str, Any]:
        c = cell()
        body = {
            "locator": "https://portal.example.test/catalog",
            "kind": "catalog",
            "coverage_cell_ref": {
                "schema_uri": E201 + "#/$defs/CoverageCell",
                "kind": c["kind"],
                "id": c["id"],
                "version": c["version"],
                "digest": c["digest"]["hex"],
            },
            "metadata_use_ref": self.review.ref.wire(),
            "reason": "the city's documented open-data portal",
        }
        body.update(changes)
        return body

    def campaign_body(self, seeds: list[str], **changes: Any) -> dict[str, Any]:
        body = campaign_document(seeds, self.review.evaluation.id,
                                 deadline=self.base.clock.replace(year=self.base.clock.year + 1),
                                 **changes)  # fmt: skip
        body["budget"]["root_id"] = BUDGET_ROOT
        return body

    def campaign(self) -> tuple[str, dict[str, Any]]:
        """A seed and a ready campaign, both made through HTTP; ``(campaign id, its state)``."""
        seeded = self.ok("c201_ui05_11", self.seed_body())
        seed_id = str(seeded["result_refs"][0]["id"])
        created = self.ok("c201_ui05_4", self.campaign_body([seed_id]))
        campaign_id = str(created["result_refs"][0]["id"])
        return campaign_id, self.json(f"{CAMPAIGNS}/{campaign_id}")["state"]

    def control(self, state: dict[str, Any]) -> dict[str, Any]:
        return {"target_ref": state["ref"], "checkpoint_ref": None, "basis_refs": []}
