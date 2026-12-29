"""Fixture owners for the command-protocol tests: a current-state provider, a fake authoring-kind
owner and the request bodies of the synthetic journey.

``CommandWorld`` is the injected ``CommandProvider``: every answer is a knob a test turns
(control generation, budget roots, owner-effect reconciliation, result visibility, stored claim
purpose), and ``calls`` counts every provider question so a test can prove a read asked none of
the effect-bearing ones. ``KindRecorder`` is a fake owner of one closed authoring kind that
records each invocation. Fixture providers are engineered stand-ins, never current-control,
budget or effect evidence.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace
from datetime import timedelta

from engine.workbench.commands import (
    Absence,
    Invocation,
    OwnerResult,
    Progress,
    Ref,
)
from engine.workbench.registration import GrantScope

PURPOSE = "finite synthetic source-semantic journey"
REALM = "synthetic"
DIGEST = "a" * 64
OPERATIONS = frozenset(
    {
        "e201_precondition_read",
        "e201_ops_1",
        "e201_ops_2",
        "e201_authoring_create",
        "e201_authoring_read",
    }
)
PERMISSIONS = frozenset(
    {
        "engine.commands.inspect",
        "engine.operations.read",
        "engine.operations.lookup",
        "engine.artifact.author",
        "engine.artifact.read",
        "engine.meaning.author",
        "engine.meaning.read",
    }
)


def grant(context, now, **changes):
    """The fixture grant scope of ``context`` for the journey purpose."""
    scope = GrantScope(
        principal_id=context.principal_id,
        tenant_id=context.tenant_id,
        principal_scope_ref=context.principal_scope_ref,
        realm=REALM,
        purpose=PURPOSE,
        operations=OPERATIONS,
        permissions=PERMISSIONS,
        policy_epoch="3",
        expires_at=now + timedelta(hours=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


class CommandWorld:
    """The injected current-state provider of the command tests."""

    realm = REALM

    def __init__(self, scope):
        self.scope = scope
        self.generation = 3
        self.heads = {}
        self.roots = {"fixture-root": "admitted"}
        self.absence = None
        self.visibility = "available"
        self.claim = None
        self.readiness = None
        self.calls = Counter()

    @property
    def complete_readiness(self):
        return self.readiness

    def current(self, context, realm, purpose, now):
        self.calls["current"] += 1
        return self.scope if purpose == self.scope.purpose else None

    def control_generation(self, tenant_id, now):
        self.calls["control_generation"] += 1
        return self.generation

    def target_head(self, operation_id, path_parameters, scope):
        self.calls["target_head"] += 1
        return self.heads.get((operation_id, path_parameters))

    def budget_root(self, scope, budget_root_id):
        self.calls["budget_root"] += 1
        return self.roots.get(budget_root_id, "absent")

    def reconcile_absence(self, namespace, fingerprint, now):
        self.calls["reconcile_absence"] += 1
        return None if self.absence is None else Absence(now + self.absence)

    def result_visibility(self, scope, operation_id, result_refs):
        self.calls["result_visibility"] += 1
        return self.visibility

    def stored_claim_reliance(self, operation_id, path_parameters, scope):
        self.calls["stored_claim_reliance"] += 1
        return self.claim


def ref(kind, identifier):
    return Ref("urn:enargeia:phase2:E201:fixture-state:2", kind, identifier, "1", DIGEST)


class KindRecorder:
    """A fake owner of one authoring kind: records invocations; fails when ``fail`` is set."""

    def __init__(self):
        self.invocations: list[Invocation] = []
        self.reads = []  # each read's trusted ReadInvocation (ADR-239)
        self.fail = False
        self.stored = {}

    def author(self, invocation):
        self.invocations.append(invocation)
        if self.fail:
            raise RuntimeError("owner unavailable mid-effect")
        target = ref("KnowledgeDefinition", f"kd-{len(self.invocations)}")
        self.stored[target.id] = (invocation.tenant_id, invocation.realm, invocation.purpose)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "fixture command", None),
            result_refs=(target,),
            audit_ref=ref("AuditReceipt", f"audit-{len(self.invocations)}"),
        )

    def kinds(self, tenant_id, realm, artifact_id):
        stored = self.stored.get(artifact_id)
        if stored is None or stored[:2] != (tenant_id, realm):
            return None
        return ("KnowledgeDefinition", stored[2])

    def read(self, scope, artifact_id, version, now, invocation):
        self.reads.append(invocation)
        if artifact_id not in self.stored:
            return None
        return ({"lifecycle": "draft"}, {"kind": "KnowledgeDefinition", "id": artifact_id})


def context_body(**guard):
    """A ``CommandContext`` for the journey scope (``guard`` overrides guard members)."""
    return {
        "reason": "Execute isolated designed fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "3",
            "expected_control_generation": 3,
            "scope": {
                "tenant_id": guard.pop("tenant_id"),
                "realm": REALM,
                "purpose": PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "budget_root_id": "fixture-root",
            "authority_refs": [],
            **guard,
        },
        "evidence_refs": [],
    }


def authoring_body(tenant_id, **guard):
    body = {"kind": "KnowledgeDefinition", "body": {"name": "fixture definition"}}
    return {"context": context_body(tenant_id=tenant_id, **guard), "input": body}


def target(tenant_id, operation="e201_authoring_create", parameters=()):
    return {
        "operation_id": operation,
        "path_parameters": [{"name": n, "value": v} for n, v in parameters],
        "realm": REALM,
        "tenant_id": tenant_id,
        "purpose": PURPOSE,
    }


def encoded(value):
    return json.dumps(value).encode()


class Session:
    """The signed-in owner's mounted command routes: same principal, scope and session."""

    def __init__(self, client, csrf, origin):
        self.client, self.csrf, self.origin = client, csrf, origin

    def post(self, path, body, **headers):
        data = body if isinstance(body, bytes) else encoded(body)
        sent = {"HTTP_ORIGIN": self.origin, "HTTP_X_CSRF_TOKEN": self.csrf, **headers}
        return self.client.post(path, data, content_type="application/json", **sent)

    def get(self, path, **headers):
        return self.client.get(
            path, HTTP_ORIGIN=self.origin, HTTP_X_CSRF_TOKEN=self.csrf, **headers
        )

    def precondition(self, body):
        return self.post("/v1/engine/command-preconditions", body)

    def lookup(self, body):
        return self.post("/v1/engine/operations/lookup", body)

    def author(self, body, key, if_match):
        headers = {"HTTP_IDEMPOTENCY_KEY": key}
        if if_match is not None:
            headers["HTTP_IF_MATCH"] = if_match
        return self.post("/v1/engine/authoring-artifacts", body, **headers)
