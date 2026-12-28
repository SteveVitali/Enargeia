"""E201-ACCESS and the saved filters: what a grant binds, opens and refuses (ADR-216 §R3, §R5, §R6).

Through the mounted routes and the shared command protocol, with the fixture provider applying
grants exactly as ``GrantVersion.opens`` says: a grant opens its named operations and no other.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.security import SafeFailure
from engine.workbench.bulk import BULK_PURPOSE
from engine.workbench.commands import Ref
from engine.workbench.filters import owner as filters_owner
from tests.engine.workbench.operator_surfaces.support import SurfaceWorld
from tests.support.source_catalog import REALM

FIRST = "/v1/engine/filters/first-filter"
DRAFT = {
    "resource_kind": "SourceGroup",
    "clauses": [{"field": "jurisdiction", "operator": "in", "values": ["CA-ON"]}],
    "sort": "updated_desc_id",
}


def code(response: Any) -> tuple[int, str]:
    return response.status_code, json.loads(response.content)["code"]


def field_codes(response: Any) -> list[str]:
    return [e["code"] for e in json.loads(response.content)["field_errors"]]


def scope(world: SurfaceWorld, purpose: str, **refs: Any) -> dict[str, Any]:
    return {"tenant_id": world.tenant, "realm": REALM, "purpose": purpose,
            "source_refs": [], "module_refs": [], **refs}  # fmt: skip


def test_a_grant_opens_exactly_its_named_operations(surfaces):
    """Audit M2: a grant of ``e201_access_1`` alone never opens ``e201_access_6`` (same
    permission, another operation)."""
    world = surfaces
    world.provider.grant_book = world.grants
    request = world.grant_request(
        operation_ids=["e201_access_1"], scope=scope(world, "access administration")
    )
    world.accepted("e201_access_4", request)
    assert world.get("/v1/engine/authority-grants", who="member").status_code == 200
    assert code(world.get("/v1/engine/inherited-duties", who="member")) == (403, "forbidden")


def test_a_grant_names_only_operations_of_its_own_purpose(surfaces):
    """Audit M2: bulk and grant operations under the filters purpose are refused."""
    world = surfaces
    request = world.grant_request(operation_ids=["e201_bulk_2", "e201_access_4"])
    refused = world.command("e201_access_4", request)
    assert code(refused) == (422, "invalid_semantics")
    assert field_codes(refused) == ["operation_outside_purpose"]


def test_the_issuer_must_hold_every_operation_it_grants(surfaces):
    """Audit M2: no privilege laundering: the issuer's own current scope must open each one."""
    world = surfaces
    world.provider.removed = frozenset({"engine.catalog.read"})
    refused = world.command("e201_access_4", world.grant_request())
    assert code(refused) == (403, "forbidden")
    assert field_codes(refused) == ["issuer_lacks_operation"]
    assert world.grants.grants(REALM, world.tenant) == ()


def test_an_approval_is_bound_to_its_grant_and_backs_only_one(surfaces):
    """Audit M1: an approval of the filter read does not back a bulk grant, and once used it
    backs no second grant, even after a revocation."""
    world = surfaces
    approval = world.approvals.record(world.tenant, "approval-once", world.principal("approver"))
    bulk = world.grant_request(
        operation_ids=["e201_bulk_1"], scope=scope(world, BULK_PURPOSE),
        independent_approval_refs=[approval],
    )  # fmt: skip
    assert field_codes(world.command("e201_access_4", bulk)) == ["approval_not_for_this_grant"]
    first = world.grant_request(independent_approval_refs=[approval])
    grant = world.accepted("e201_access_4", first)["target_ref"]
    head = world.json(f"/v1/engine/authority-grants/{grant['id']}")["state"]["ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    world.accepted("e201_access_5", control, grant["id"])
    reused = world.grant_request(independent_approval_refs=[approval])
    again = world.command("e201_access_4", reused)
    assert field_codes(again) == ["approval_consumed"]
    # Re-review m1 (ADR-217 §1): the same approval cited in another form is still consumed.
    variant = {**approval, "version": "1", "digest": "a" * 64}
    reformed = world.grant_request(independent_approval_refs=[variant])
    refused = world.command("e201_access_4", reformed)
    assert code(refused) == (403, "forbidden")
    assert field_codes(refused) == ["approval_consumed"]
    assert len(world.grants.grants(REALM, world.tenant)) == 1


def test_a_grant_ends_when_its_tenant_is_closed(surfaces):
    """Audit L1: a closed tenant answers no membership generation, so no grant is in force."""
    world = surfaces
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    (version,) = world.grants.grant(REALM, world.tenant, grant["id"]).versions
    now = version.recorded_at
    assert world.grants.in_force(version, now)
    with world.mount.identity._lock:
        world.mount.identity._tenants[world.tenant].state = "closed"
    assert not world.grants.in_force(version, now)


def test_an_identity_store_outage_is_a_typed_503_that_keeps_the_key(surfaces, monkeypatch):
    """Audit L2: nothing happened, so the same key is admitted again once the store answers."""
    world = surfaces
    request = world.grant_request()

    def unavailable(principal_id: str, tenant_id: str) -> int | None:
        raise SafeFailure("identity_store_unavailable", 503)

    with monkeypatch.context() as patch:
        patch.setattr(world.mount.identity, "membership_generation", unavailable)
        lost = world.command("e201_access_4", request, key="grant-key")
    assert code(lost) == (503, "current_authority_unknown")
    assert world.grants.grants(REALM, world.tenant) == ()
    again = world.command("e201_access_4", request, key="grant-key")
    assert again.status_code == 202, again.content


def test_a_grant_scope_ref_with_a_nul_is_refused(surfaces):
    """Audit L3: stored text never holds a NUL."""
    world = surfaces
    poisoned = Ref("urn:enargeia:test:source:1", "SourceGroup", "src\x00evil").wire()
    request = world.grant_request(scope=scope(world, "catalog filters", source_refs=[poisoned]))
    refused = world.command("e201_access_4", request)
    assert refused.status_code == 400, refused.content
    assert "nul_character" in field_codes(refused)


def test_the_proof_reference_must_name_a_recent_authentication(surfaces):
    """X09: a ``recent_auth_proof_ref`` of another kind is refused."""
    world = surfaces
    other = Ref("urn:enargeia:phase2:E201:contracts:1", "AuditRecord", "client-claim").wire()
    refused = world.command("e201_access_4", world.grant_request(recent_auth_proof_ref=other))
    assert refused.status_code == 400, refused.content
    assert json.loads(refused.content)["field_errors"] == [
        {"pointer": "/input/recent_auth_proof_ref/kind", "code": "enum"}
    ]


def test_an_unknown_duty_cursor_is_expired(surfaces):
    """X11: a cursor naming no duty is 410, never a guessed position."""
    response = surfaces.get("/v1/engine/inherited-duties?cursor=M99")
    assert code(response) == (410, "expired")


def test_an_access_read_with_a_nul_is_refused(surfaces):
    """X06: a NUL in a read's query is 400, never a cursor lookup."""
    response = surfaces.get("/v1/engine/authority-grants?cursor=%00")
    assert code(response) == (400, "invalid_request")


def test_a_filter_with_a_nul_is_refused(surfaces):
    """X05: stored text never holds a NUL."""
    draft = DRAFT | {"clauses": [{"field": "jurisdiction", "operator": "in", "values": ["a\x00"]}]}
    refused = surfaces.command("e201_filters_create", draft)
    assert refused.status_code == 400, refused.content
    assert field_codes(refused) == ["nul_character"]


@pytest.mark.parametrize("bound", [2])
def test_a_tenant_keeps_at_most_its_filter_bound(surfaces, monkeypatch, bound):
    """R12: the per-tenant filter bound is 1000; past it a create is 429 ``capacity``."""
    assert filters_owner.FILTERS_PER_TENANT == 1000
    monkeypatch.setattr(filters_owner, "FILTERS_PER_TENANT", bound)
    world = surfaces
    for _ in range(bound):
        world.accepted("e201_filters_create", DRAFT)
    assert code(world.command("e201_filters_create", DRAFT)) == (429, "capacity")
    assert world.json(FIRST) == DRAFT
