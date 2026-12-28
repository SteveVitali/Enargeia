"""Builders of the ARCH-C17/C18 route tests (ADR-221).

``QualificationWorld`` signs in the tenant owner, a second member of the owner's tenant and a
principal of another tenant, installs ``QualificationOwner`` with ``FixtureCases`` and
``FixtureSources`` on the mounted runtime's one command registry and connects
``QualificationProvider`` and a permitting witness. ``command`` sends a command exactly as a
client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, Ref
from engine.workbench.qualification import QUALIFICATION_PURPOSE, QualificationOwner
from engine.workbench.routes import QUALIFICATION_ROUTES
from tests.engine.workbench.admission.support import member_session
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import ORIGIN, T0, ControlWitness, Fields, active
from tests.support.qualification import FixtureCases, FixtureSources, QualificationProvider
from tests.support.source_catalog import BUDGET_ROOT, REALM

POSTS = {op: path for path, method, op in QUALIFICATION_ROUTES if method == "POST"}
TEST_URI = "urn:enargeia:test:qualification:1"


def ref(kind: str, identifier: str, version: str | None = None) -> dict[str, Any]:
    if version is None:
        return Ref(TEST_URI, kind, identifier).wire()
    return Ref(TEST_URI, kind, identifier, version, "a" * 64).wire()


def evaluation(**changes: Any) -> dict[str, Any]:
    body = {
        "name": "pg18-runtime", "version": "1", "expected_previous": None,
        "component_versions": [ref("Component", "python", "3.13.18")],
        "writer_version_ref": ref("Release", "writer", "1"),
        "reader_version_refs": [ref("Release", "reader", "1")],
        "format_features": ["engine-cjson/1"],
        "schema_versions": [ref("Schema", "core", "1")],
        "positive_case_refs": [ref("Case", "positive-1")],
        "negative_case_refs": [ref("Case", "negative-1")],
        "workload_ids": ["fixture-workload"], "max_elapsed_ms": 1000,
        "activation_allowed": False,
    }  # fmt: skip
    return body | changes


def bundle(**changes: Any) -> dict[str, Any]:
    body = {
        "name": "incident-1", "version": "1", "expected_previous": None,
        "component_refs": [], "job_refs": [], "from": "2026-12-28T11:00:00Z",
        "until": "2026-12-28T12:00:00Z", "include": ["health", "error_codes"],
        "redaction_policy_ref": ref("RedactionPolicy", "default", "1"),
        "recipient_ref": ref("Recipient", "operator"), "purpose": "Diagnose a fixture incident",
        "retention_seconds": 86400, "max_bytes": 65536,
        "include_secret_values": False, "include_source_payloads": False,
    }  # fmt: skip
    return body | changes


def context_body(tenant_id: str | None, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic qualification fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": QUALIFICATION_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": BUDGET_ROOT,
            "authority_refs": [],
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
        "purpose": QUALIFICATION_PURPOSE,
    }


class QualificationWorld:
    def __init__(self, mount: Any, client: Any, *, connect: bool = True) -> None:
        active(mount, client)
        token = Fields(client.get("/workbench").content).csrf
        signed = mount.identity.authenticate_session(client.session["workbench_credential"], T0)
        mount.identity.control = ControlWitness()
        self.mount = mount
        self.tenant: str = signed.tenant_id
        self.sessions: dict[str, tuple[Session, Any]] = {
            "owner": (Session(client, token, ORIGIN), signed)
        }
        mount.now = lambda: T0
        self.sessions["member"] = member_session(mount, "qualification-member@example.invalid",
                                                 self.tenant)  # fmt: skip
        self.sessions["other"] = member_session(mount, "qualification-other@example.invalid", None)
        self.cases = FixtureCases()
        self.sources = FixtureSources()
        self.owner = QualificationOwner(catalog(), cases=self.cases, sources=self.sources)
        self.provider = QualificationProvider(None)
        self.keys = 0
        if connect:
            registry = self.owner.install(CommandRegistry(catalog()))
            mount.command_provider = self.provider
            mount.command_registry = registry
            mount.qualification = self.owner

    def principal(self, who: str) -> str:
        principal: str = self.sessions[who][1].principal_id
        return principal

    def tick(self) -> None:
        self.keys += 1
        moment = T0 + timedelta(seconds=self.keys)
        self.mount.now = lambda: moment

    def get(self, path: str, who: str = "owner") -> Any:
        self.tick()
        return self.sessions[who][0].get(path)

    def json(self, path: str, who: str = "owner") -> Any:
        response = self.get(path, who)
        assert response.status_code == 200, response.content
        return json.loads(response.content)

    def command(
        self, operation_id: str, body: Any, who: str = "owner", key: str | None = None,
        if_match: str | None = None, **guard: Any,
    ) -> Any:  # fmt: skip
        self.tick()
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, **guard), "input": body}
        key = key or f"key-{self.keys}"
        return session.post(POSTS[operation_id], sent, HTTP_IDEMPOTENCY_KEY=key,
                            HTTP_IF_MATCH=if_match)  # fmt: skip

    def accepted(self, operation_id: str, body: Any, **kw: Any) -> Any:
        response = self.command(operation_id, body, **kw)
        assert response.status_code == 202, response.content
        return json.loads(response.content)


def code(response: Any) -> tuple[int, str]:
    return response.status_code, json.loads(response.content)["code"]


__all__ = ["QualificationWorld", "bundle", "code", "command_target", "evaluation", "ref"]
