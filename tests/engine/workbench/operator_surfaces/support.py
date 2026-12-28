"""Builders of the bulk, access and saved-filter route tests (ADR-212).

``SurfaceWorld`` signs in the tenant owner, a second member of the owner's tenant (a fixture
membership move, as in the admission tests) and a principal of another tenant; it installs the
bulk, access and filter owners and the fixture member owner on the mounted runtime's one command
registry and connects ``SurfaceProvider`` and a permitting witness. ``command`` runs one command
exactly as a client does: the precondition read, then the POST with its key and If-Match.
"""

from __future__ import annotations

import json
from datetime import timedelta
from functools import cache
from typing import Any

from engine.security import Approval, AuthorityGrants
from engine.workbench.access import ACCESS_PURPOSE, AccessOwner
from engine.workbench.bulk import BULK_PURPOSE, BulkOwner
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import CommandRegistry, Ref
from engine.workbench.filters import FILTERS_PURPOSE, FiltersOwner
from engine.workbench.routes import ACCESS_ROUTES, BULK_ROUTES, FILTER_ROUTES
from tests.engine.workbench.admission.support import member_session
from tests.engine.workbench.commands.support import Session
from tests.engine.workbench.support import (
    ORIGIN,
    PASSWORD,
    T0,
    ControlWitness,
    Fields,
    active,
    form,
    post,
)
from tests.support.operator_surfaces import (
    MEMBER_PURPOSE,
    PERMISSION_OF,
    PURPOSE_OF,
    FixtureMembers,
    SurfaceProvider,
    plan_body,
)
from tests.support.paths import REPO_ROOT
from tests.support.source_catalog import BUDGET_ROOT, REALM

E201_PATH = "docs/design/engine-phase2/E201-contracts.json"
E201_LOCAL = "urn:enargeia:phase2:E201:contracts:1#/$defs/"

MEMBER_MAILBOX = "grant-subject@example.invalid"
APPROVER_MAILBOX = "grant-approver@example.invalid"
OTHER_MAILBOX = "other-tenant@example.invalid"
POSTS = {
    op: path
    for path, method, op in (*BULK_ROUTES, *ACCESS_ROUTES, *FILTER_ROUTES)
    if method == "POST"
}
PURPOSE = {
    "e201_bulk": BULK_PURPOSE,
    "e201_access": ACCESS_PURPOSE,
    "e201_filters": FILTERS_PURPOSE,
}


@cache
def e201_defs() -> dict[str, Any]:
    defs: dict[str, Any] = json.loads((REPO_ROOT / E201_PATH).read_text())["$defs"]
    return defs


def shape_problems(value: Any, definition: str) -> list[str]:
    """The member-name and enum departures of ``value`` from the E201 definition (required and
    closed members, enums, ``maxItems``, through local ``$ref``s): a structural key-set check of
    served bodies, as the cost readout tests do, not a schema validator."""
    problems: list[str] = []

    def walk(node: Any, schema: dict[str, Any], at: str) -> None:
        ref = schema.get("$ref", "")
        if ref.startswith(E201_LOCAL):
            walk(node, e201_defs()[ref.removeprefix(E201_LOCAL)], at)
            return
        if "anyOf" in schema:
            branches = [b for b in schema["anyOf"] if b.get("type") != "null"]
            if node is not None and branches:
                walk(node, branches[0], at)
            return
        if "enum" in schema and node not in schema["enum"]:
            problems.append(f"{at}: {node!r} not in enum")
        if "const" in schema and node != schema["const"]:
            problems.append(f"{at}: {node!r} is not the const")
        if schema.get("type") == "object" or "properties" in schema:
            if type(node) is not dict:
                problems.append(f"{at}: not an object")
                return
            properties = schema.get("properties", {})
            missing = set(schema.get("required", ())) - set(node)
            extra = (
                set(node) - set(properties)
                if schema.get("additionalProperties") is False
                else set()
            )
            problems.extend(f"{at}/{name}: missing" for name in sorted(missing))
            problems.extend(f"{at}/{name}: undeclared" for name in sorted(extra))
            for name, sub in properties.items():
                if name in node:
                    walk(node[name], sub, f"{at}/{name}")
        if schema.get("type") == "array" or "items" in schema:
            if type(node) is not list:
                problems.append(f"{at}: not an array")
                return
            if len(node) > schema.get("maxItems", len(node)):
                problems.append(f"{at}: too many items")
            for index, item in enumerate(node):
                walk(item, schema.get("items", {}), f"{at}/{index}")

    walk(value, e201_defs()[definition], "")
    return problems


def purpose_of(operation_id: str) -> str:
    return PURPOSE[operation_id.rsplit("_", 1)[0]]


def context_body(tenant_id: str | None, purpose: str, **guard: Any) -> dict[str, Any]:
    return {
        "reason": "Isolated synthetic operator-surface fixture; no live authority",
        "guard": {
            "expected_policy_epoch": "5",
            "expected_control_generation": 2,
            "scope": {
                "tenant_id": tenant_id,
                "realm": REALM,
                "purpose": purpose,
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


class FixtureApprovals:
    """Recorded approvals by reference id: ``approval(...)`` answers the recorded approval and
    exactly what it approves (by default ``default``: the world's usual filter-read grant to its
    second member)."""

    def __init__(self) -> None:
        self.recorded: dict[tuple[str, str, str], Approval] = {}
        self.default: tuple[str, str, tuple[str, ...]] = ("", FILTERS_PURPOSE, ())

    def record(
        self,
        tenant_id: str,
        approval_id: str,
        approver: str,
        *,
        principal_id: str | None = None,
        purpose: str | None = None,
        operation_ids: tuple[str, ...] | list[str] | None = None,
    ) -> dict[str, str]:
        subject, usual_purpose, usual_operations = self.default
        self.recorded[REALM, tenant_id, approval_id] = Approval(
            approval_id=approval_id,
            approver_id=approver,
            principal_id=subject if principal_id is None else principal_id,
            tenant_id=tenant_id,
            realm=REALM,
            purpose=usual_purpose if purpose is None else purpose,
            operation_ids=frozenset(usual_operations if operation_ids is None else operation_ids),
        )
        return Ref("urn:enargeia:test:approval:1", "AccessApproval", approval_id).wire()

    def approval(self, realm: str, tenant_id: str, ref: Ref) -> Approval | None:
        return self.recorded.get((realm, tenant_id, ref.id))


class SurfaceWorld:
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
        self.sessions["member"] = member_session(mount, MEMBER_MAILBOX, self.tenant)
        self.sessions["approver"] = member_session(mount, APPROVER_MAILBOX, self.tenant)
        self.sessions["other"] = member_session(mount, OTHER_MAILBOX, None)
        self.members = FixtureMembers()
        self.grants = AuthorityGrants(
            PERMISSION_OF,
            purpose_of=PURPOSE_OF,
            membership_generation=mount.identity.membership_generation,
        )
        self.approvals = FixtureApprovals()
        self.approvals.default = (self.principal("member"), FILTERS_PURPOSE, ("e201_filters_read",))
        self.filters = FiltersOwner()
        self.access = AccessOwner(
            self.grants, mount.identity, catalog(), service=mount.commands,
            approvals=self.approvals,
        )  # fmt: skip
        self.bulk = BulkOwner(catalog(), mount.commands)
        owners = {s[1].principal_id for k, s in self.sessions.items() if k != "member"}
        self.provider = SurfaceProvider(
            None,
            heads=[self.members, self.bulk, self.access, self.filters],
            owners=frozenset(owners),
        )
        self.keys = 0
        self.approval_number = 0
        if connect:
            self.connect()
            self.step_up()

    def connect(self) -> None:
        registry = CommandRegistry(catalog())
        for owner in (self.members, self.bulk, self.access, self.filters):
            registry = owner.install(registry)
        self.mount.command_provider = self.provider
        self.mount.command_registry = registry
        self.mount.bulk, self.mount.access, self.mount.filters = (
            self.bulk,
            self.access,
            self.filters,
        )

    def step_up(self, who: str = "owner") -> None:
        """Reauthenticate ``who`` now through the account form (the session rotates)."""
        self.tick()
        client = self.sessions[who][0].client
        data = form(client, "/workbench/reauth")
        response = post(client, "/workbench/reauth", {**data, "password": PASSWORD})
        assert response.status_code == 200, response.content
        token = Fields(client.get("/workbench").content).csrf
        secret = client.session["workbench_credential"]
        signed = self.mount.identity.authenticate_session(secret, self.mount.now())
        assert signed.reauthenticated_at is not None
        self.sessions[who] = (Session(client, token, ORIGIN), signed)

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
        self,
        operation_id: str,
        body: Any,
        identifier: str | None = None,
        who: str = "owner",
        key: str | None = None,
        if_match: str | None = None,
        **guard: Any,
    ) -> Any:
        """The response of one command sent as a client sends it."""
        self.tick()
        session, signed = self.sessions[who]
        if if_match is None:
            pre = session.precondition(command_target(signed.tenant_id, operation_id, identifier))
            assert pre.status_code == 200, pre.content
            if_match = json.loads(pre.content)["admission_etag"]
        sent = {"context": context_body(signed.tenant_id, purpose_of(operation_id), **guard),
                "input": body}  # fmt: skip
        key = key or f"key-{self.keys}"
        path = POSTS[operation_id].replace("{id}", identifier or "")
        return session.post(path, sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)

    def accepted(
        self, operation_id: str, body: Any, identifier: str | None = None, **kw: Any
    ) -> Any:
        response = self.command(operation_id, body, identifier, **kw)
        assert response.status_code == 202, response.content
        return json.loads(response.content)

    # --- bulk -------------------------------------------------------------------------------

    def plan(self, targets: list[tuple[str, str]], **changes: Any) -> dict[str, Any]:
        for _, target in targets:
            if target not in self.members.revisions:
                self.members.add(target)
        body = plan_body(self.members, targets, budget_root_id=BUDGET_ROOT, **changes)
        operation = self.accepted("e201_bulk_1", body)
        plan: dict[str, Any] = operation["target_ref"]
        return plan

    def bulk_read(self, plan_id: str, who: str = "owner") -> dict[str, Any]:
        body: dict[str, Any] = self.json(f"/v1/engine/bulk-plans/{plan_id}", who)
        return body

    def execute(self, plan_id: str, **kw: Any) -> Any:
        head = self.bulk_read(plan_id)["state"]["ref"]
        control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
        return self.command("e201_bulk_2", control, plan_id, **kw)

    # --- access -----------------------------------------------------------------------------

    def grant_request(self, **changes: Any) -> dict[str, Any]:
        """A grant request for the second member; unless ``changes`` name the approvals, one
        new approval by the approver is recorded for exactly the request's subject, scope and
        operations (an approval backs one grant only)."""
        subject = self.principal("member")
        generation = self.mount.identity.membership_generation(subject, self.tenant)
        expires = (self.mount.now() + timedelta(days=30)).isoformat().replace("+00:00", "Z")
        body = {
            "principal_id": subject,
            "role_ids": [],
            "operation_ids": ["e201_filters_read"],
            "scope": {
                "tenant_id": self.tenant,
                "realm": REALM,
                "purpose": FILTERS_PURPOSE,
                "source_refs": [],
                "module_refs": [],
            },
            "expires_at": expires,
            "independent_approval_refs": [],
            "recent_auth_proof_ref": Ref(
                "urn:enargeia:phase2:E201:contracts:1", "RecentAuthentication", "client-claim"
            ).wire(),
            "expected_membership_generation": generation,
        }
        body |= changes
        if "independent_approval_refs" not in changes:
            self.approval_number += 1
            scope = body["scope"] if type(body["scope"]) is dict else {}
            body["independent_approval_refs"] = [
                self.approvals.record(
                    self.tenant,
                    f"approval-{self.approval_number}",
                    self.principal("approver"),
                    principal_id=body["principal_id"],
                    purpose=scope.get("purpose"),
                    operation_ids=list(body["operation_ids"]),
                )
            ]
        return body


__all__ = ["MEMBER_PURPOSE", "FixtureApprovals", "SurfaceWorld", "command_target", "context_body"]
