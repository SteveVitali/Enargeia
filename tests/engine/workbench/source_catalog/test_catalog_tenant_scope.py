"""Through the routes a tenant changes only its own catalog records and reads no other tenant's
provenance or groups.

The author (tenant A) records an object and a group over it. The reviewer (tenant B, its own
account and grant) is refused (403) when it revises or retires A's object, and sees A's group as
absent (404) for every read and command; nothing changes. A shared (tenantless) record is refused
to every tenant grant (403, ``platform_scope_required``). B reads A's object with its provenance
withheld (input, metadata and authority-claim evidence, native identity evidence, history
evidence), a producer pseudonym of its own tenant, every action blocked and no link to A's group.
ADR-139 §§1, 3; the ADR-133 §5 / D-OPS03-10 platform-scope rule.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from engine.workbench.commands import CommandRefusal
from tests.engine.workbench.source_catalog.support import (
    GROUPS,
    OBJECTS,
    CatalogWorld,
    command_target,
)
from tests.support.source_catalog import (
    REALM,
    catalog_object,
    evidence,
    native,
    revision,
    source_group,
)


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _control(target: dict[str, Any]) -> dict[str, Any]:
    basis = [{"schema_uri": "urn:x", "kind": "Disposition", "id": "a-private-disposition"}]
    return {"target_ref": target, "checkpoint_ref": None, "basis_refs": basis}


def _c201(target: dict[str, Any], subject: str = "selected_projection") -> dict[str, Any]:
    digest = {"algorithm": "sha256", "hex": target["digest"], "subject": subject}
    return {"kind": target["kind"], "id": target["id"], "version": target["version"],
            "digest": digest}  # fmt: skip


def _world_of_a(world: CatalogWorld) -> tuple[dict[str, Any], dict[str, Any]]:
    """Tenant A's object (with provenance) and its group over it."""
    body = catalog_object("dataset", ["A's dataset"], identities=[native("portal", "p-1")])
    body["authority_scope_claims"] = [evidence("policy_evidence", "a-private-claim")]
    body["native_identities"][0]["evidence_refs"] = [evidence("source_observation", "a-obs")]
    created, _, _ = world.command("c201_ui01_4", body)
    assert created.status_code == 202, created.content
    obj = _body(created)["target_ref"]
    grouped, _, _ = world.command("c201_ui04_4", source_group([_c201(obj)]))
    assert grouped.status_code == 202, grouped.content
    return obj, _body(grouped)["target_ref"]


def _unchanged(world: CatalogWorld, obj: dict[str, Any], group: dict[str, Any]) -> None:
    state = world.json(f"{OBJECTS}/{obj['id']}")["state"]
    assert state["ref"] == obj and state["lifecycle"] == "discovered"
    assert world.json(f"{GROUPS}/{group['id']}")["state"]["ref"] == group
    assert [e["action"] for e in world.json(f"{OBJECTS}/{obj['id']}/history")["items"]] == [
        "create"
    ]


def test_another_tenant_may_not_revise_or_retire_an_object(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    obj, group = _world_of_a(world)
    seen = world.json(f"{OBJECTS}/{obj['id']}", "reviewer")
    revised, _, _ = world.command(
        "c201_ui01_5", revision(seen["document"], names=["defaced"]), obj["id"], who="reviewer"
    )
    assert (revised.status_code, _body(revised)["code"]) == (403, "forbidden"), revised.content
    retired, _, _ = world.command("c201_ui01_6", _control(obj), obj["id"], who="reviewer")
    assert (retired.status_code, _body(retired)["code"]) == (403, "forbidden"), retired.content
    _unchanged(world, obj, group)
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in seen["state"]["actions"]}
    assert actions == {
        "c201_ui01_5": ("blocked", "record_of_another_tenant"),
        "c201_ui01_6": ("blocked", "record_of_another_tenant"),
    }


@pytest.mark.parametrize(
    "operation_id", ["c201_ui04_5", "c201_ui04_6", "c201_ui04_7"]
)  # fmt: skip
def test_another_tenants_group_is_absent_to_every_command(
    catalog_world: CatalogWorld, operation_id: str
) -> None:
    world = catalog_world
    obj, group = _world_of_a(world)
    session, context = world.sessions["reviewer"]
    pre = session.precondition(command_target(context.tenant_id, operation_id, group["id"]))
    assert (pre.status_code, _body(pre)["code"]) == (404, "absent"), pre.content
    # Sent with the owner's own admission tag, the command still finds nothing to change.
    owner_session, owner_context = world.sessions["author"]
    owned = owner_session.precondition(
        command_target(owner_context.tenant_id, operation_id, group["id"])
    )
    if_match = _body(owned)["admission_etag"]
    body = (
        source_group([_c201(obj)], ref=_c201(group, "manifest"))
        if operation_id == "c201_ui04_5"
        else _control(group)
    )
    sent, _, _ = world.command(operation_id, body, group["id"], who="reviewer", if_match=if_match)
    assert (sent.status_code, _body(sent)["code"]) == (404, "absent"), sent.content
    _unchanged(world, obj, group)


def test_another_tenants_group_is_never_read_or_named(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    obj, group = _world_of_a(world)
    assert [g["ref"]["id"] for g in world.json(GROUPS)["items"]] == [group["id"]]
    assert world.json(GROUPS, "reviewer")["items"] == []
    for path in (f"{GROUPS}/{group['id']}", f"{GROUPS}/{group['id']}/history"):
        assert world.get(path, "reviewer").status_code == 404, path
    own_links = world.json(f"{OBJECTS}/{obj['id']}")["state"]["links"]
    other_links = world.json(f"{OBJECTS}/{obj['id']}", "reviewer")["state"]["links"]
    assert group["id"] in {link["resource_id"] for link in own_links}
    assert group["id"] not in {link["resource_id"] for link in other_links}


def test_another_tenant_reads_an_object_without_its_provenance(
    catalog_world: CatalogWorld,
) -> None:
    world = catalog_world
    obj, _ = _world_of_a(world)
    retired, _, _ = world.command("c201_ui01_6", _control(obj), obj["id"])
    assert retired.status_code == 202, retired.content
    own = world.json(f"{OBJECTS}/{obj['id']}")
    other = world.json(f"{OBJECTS}/{obj['id']}", "reviewer")
    mine, theirs = own["document"], other["document"]
    assert mine["envelope"]["input_refs"] and mine["metadata_observation_refs"]
    assert mine["authority_scope_claims"] and mine["native_identities"][0]["evidence_refs"]
    assert theirs["envelope"]["input_refs"] == [] and theirs["metadata_observation_refs"] == []
    assert theirs["authority_scope_claims"] == []
    assert theirs["native_identities"] == [{**mine["native_identities"][0], "evidence_refs": []}]
    assert (theirs["names"], theirs["ref"]) == (mine["names"], mine["ref"])
    assert theirs["envelope"]["producer_id"] != mine["envelope"]["producer_id"]
    assert other["state"]["availability"] == "partial"
    assert "provenance_withheld" in other["state"]["omissions"]
    assert "provenance_withheld" not in own["state"]["omissions"]
    listed = world.json(OBJECTS, "reviewer")["items"]
    assert [d["envelope"]["input_refs"] for d in listed] == [[]]
    assert listed[0]["envelope"]["producer_id"] == theirs["envelope"]["producer_id"]
    own_history = world.json(f"{OBJECTS}/{obj['id']}/history")["items"]
    other_history = world.json(f"{OBJECTS}/{obj['id']}/history", "reviewer")["items"]
    assert own_history[-1]["evidence_refs"][0]["id"] == "a-private-disposition"
    assert [e["evidence_refs"] for e in other_history] == [[], []]
    text = json.dumps([other, listed, other_history])
    for private in ("a-private-claim", "a-obs", "seed-observation", "catalog-card",
                    "a-private-disposition", world.principal("author")):  # fmt: skip
        assert private not in text, private


def test_the_producer_pseudonym_differs_per_reader_tenant(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    first, _ = _world_of_a(world)
    second, _ = _world_of_a(world)
    producers = {
        who: [
            world.json(f"{OBJECTS}/{o['id']}", who)["document"]["envelope"]["producer_id"]
            for o in (first, second)
        ]
        for who in ("author", "reviewer")
    }
    assert producers["author"][0] == producers["author"][1]  # one tenant's stable view
    assert producers["reviewer"][0] == producers["reviewer"][1]
    assert set(producers["author"]).isdisjoint(producers["reviewer"])


def test_a_shared_record_needs_a_platform_scope_no_grant_carries(
    catalog_world: CatalogWorld,
) -> None:
    world = catalog_world
    now = datetime(2030, 1, 1, tzinfo=UTC)
    shared = world.catalog.create_object(
        REALM, catalog_object(), "platform", "p", now, tenant_id=None
    )
    for who in ("author", "reviewer"):
        seen = world.json(f"{OBJECTS}/{shared.ref.id}", who)
        reasons = {a["reason_code"] for a in seen["state"]["actions"]}
        assert reasons == {"platform_scope_required"}
        response, _, _ = world.command(
            "c201_ui01_5", revision(seen["document"]), shared.ref.id, who=who
        )
        assert (response.status_code, _body(response)["code"]) == (403, "forbidden")
    state = world.catalog.record(REALM, shared.ref.id)
    assert state is not None and len(state.versions) == 1


def test_a_tenantless_invocation_never_acts_platform_wide(catalog_world: CatalogWorld) -> None:
    """No grant names no tenant, but the owner refuses one before reaching the catalog."""
    invocation = SimpleNamespace(
        realm=REALM, input=catalog_object(), principal_id="p", command_id="c",
        now=datetime(2030, 1, 1, tzinfo=UTC), tenant_id=None, path_parameters=(),
    )  # fmt: skip
    with pytest.raises(CommandRefusal) as raised:
        catalog_world.owner.create_object(invocation)  # type: ignore[arg-type]
    assert (raised.value.status, raised.value.guard) == (403, "platform_scope_required")
    assert catalog_world.catalog.objects(REALM) == ()


@pytest.mark.parametrize("handler", ["revise_group", "retire_group", "resolve_members"])
def test_the_group_handler_itself_finds_another_tenants_group_absent(
    catalog_world: CatalogWorld, handler: str
) -> None:
    """Behind the admission check, the handler refuses too (defence in depth)."""
    world = catalog_world
    obj, group = _world_of_a(world)
    tenant_b = world.sessions["reviewer"][1].tenant_id
    body = (
        source_group([_c201(obj)], ref=_c201(group, "manifest"))
        if handler == "revise_group"
        else _control(group)
    )
    invocation = SimpleNamespace(
        realm=REALM, input=body, principal_id=world.principal("reviewer"), command_id="c",
        now=datetime(2030, 1, 1, tzinfo=UTC), tenant_id=tenant_b,
        path_parameters=(SimpleNamespace(name="id", value=group["id"]),),
    )  # fmt: skip
    with pytest.raises(CommandRefusal) as raised:
        getattr(world.owner, handler)(invocation)
    assert (raised.value.status, raised.value.guard) == (404, "source_group_absent")
    _unchanged(world, obj, group)
