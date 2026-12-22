"""Builders of the C201-UI06 route tests.

``AdmissionRouteWorld`` signs in the owner account (the author, appointed source assessor in the
fixture policy registry), a second principal joined to the author's tenant (the review owner,
appointed accountable operator) and an outsider of another tenant; installs the catalog owner's
and the admission owner's handlers on the mounted runtime's command registry; connects the fixture
``CatalogProvider`` (extended to the admission purpose) and a permitting identity witness. The
shipped identity has no membership endpoint (one owner per tenant), so ``member_session`` moves the
second account's one membership into the author's tenant before it signs in: a fixture stand-in,
never identity evidence (D-DISC01B-3). ``command`` runs one command exactly as a client does: the
precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from typing import Any

from django.test import Client

from engine.workbench.admission import ADMISSION_PURPOSE, CandidateAdmissionOwner
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, PathParameter, TargetHead
from engine.workbench.registration import GrantScope
from engine.workbench.routes import ADMISSION_ROUTES, SOURCE_CATALOG_ROUTES
from engine.workbench.source_catalog import CATALOG_PURPOSE, SourceCatalogOwner
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import (
    ORIGIN,
    PASSWORD,
    ControlWitness,
    Fields,
    active,
    form,
    post,
)
from tests.support.admission import AdmissionWorld
from tests.support.source_catalog import BUDGET_ROOT, REALM, CatalogProvider, catalog_object
from tests.support.use_policy import T0 as POLICY_T0

MEMBER_MAILBOX = "member@example.invalid"
OUTSIDER_MAILBOX = "outsider@example.invalid"
ROUTES = {op: path for path, method, op in (*SOURCE_CATALOG_ROUTES, *ADMISSION_ROUTES)
          if method == "POST"}  # fmt: skip
CANDIDATES = "/v1/engine/candidates"


def purpose_of(operation_id: str) -> str:
    return ADMISSION_PURPOSE if operation_id.startswith("c201_ui06") else CATALOG_PURPOSE


def member_session(mount: Any, mailbox: str, tenant_id: str | None) -> tuple[Session, Any]:
    """A signed-in principal: of its own new tenant, or (``tenant_id``) of an existing one
    (module docstring: a fixture stand-in for the absent membership endpoint)."""
    identity = mount.identity
    before = set(identity._memberships)
    proof = identity.begin_signup(mailbox, mount.now(), "local")
    identity.verify_mailbox(proof.code, PASSWORD, "restricted", mount.now())
    if tenant_id is not None:
        with identity._lock:
            for membership_id in set(identity._memberships) - before:
                identity._memberships[membership_id].tenant_id = tenant_id
    client = Client(
        enforce_csrf_checks=True, HTTP_HOST="localhost:8000", **{"wsgi.multiprocess": False}
    )
    data = form(client, "/signin")
    signed = post(client, "/signin", {**data, "email": mailbox, "password": PASSWORD})
    assert signed.status_code == 200
    token = Fields(client.get("/workbench").content).csrf
    context = identity.authenticate_session(client.session["workbench_credential"], mount.now())
    assert tenant_id is None or context.tenant_id == tenant_id
    return Session(client, token, ORIGIN), context


class AdmissionProvider(CatalogProvider):
    """The catalog provider, with the admission owner's candidate head for a triage."""

    admission: CandidateAdmissionOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if operation_id.startswith("c201_ui06") and self.admission is not None:
            return self.admission.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


def context_body(tenant_id: str, operation_id: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic admission fixture; no live authority",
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


class AdmissionRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        # The policy fixtures' own synthetic clock (illustrative, never an observation): the
        # sessions are signed in on it so every command runs after the recorded policy facts.
        mount.now = lambda: POLICY_T0
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(
            client.session["workbench_credential"], POLICY_T0
        )
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["operator"] = member_session(mount, MEMBER_MAILBOX, context.tenant_id)
        self.sessions["outsider"] = member_session(mount, OUTSIDER_MAILBOX, None)
        appointments = {
            self.principal("author"): frozenset({"source_assessor"}),
            self.principal("operator"): frozenset({"accountable_operator"}),
            self.principal("outsider"): frozenset({"source_assessor", "accountable_operator"}),
        }
        self.catalog_owner = SourceCatalogOwner(_catalog(), catalog())
        self.base = AdmissionWorld(appointments, self.catalog_owner.catalog)
        self.owner = CandidateAdmissionOwner(self.base.desk, catalog())
        self.provider = AdmissionProvider(self.catalog_owner)
        self.provider.admission = self.owner
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(
            self.catalog_owner.install(CommandRegistry(catalog()))
        )
        mount.source_catalog = self.catalog_owner
        mount.admission = self.owner
        self.keys = 0

    def principal(self, who: str) -> str:
        return str(self.sessions[who][1].principal_id)

    def tenant(self, who: str = "author") -> str:
        return str(self.sessions[who][1].tenant_id)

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
    ) -> Any:
        """``(response, if_match, key)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = self.base.tick()
        self.mount.now = lambda: moment
        session, context = self.sessions[who]
        if if_match is None:
            parameters = [] if identifier is None else [{"name": "id", "value": identifier}]
            target = {
                "operation_id": operation_id,
                "path_parameters": parameters,
                "realm": REALM,
                "tenant_id": context.tenant_id,
                "purpose": purpose_of(operation_id),
            }  # fmt: skip
            pre = session.precondition(target)
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        path = ROUTES[operation_id].replace("{id}", identifier or "")
        sent = {"context": context_body(context.tenant_id, operation_id), "input": body}
        key = key or f"key-{self.keys}"
        response = session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
        return response, if_match, key

    def ok(self, operation_id: str, body: Any, identifier: str | None = None, who: str = "author"
           ) -> dict[str, Any]:  # fmt: skip
        response, _, _ = self.command(operation_id, body, identifier, who)
        assert response.status_code == 202, response.content
        receipt: dict[str, Any] = json.loads(response.content)
        return receipt

    def create_candidate(self, who: str = "author") -> str:
        receipt = self.ok("c201_ui01_4", catalog_object(), who=who)
        candidate = str(receipt["result_refs"][0]["id"])
        self.base.candidate_id = candidate
        return candidate

    def review_body(self, candidate_ref: dict[str, Any], decision: str = "approve",
                    readouts: list[dict[str, Any]] | None = None) -> dict[str, Any]:  # fmt: skip
        e201 = "urn:enargeia:phase2:E201:contracts:1"
        opaque = {"schema_uri": e201 + "#/$defs/Rubric", "kind": "Rubric", "id": "rubric"}
        return {
            "candidate_ref": candidate_ref,
            "decision": decision,
            "rubric_ref": opaque,
            "readout_refs": readouts or [],
            "impact_ref": {**opaque, "kind": "Impact", "id": "impact"},
            "remaining_obligation_refs": [],
        }


def _catalog() -> Any:
    from engine.source_catalog import SourceCatalog

    return SourceCatalog()
