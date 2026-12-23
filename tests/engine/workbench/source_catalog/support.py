"""Builders of the source catalog and review-decision route tests.

``CatalogWorld`` signs in the owner account and an independent reviewer (separate accounts, each
its own tenant: the catalog is tenantless within its realm), installs the catalog owner's and the
review-decision owner's handlers on the mounted runtime's command registry (the review owner with
the fixture ``FixtureProfile`` kind registered), connects the fixture ``CatalogProvider`` and a
permitting identity witness. ``command`` runs one command exactly as a client does: the
precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.review_decisions import ReviewDecisionBook
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.review_decisions import REVIEW_PURPOSE, ReviewDecisionsOwner
from engine.workbench.routes import REVIEW_DECISION_ROUTES, SOURCE_CATALOG_ROUTES
from engine.workbench.source_catalog import CATALOG_PURPOSE, SourceCatalogOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.source_catalog import (
    BUDGET_ROOT,
    FIXTURE_KIND,
    REALM,
    CatalogProvider,
    FixtureReviewTarget,
    LosingCatalog,
)

REVIEWER_MAILBOX = "reviewer@example.invalid"
ROUTES = {
    op: path for path, method, op in (*SOURCE_CATALOG_ROUTES, *REVIEW_DECISION_ROUTES)
    if method == "POST"
}  # fmt: skip
OBJECTS = "/v1/engine/catalog/objects"
GROUPS = "/v1/engine/source-groups"


def purpose_of(operation_id: str) -> str:
    return REVIEW_PURPOSE if operation_id == "sem_review_decisions_create" else CATALOG_PURPOSE


def context_body(tenant_id: str, operation_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic source catalog fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": purpose_of(operation_id),
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str, operation_id: str, identifier: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": purpose_of(operation_id),
    }


class CatalogWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["reviewer"] = _second_session(mount, REVIEWER_MAILBOX)
        self.catalog = LosingCatalog()
        self.owner = SourceCatalogOwner(self.catalog, catalog())
        self.target = FixtureReviewTarget()
        self.reviews = ReviewDecisionsOwner(ReviewDecisionBook()).with_target(
            FIXTURE_KIND, self.target
        )
        self.provider = CatalogProvider(self.owner)
        mount.command_provider = self.provider
        mount.command_registry = self.reviews.install(
            self.owner.install(CommandRegistry(catalog()))
        )
        mount.source_catalog = self.owner
        mount.review_decisions = self.reviews
        self.keys = 0

    def principal(self, who: str) -> str:
        return str(self.sessions[who][1].principal_id)

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def command(
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(context.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(context.tenant_id, operation_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key
