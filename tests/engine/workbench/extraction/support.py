"""Builders of the C201-UI12 route tests.

``ExtractionRouteWorld`` signs in the owner account and a principal of another tenant, builds the
ten-page document world of ``tests.support.extraction`` for the owner's tenant over a registry
that can lose one answer, installs the extraction owner's handlers on the mounted runtime's
command registry, and connects the fixture ``ExtractionProvider`` and a permitting identity
witness. ``command`` runs one command exactly as a client does: the precondition read, then the
POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.admission import EVALUATION_KIND, EVALUATION_SCHEMA
from engine.extraction import DOCUMENT_KIND, RUN_KIND, SCHEMA_OF
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry
from engine.workbench.extraction import EXTRACTION_PURPOSE, ExtractionOwner
from engine.workbench.routes import EXTRACTION_ROUTES
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.ontology_registry.support import _second_session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.extraction import (
    PDF,
    ExtractionProvider,
    ExtractionWorld,
    LosingExtractions,
    ScriptedExtractor,
    e201_ref,
    extraction_world,
    region,
    ten_page_output,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM

OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {op: path for path, method, op in EXTRACTION_ROUTES if method == "POST"}
DOCUMENTS = "/v1/engine/documents"
LOCATORS = "/v1/engine/locators"


def document_ref(document: Any, **changes: Any) -> dict[str, Any]:
    return {
        "schema_uri": SCHEMA_OF[DOCUMENT_KIND],
        "kind": DOCUMENT_KIND,
        "id": document.document_id,
        "version": "1",
        "digest": document.digest,
    } | changes


def plan_body(document: Any, **changes: Any) -> dict[str, Any]:
    return {
        "document_ref": document_ref(document),
        "page_indices": [7, 8, 9],
        "region_selectors": [region()],
        "extractor_ref": e201_ref("ExtractorContract", "fixture-ocr"),
        "output_schema_ref": e201_ref("ExtractionOutputSchema", "segments-v1"),
        "method": "ocr",
        "expected_representation_digest": document.evidence_sha256,
        "max_pages": 3,
    } | changes


def review_body(run: Any, **changes: Any) -> dict[str, Any]:
    return {
        "candidate_ref": {
            "schema_uri": SCHEMA_OF[RUN_KIND],
            "kind": RUN_KIND,
            "id": run.run_id,
            "version": run.version,
            "digest": run.digest,
        },
        "decision": "approve",
        "rubric_ref": e201_ref("Rubric", "key-review"),
        "readout_refs": [e201_ref("Readout", "second-read")],
        "impact_ref": e201_ref("Impact", "none"),
        "remaining_obligation_refs": [],
    } | changes


def context_body(tenant_id: str, admission: str | None, **guard: Any) -> dict[str, Any]:
    authority = (
        []
        if admission is None
        else [{"schema_uri": EVALUATION_SCHEMA, "kind": EVALUATION_KIND, "id": admission}]
    )
    return {
        "reason": "Isolated synthetic extraction fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": EXTRACTION_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": authority,
            **guard,
        },
        "evidence_refs": [],
    }


def command_target(tenant_id: str, operation_id: str) -> dict[str, Any]:
    return {
        "operation_id": operation_id,
        "path_parameters": [],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": EXTRACTION_PURPOSE,
    }


class ExtractionRouteWorld:
    def __init__(self, mount: Any, client: Any) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        context = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.sessions = {"author": (Session(client, token, ORIGIN), context)}
        self.sessions["other"] = _second_session(mount, OTHER_MAILBOX)
        self.world: ExtractionWorld = extraction_world(
            T0, tenant=context.tenant_id, registry=LosingExtractions
        )
        self.owner = ExtractionOwner(self.world.extractions, catalog())
        self.provider = ExtractionProvider(None)
        mount.command_provider = self.provider
        mount.command_registry = self.owner.install(CommandRegistry(catalog()))
        mount.extraction = self.owner
        self.keys = 0

    def get(self, path: str, who: str = "author") -> Any:
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "author") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def document(self, body: bytes = PDF) -> Any:
        return self.world.observe(self.world.acquire(body))

    def executed(self) -> Any:
        """A ten-page document whose OCR run executed (the worker acts in the library)."""
        run = self.world.plan(self.document())
        return self.world.execute(run, ScriptedExtractor(ten_page_output(self.world, run)))

    def command(
        self,
        operation_id: str,
        body: Any,
        who: str = "author",
        key: str | None = None,
        if_match: str | None = None,
        admission: str | None = "",
        authority: list[dict[str, Any]] | None = None,
        **guard: Any,
    ) -> Any:
        """``(response, if_match, key, sent)`` of one command sent as a client sends it."""
        self.keys += 1
        moment = T0 + timedelta(minutes=10, seconds=self.keys)
        self.mount.now = lambda: moment
        self.world.acquisition.clock_at[0] = moment
        session, context = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(context.tenant_id, operation_id))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        cited = self.world.review if admission == "" else admission
        sent = {"context": context_body(context.tenant_id, cited, **guard), "input": body}
        if authority is not None:
            sent["context"]["guard"]["authority_refs"] = authority
        key = key or f"key-{self.keys}"
        response = session.post(
            POSTS[operation_id], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
        )
        return response, if_match, key, sent
