"""Builders of the SEM-C02 and SEM-C03 route tests.

``KnowledgeRouteWorld`` signs in the owner account, a second member of its tenant (the
independent reviewer; a fixture membership move, D-DISC01B-3) and a principal of another
tenant, builds the in-process knowledge world of ``tests.support.semantic_knowledge`` on the
mount's clock, installs the semantic knowledge owner's handlers and the shared review-decision
handler (with the profile kind's target) on the mounted runtime's command registry, and connects
the fixture ``KnowledgeProvider`` and a permitting identity witness. ``command`` runs one command
exactly as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.semantic_knowledge import ProfileReviewTarget, SourceProfiles
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.review_decisions import REVIEW_PURPOSE, ReviewDecisionsOwner
from engine.workbench.routes import REVIEW_DECISION_ROUTES, SEMANTIC_KNOWLEDGE_ROUTES
from engine.workbench.semantic_knowledge import SEMANTIC_KNOWLEDGE_PURPOSE, SemanticKnowledgeOwner
from tests.engine.workbench.admission.support import member_session
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.semantic_knowledge import (
    KnowledgeProvider,
    KnowledgeWorld,
    admit_pinned_references,
    knowledge_world,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
REVIEWER_MAILBOX = "reviewer@example.invalid"
POSTS = {op: path for path, method, op in SEMANTIC_KNOWLEDGE_ROUTES if method == "POST"}
POSTS |= {op: path for path, method, op in REVIEW_DECISION_ROUTES}
PROFILES = "/v1/engine/semantic/source-profiles"
PACKAGES = "/v1/engine/semantic/packages"


class LosingProfiles(SourceProfiles):
    """Profiles whose next create is recorded and then loses its answer."""

    lose_next: bool = False

    def create(self, *args: Any, **kwargs: Any) -> Any:
        recorded = super().create(*args, **kwargs)
        if self.lose_next:
            self.lose_next = False
            raise ConnectionResetError("the profile's answer was lost after its effect")
        return recorded


def purpose_of(operation_id: str) -> str:
    return REVIEW_PURPOSE if operation_id.startswith("sem_review") else SEMANTIC_KNOWLEDGE_PURPOSE


def context_body(tenant_id: str | None, purpose: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic semantic knowledge fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {"tenant_id": tenant_id, "realm": REALM, "purpose": purpose,
                      "source_refs": [], "module_refs": []},
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }  # fmt: skip


def command_target(tenant_id: str, operation_id: str, identifier: str | None) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": purpose_of(operation_id),
    }


class KnowledgeRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), signed)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.sessions["reviewer"] = member_session(mount, REVIEWER_MAILBOX, signed.tenant_id)
        self.tenant: str = signed.tenant_id
        self.world: KnowledgeWorld = knowledge_world(T0)
        self.world.tenant = self.tenant
        for tenant in (self.tenant, self.sessions["other"][1].tenant_id):
            admit_pinned_references(self.world.references, tenant)
        self.world.profiles = LosingProfiles(
            self.world.evidence,
            self.world.book,
            references=self.world.references,
            clock=lambda: mount.now(),
        )
        self.world.packages.ontology = self.world.ontology
        target = ProfileReviewTarget(self.world.profiles)
        reviews = ReviewDecisionsOwner(self.world.book).with_target(
            "SemanticMappingProfile", target
        )
        self.owner = SemanticKnowledgeOwner(self.world.profiles, self.world.packages, catalog())
        self.provider = KnowledgeProvider(None, knowledge_owner=self.owner)
        mount.command_provider = self.provider
        mount.command_registry = reviews.install(self.owner.install(CommandRegistry(catalog())))
        mount.semantic_knowledge = self.owner
        mount.review_decisions = reviews
        self.keys = 0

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
    ) -> tuple[Any, str, str, dict[str, Any]]:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, purpose_of(operation_id)),
                "input": body}  # fmt: skip
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key, sent
