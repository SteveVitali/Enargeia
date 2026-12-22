"""The C201-UI01/UI04 routes are the catalog's bindings, fail closed, and run every operation
through the one shared command protocol with the catalog's own guards.

Shipped runtime: every route is a typed 503. Connected (fixture provider, in-process catalog):
empty first use; create, inspect, revise, retire, history; groups frozen over exact members,
resolved with each member's eligibility, retired; current rights, stale (412), conflict (409),
invalid (400/422), absent and wrong-kind (404), denied (403), unknown authority (503) and a lost
answer (outcome unknown, looked up, never replayed as new); each through the same handler an API
client uses. AC1, AC2, AC-UI (handler leg); ADR-137.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.routes import BINDINGS, REVIEW_DECISION_ROUTES, SOURCE_CATALOG_ROUTES
from engine.workbench.source_catalog import COMMANDS, READS
from tests.engine.workbench.source_catalog.support import (
    GROUPS,
    OBJECTS,
    CatalogWorld,
    command_target,
    context_body,
)
from tests.support.source_catalog import c201_ref, catalog_object, revision, source_group

URL = "https://data.example.invalid/permits.csv"


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _created(world: CatalogWorld, body: dict[str, Any] | None = None) -> dict[str, Any]:
    response, _, _ = world.command("c201_ui01_4", body or catalog_object())
    assert response.status_code == 202, response.content
    return _body(response)["target_ref"]


def _control(target: dict[str, Any], basis: bool = True) -> dict[str, Any]:
    return {
        "target_ref": target,
        "checkpoint_ref": None,
        "basis_refs": [{"schema_uri": "urn:x", "kind": "Disposition", "id": "d-1"}]
        if basis
        else [],
    }


def test_the_routes_are_exactly_the_catalog_bindings() -> None:
    for path, method, operation_id in (*SOURCE_CATALOG_ROUTES, *REVIEW_DECISION_ROUTES):
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in SOURCE_CATALOG_ROUTES} == set(READS) | set(COMMANDS)


def test_the_shipped_runtime_refuses_every_route(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    world.mount.command_provider = None
    world.mount.source_catalog = None
    world.mount.review_decisions = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in (*SOURCE_CATALOG_ROUTES, *REVIEW_DECISION_ROUTES):
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            response = session.post(
                concrete,
                {"context": context_body(context.tenant_id, operation_id), "input": {}},
                HTTP_IDEMPOTENCY_KEY="k",
                HTTP_IF_MATCH="m",
            )
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_a_provider_without_the_catalog_owner_still_refuses(catalog_world: CatalogWorld) -> None:
    catalog_world.mount.source_catalog = None
    response = catalog_world.get(OBJECTS)
    assert (response.status_code, _body(response)["code"]) == (503, "dependency_unavailable")


def test_unknown_current_authority_is_a_typed_503(catalog_world: CatalogWorld) -> None:
    catalog_world.provider.unknown = True
    response = catalog_world.get(OBJECTS)
    assert response.status_code == 503, response.content


def test_empty_first_use_then_the_object_lifecycle_through_http(
    catalog_world: CatalogWorld,
) -> None:
    world = catalog_world
    empty = world.json(OBJECTS)
    assert (empty["items"], empty["completeness"], empty["next_cursor"]) == (
        [], "complete_in_frame", None,
    )  # fmt: skip
    target = _created(world, catalog_object("distribution", [URL]))
    assert target["kind"] == "distribution" and target["version"] == "1"
    read = world.json(f"{OBJECTS}/{target['id']}")
    state, document = read["state"], read["document"]
    assert state["ref"] == target and state["lifecycle"] == "discovered"
    assert document["names"] == [URL] and document["ref"]["id"] == target["id"]
    actions = {a["operation_id"]: (a["state"], a["prerequisite_refs"]) for a in state["actions"]}
    assert actions == {
        "c201_ui01_5": ("available", [target]),
        "c201_ui01_6": ("available", [target]),
    }
    revised, _, _ = world.command(
        "c201_ui01_5", revision(document, names=[URL, "Permits CSV"]), target["id"]
    )
    assert revised.status_code == 202, revised.content
    head = _body(revised)["target_ref"]
    assert head["version"] == "2"
    retired, _, _ = world.command("c201_ui01_6", _control(head), target["id"])
    assert retired.status_code == 202, retired.content
    final = world.json(f"{OBJECTS}/{target['id']}")["state"]
    assert final["lifecycle"] == "retired"
    assert {a["state"] for a in final["actions"]} == {"blocked"}
    history = world.json(f"{OBJECTS}/{target['id']}/history")["items"]
    assert [e["action"] for e in history] == ["create", "revise", "retire"]
    assert [e["actor_display"] for e in history] == ["you"] * 3
    receipts = [_body(r)["operation_id"] for r in (revised, retired)]
    assert [e["operation_id"] for e in history][1:] == receipts  # the caller's own receipts
    versions = world.json(f"{OBJECTS}?filter_ref={target['id']}")["items"]
    assert [v["ref"]["version"] for v in versions] == ["1", "2", "3"]
    assert [v["ref"]["version"] for v in world.json(OBJECTS)["items"]] == ["3"]


def test_equal_submissions_through_http_are_distinct_objects(catalog_world: CatalogWorld) -> None:
    body = catalog_object("dataset", [URL])
    first, second = _created(catalog_world, body), _created(catalog_world, body)
    assert first["id"] != second["id"]
    assert len(catalog_world.json(OBJECTS)["items"]) == 2


def test_a_stale_preview_is_412_and_a_stale_expected_head_is_409(
    catalog_world: CatalogWorld,
) -> None:
    world = catalog_world
    target = _created(world)
    document = world.json(f"{OBJECTS}/{target['id']}")["document"]
    session, context = world.sessions["author"]
    pre = session.precondition(command_target(context.tenant_id, "c201_ui01_5", target["id"]))
    old_if_match = _body(pre)["admission_etag"]
    moved, _, _ = world.command("c201_ui01_5", revision(document), target["id"])
    assert moved.status_code == 202
    stale, _, _ = world.command(
        "c201_ui01_5", revision(document), target["id"], if_match=old_if_match
    )
    assert stale.status_code == 412, stale.content
    conflict, _, _ = world.command("c201_ui01_5", revision(document), target["id"])
    assert (conflict.status_code, _body(conflict)["code"]) == (409, "conflict")


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        pytest.param({**catalog_object(), "kind": "mirror"}, 400, "invalid_request", id="shape"),
        pytest.param(catalog_object(readiness="qualified"), 422, "invalid_semantics",
                     id="readiness"),
        pytest.param(catalog_object(parents=[c201_ref("publisher", "absent", "1")]), 422,
                     "invalid_semantics", id="unresolved-parent"),
    ],
)  # fmt: skip
def test_an_invalid_create_names_the_field(
    catalog_world: CatalogWorld, body: dict[str, Any], status: int, code: str
) -> None:
    response, _, _ = catalog_world.command("c201_ui01_4", body)
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (status, code), problem
    assert all(e["pointer"].startswith("/input/") for e in problem["field_errors"])
    assert problem["field_errors"]
    assert catalog_world.json(OBJECTS)["items"] == []


def test_absent_and_wrong_kind_records_are_404(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    target = _created(world)
    assert world.get(f"{OBJECTS}/absent").status_code == 404
    assert world.get(f"{GROUPS}/{target['id']}").status_code == 404
    session, context = world.sessions["author"]
    wrong = session.precondition(command_target(context.tenant_id, "c201_ui04_7", target["id"]))
    assert (wrong.status_code, _body(wrong)["code"]) == (404, "absent")


def test_a_control_target_must_be_the_exact_head(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    target = _created(world)
    unversioned = {k: target[k] for k in ("schema_uri", "kind", "id")}
    refused = world.command("c201_ui01_6", _control(unversioned), target["id"])[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    wrong_schema = {
        **target,
        "schema_uri": "urn:enargeia:phase2:c201:candidate:1#/$defs/SourceGroup",
    }
    refused = world.command("c201_ui01_6", _control(wrong_schema), target["id"])[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    wrong_digest = {**target, "digest": "f" * 64}
    stale = world.command("c201_ui01_6", _control(wrong_digest), target["id"])[0]
    assert (stale.status_code, _body(stale)["code"]) == (409, "conflict")
    no_basis = world.command("c201_ui01_6", _control(target, basis=False), target["id"])[0]
    assert (no_basis.status_code, _body(no_basis)["code"]) == (422, "invalid_semantics")
    checkpoint = {**_control(target), "checkpoint_ref": target}
    refused = world.command("c201_ui01_6", checkpoint, target["id"])[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")


def test_a_missing_permission_is_denied_and_shown(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    target = _created(world)
    world.provider.removed = frozenset({"engine.catalog.retire"})
    state = world.json(f"{OBJECTS}/{target['id']}")["state"]
    actions = {a["operation_id"]: (a["state"], a["reason_code"]) for a in state["actions"]}
    assert actions["c201_ui01_6"] == ("disabled", "permission_denied")
    session, context = world.sessions["author"]
    pre = session.precondition(command_target(context.tenant_id, "c201_ui01_6", target["id"]))
    assert pre.status_code == 403, pre.content
    world.provider.removed = frozenset({"engine.catalog.read"})
    assert world.get(OBJECTS).status_code == 403


def test_a_command_under_another_purpose_is_refused(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    session, context = world.sessions["author"]
    target = {**command_target(context.tenant_id, "c201_ui01_4", None), "purpose": "other"}
    pre = session.precondition(target)
    assert (pre.status_code, _body(pre)["code"]) == (403, "forbidden")


def test_groups_freeze_exact_members_and_report_eligibility(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    assert world.json(GROUPS)["items"] == []
    a = _created(world, catalog_object("distribution", ["A"]))
    b = _created(world, catalog_object("data_service", ["B"]))
    members = [world.json(f"{OBJECTS}/{t['id']}")["document"]["ref"] for t in (a, b)]
    response, _, _ = world.command("c201_ui04_4", source_group(members))
    assert response.status_code == 202, response.content
    group = _body(response)["target_ref"]
    read = world.json(f"{GROUPS}/{group['id']}")
    assert read["document"]["members"] == members and read["document"]["authority_union"] is False
    assert read["state"]["lifecycle"] == "frozen" and read["state"]["availability"] == "available"
    a_doc = world.json(f"{OBJECTS}/{a['id']}")["document"]
    assert world.command("c201_ui01_5", revision(a_doc), a["id"])[0].status_code == 202
    resolved, _, _ = world.command("c201_ui04_7", _control(group, basis=False), group["id"])
    assert resolved.status_code == 202, resolved.content
    state = world.json(f"{GROUPS}/{group['id']}")["state"]
    assert state["availability"] == "partial" and state["omissions"] == ["member_superseded"]
    links = {(link["rel"], link["resource_id"]) for link in state["links"]}
    assert {("member_superseded", a["id"]), ("member_current", b["id"])} <= links
    dependents = world.json(f"{OBJECTS}/{b['id']}")["state"]["links"]
    assert {"rel": "dependent", "operation_id": "c201_ui04_2", "resource_id": group["id"]} in (
        dependents
    )
    head = state["ref"]
    retired = world.command("c201_ui04_6", _control(head), group["id"])[0]
    assert retired.status_code == 202, retired.content
    history = world.json(f"{GROUPS}/{group['id']}/history")["items"]
    assert [e["action"] for e in history] == ["create", "resolve_members", "retire"]


def test_a_group_member_of_an_unlanded_kind_is_refused(catalog_world: CatalogWorld) -> None:
    stream = c201_ref("acquisition_stream", "stream-1", "1")
    response, _, _ = catalog_world.command("c201_ui04_4", source_group([stream]))
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (422, "invalid_semantics")
    assert problem["field_errors"] == [
        {"pointer": "/input/members/0", "code": "member_kind_unavailable"}
    ]


def test_a_lost_answer_is_outcome_unknown_and_never_replayed_as_new(
    catalog_world: CatalogWorld,
) -> None:
    world = catalog_world
    world.catalog.lose_next()
    response, if_match, key = world.command("c201_ui01_4", catalog_object())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id, "c201_ui01_4"), "input": catalog_object()}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id, tenant_id=context.tenant_id, realm="synthetic",
        method="POST", operation_id="c201_ui01_4", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )  # fmt: skip
    lookup = session.lookup(
        {
            "target": command_target(context.tenant_id, "c201_ui01_4", None),
            "idempotency_key": key,
            "request_fingerprint": fingerprint,
        }
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(OBJECTS, body, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match)
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert len(world.json(OBJECTS)["items"]) == 1  # the effect happened once


def test_the_same_key_and_body_replays_the_receipt(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    first, if_match, key = world.command("c201_ui01_4", catalog_object())
    again, _, _ = world.command("c201_ui01_4", catalog_object(), key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    other, _, _ = world.command("c201_ui01_4", catalog_object("publisher"), key=key,
                                if_match=if_match)  # fmt: skip
    assert other.status_code == 409, other.content
    assert len(world.json(OBJECTS)["items"]) == 1


def test_another_principal_sees_a_pseudonym_and_no_command_id(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    target = _created(world)
    entry = world.json(f"{OBJECTS}/{target['id']}/history", "reviewer")["items"][0]
    assert entry["actor_display"].startswith("principal ") and entry["operation_id"] == "withheld"
    assert world.principal("author") not in json.dumps(entry)


def test_list_pages_are_bounded_and_cursor_checked(catalog_world: CatalogWorld) -> None:
    world = catalog_world
    for _ in range(3):
        _created(world)
    page = world.json(f"{OBJECTS}?limit=2")
    assert len(page["items"]) == 2 and page["next_cursor"]
    rest = world.json(f"{OBJECTS}?limit=2&cursor={page['next_cursor']}")
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None
    assert world.get(f"{OBJECTS}?cursor=nope").status_code == 400
    assert world.get(f"{OBJECTS}?cursor={'a' * 64}").status_code == 410  # no longer listed
    assert world.get(f"{OBJECTS}?limit=201").status_code == 400
