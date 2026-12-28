"""E201-ACCESS and the saved filters through their routes (ADR-212 §4, §6).

A grant changes what its subject can do: the fixture provider gives the tenant's second member
exactly its current grant's permissions, so issuing one opens the filter read and revoking it
closes the read again (the F-first-filter journey's revoked-scope failure).
"""

from __future__ import annotations

import json

import pytest

from engine.workbench.access.owner import proof_ref
from tests.engine.workbench.operator_surfaces.support import (
    SurfaceWorld,
    command_target,
    shape_problems,
)

FIRST = "/v1/engine/filters/first-filter"
DRAFT = {
    "resource_kind": "SourceGroup",
    "clauses": [{"field": "jurisdiction", "operator": "in", "values": ["CA-ON", "CA-QC"]}],
    "sort": "updated_desc_id",
}


def connect_grants(world: SurfaceWorld) -> None:
    world.provider.grant_book = world.grants


def issue(world: SurfaceWorld, **changes):
    return world.command("e201_access_4", world.grant_request(**changes))


def code(response) -> tuple[int, str]:
    return response.status_code, json.loads(response.content)["code"]


def test_the_first_filter_journey(surfaces):
    """F0 precondition with no head, F1 create (202, a FilterDraft ref), F2 the exact draft."""
    world = surfaces
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "e201_filters_create", None))
    assert pre.status_code == 200 and json.loads(pre.content)["target_etag"] is None
    operation = world.accepted("e201_filters_create", DRAFT)
    target = operation["target_ref"]
    assert (target["kind"], target["id"]) == ("FilterDraft", "first-filter")
    assert world.json(FIRST) == DRAFT
    assert shape_problems(world.json(FIRST), "FilterDraft") == []
    second = world.accepted("e201_filters_create", DRAFT | {"sort": "name_asc_id"})
    assert second["target_ref"]["id"] != "first-filter"
    assert world.json(FIRST) == DRAFT  # a recorded draft never changes


def test_a_stale_admission_and_a_revoked_read_scope_are_refused(surfaces):
    world = surfaces
    session, signed = world.sessions["owner"]
    pre = session.precondition(command_target(signed.tenant_id, "e201_filters_create", None))
    stale = json.loads(pre.content)["admission_etag"]
    world.provider.epoch = "6"
    refused = world.command("e201_filters_create", DRAFT, if_match=stale, expected_policy_epoch="6")
    assert refused.status_code == 412, refused.content
    world.provider.epoch = "5"
    world.accepted("e201_filters_create", DRAFT)
    world.provider.removed = frozenset({"engine.catalog.read"})
    assert code(world.get(FIRST)) == (403, "forbidden")


@pytest.mark.parametrize(
    "draft",
    [
        DRAFT | {"sort": "random"},
        DRAFT | {"clauses": [{"field": "secret", "operator": "eq", "values": ["x"]}]},
        DRAFT | {"clauses": [{"field": "kind", "operator": "eq", "values": []}]},
        DRAFT | {"clauses": [{"field": "kind", "operator": "eq", "values": ["x"] * 51}]},
        DRAFT | {"clauses": DRAFT["clauses"] * 21},
        DRAFT | {"id": "chosen-by-client"},
    ],
    ids=["sort", "field", "no_values", "values_bound", "clauses_bound", "closed"],
)
def test_a_filter_draft_is_closed(surfaces, draft):
    assert surfaces.command("e201_filters_create", draft).status_code == 400


def test_another_tenants_filter_is_absent(surfaces):
    surfaces.accepted("e201_filters_create", DRAFT)
    assert surfaces.get(FIRST, who="other").status_code == 404


def test_a_scoped_grant_opens_exactly_its_operations_until_it_is_revoked(surfaces):
    world = surfaces
    connect_grants(world)
    world.accepted("e201_filters_create", DRAFT)
    assert code(world.get(FIRST, who="member")) == (403, "forbidden")
    operation = world.accepted("e201_access_4", world.grant_request())
    grant = operation["target_ref"]
    assert grant["kind"] == "AuthorityGrant"
    assert world.json(FIRST, who="member") == DRAFT
    listed = world.json("/v1/engine/authority-grants")
    assert shape_problems(listed, "Wire_e201_access_1") == []
    (shown,) = listed["items"]
    assert shown["permissions"] == ["engine.catalog.read"] and shown["active"] is True
    assert shown["principal_id"] == world.principal("member")
    assert [r["kind"] for r in shown["review_refs"]] == ["AccessApproval"]
    one = world.json(f"/v1/engine/authority-grants/{grant['id']}")
    assert shape_problems(one, "Wire_e201_access_2") == []
    revoke = {"target_ref": one["state"]["ref"], "checkpoint_ref": None, "basis_refs": []}
    assert world.command("e201_access_5", revoke, grant["id"]).status_code == 202
    assert code(world.get(FIRST, who="member")) == (403, "forbidden")
    history = world.json(f"/v1/engine/authority-grants/{grant['id']}/history")
    assert shape_problems(history, "Wire_e201_access_3") == []
    assert [e["action"] for e in history["items"]] == ["issued", "revoked"]
    assert [e["operation_id"] for e in history["items"]] == ["e201_access_4", "e201_access_5"]
    assert history["items"][1]["before_ref"] == history["items"][0]["after_ref"]
    again = world.command("e201_access_5", revoke, grant["id"])
    assert again.status_code in (409, 412), again.content
    assert world.json(f"/v1/engine/authority-grants/{grant['id']}")["document"]["active"] is False


def test_grants_never_union_and_a_new_grant_follows_a_revocation(surfaces):
    world = surfaces
    first = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    assert code(issue(world)) == (409, "conflict")
    head = world.json(f"/v1/engine/authority-grants/{first['id']}")["state"]["ref"]
    control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
    world.accepted("e201_access_5", control, first["id"])
    assert world.accepted("e201_access_4", world.grant_request())["target_ref"]["id"] != first["id"]


def test_a_grant_needs_independent_recorded_approval_and_current_membership(surfaces):
    world = surfaces
    owner, member = world.principal("owner"), world.principal("member")
    assert code(issue(world, principal_id=owner)) == (403, "forbidden")  # no self-grant
    assert code(issue(world, independent_approval_refs=[])) == (403, "forbidden")
    by_subject = world.approvals.record(world.tenant, "by-subject", member)
    assert code(issue(world, independent_approval_refs=[by_subject])) == (403, "forbidden")
    by_issuer = world.approvals.record(world.tenant, "by-issuer", owner)
    assert code(issue(world, independent_approval_refs=[by_issuer])) == (403, "forbidden")
    unrecorded = {**by_issuer, "id": "never-recorded"}
    assert code(issue(world, independent_approval_refs=[unrecorded])) == (403, "forbidden")
    outsider = world.principal("other")
    assert code(issue(world, principal_id=outsider)) == (403, "forbidden")
    current = world.mount.identity.membership_generation(member, world.tenant)
    stale = issue(world, expected_membership_generation=current + 1)
    assert code(stale) == (412, "stale_version")
    assert code(issue(world, role_ids=["tenant_owner"])) == (422, "invalid_semantics")
    assert code(issue(world, expires_at="2000-01-01T00:00:00Z")) == (422, "invalid_semantics")
    assert code(issue(world, operation_ids=["e201_access_4"] * 2)) == (422, "invalid_semantics")
    assert code(issue(world, operation_ids=["sem_c06_10"])) == (422, "invalid_semantics")
    assert world.grants.grants("synthetic", world.tenant) == ()


def test_a_grant_needs_the_issuers_own_recent_step_up_and_an_approval_source(surfaces):
    world = surfaces
    world.keys = 400  # sign-in (the last step-up) is now more than 300 seconds old
    assert code(issue(world)) == (403, "forbidden")
    world.keys = 0
    world.access.approvals = None
    assert code(issue(world)) == (503, "dependency_unavailable")


def test_the_recorded_proof_is_the_servers_never_the_clients(surfaces):
    world = surfaces
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    (version,) = world.grants.grant("synthetic", world.tenant, grant["id"]).versions
    assert version.proof_ref["id"] != "client-claim"
    assert version.proof_ref == proof_ref(world.sessions["owner"][1]).wire()


def test_every_access_route_is_a_typed_503_until_its_owner_is_connected(unconnected):
    world = unconnected
    world.mount.command_provider = world.provider
    for path in ("/v1/engine/authority-grants", "/v1/engine/inherited-duties", FIRST):
        assert code(world.get(path)) == (503, "dependency_unavailable"), path


def _advance_scope(world: SurfaceWorld, principal_id: str) -> None:
    """A scope change of the subject's membership (no account flow changes one yet)."""
    with world.mount.identity._lock:
        for row in world.mount.identity._memberships.values():
            if (row.principal_id, row.tenant_id) == (principal_id, world.tenant):
                row.scope_revision += 1


def test_a_grant_ends_when_its_subjects_membership_generation_moves(surfaces):
    """D-ADMIN02-8: the provider's ``active_for`` re-reads the generation at every use."""
    world = surfaces
    connect_grants(world)
    world.accepted("e201_filters_create", DRAFT)
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    assert world.json(FIRST, who="member") == DRAFT
    _advance_scope(world, world.principal("member"))
    assert code(world.get(FIRST, who="member")) == (403, "forbidden")
    one = world.json(f"/v1/engine/authority-grants/{grant['id']}")
    assert one["document"]["active"] is False
    assert one["state"]["lifecycle"] == "membership_changed"
    (listed,) = world.json("/v1/engine/authority-grants")["items"]
    assert listed["active"] is False
    # the stale grant blocks no grant under the current generation
    assert world.accepted("e201_access_4", world.grant_request())["target_ref"]["id"] != grant["id"]
    assert world.json(FIRST, who="member") == DRAFT


def test_a_grant_is_not_in_force_while_its_subject_is_suspended(surfaces):
    world = surfaces
    connect_grants(world)
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    (version,) = world.grants.grant("synthetic", world.tenant, grant["id"]).versions
    now = version.recorded_at
    assert world.grants.in_force(version, now)
    world.mount.identity.suspend_principal(world.principal("member"), now)
    assert not world.grants.in_force(version, now)
    member = world.principal("member")
    assert world.grants.active_for("synthetic", world.tenant, member, version.purpose, now) is None


def test_a_tenantless_scope_is_refused_platform_wide(surfaces):
    """A02: a scope without a tenant would act platform-wide (D-OPS03-10)."""
    from dataclasses import replace
    from datetime import UTC, datetime

    from engine.workbench.commands import CommandRefusal

    world = surfaces
    _, signed = world.sessions["owner"]
    now = datetime.now(UTC)
    scope = world.provider.current(signed, "synthetic", "access administration", now)
    tenantless = replace(scope, tenant_id=None)
    for operation_id in ("e201_access_1", "e201_access_6"):
        with pytest.raises(CommandRefusal) as caught:
            world.access.read(operation_id, tenantless, None, {}, now)
        assert (caught.value.status, caught.value.guard) == (403, "platform_scope_required")


def test_a_revocation_must_target_the_grant_it_names(surfaces):
    """A03: the target's schema, kind and id must be the path's grant, even with its own
    version and digest."""
    world = surfaces
    grant = world.accepted("e201_access_4", world.grant_request())["target_ref"]
    head = world.json(f"/v1/engine/authority-grants/{grant['id']}")["state"]["ref"]
    for wrong in ({"kind": "FilterDraft"}, {"schema_uri": "urn:other"}, {"id": "grant-other"}):
        control = {"target_ref": head | wrong, "checkpoint_ref": None, "basis_refs": []}
        refused = world.command("e201_access_5", control, grant["id"])
        assert refused.status_code == 422, (wrong, refused.content)
        errors = json.loads(refused.content)["field_errors"]
        assert errors == [{"pointer": "/input/target_ref", "code": "target_not_the_grant"}]
    assert world.json(f"/v1/engine/authority-grants/{grant['id']}")["document"]["active"]


def test_each_access_read_checks_its_own_operation(surfaces, monkeypatch):
    """A08: a scope without ``e201_access_6`` opens the grant list but not the duty register."""
    from dataclasses import replace

    world = surfaces
    current = world.provider.current

    def without_register(*args):
        scope = current(*args)
        return replace(scope, operations=scope.operations - {"e201_access_6"})

    monkeypatch.setattr(world.provider, "current", without_register)
    assert world.get("/v1/engine/authority-grants").status_code == 200
    assert code(world.get("/v1/engine/inherited-duties")) == (403, "forbidden")
