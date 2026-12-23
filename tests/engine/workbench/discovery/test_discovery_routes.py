"""C201-UI05/UI07 over direct HTTP: the same shared handler for every client, empty first use, the
seed → campaign → iteration → frontier → freshness journey, immutable history, and the permission,
scope, kind, digest, currentness, head, stale, conflict, unknown and outcome-unknown branches
(AC-UI at the fixture layer; staging is D-DISC02-2)."""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from typing import Any

from engine.discovery import MetadataFreshness
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import command_fingerprint, read_body
from engine.workbench.discovery import COMMANDS, DISCOVERY_PURPOSE, READS
from engine.workbench.routes import BINDINGS, DISCOVERY_ROUTES
from tests.engine.workbench.discovery.support import (
    CAMPAIGNS,
    DiscoveryRouteWorld,
    context_body,
)
from tests.support.source_catalog import BUDGET_ROOT, REALM, evidence, revision


def _body(response: Any) -> Any:
    return json.loads(response.content)


def _run(world: DiscoveryRouteWorld, campaign_id: str) -> None:
    """The kernel's attempt of the campaign's open iteration (the scheduler's part)."""
    state = world.campaigns.campaign(REALM, campaign_id)
    assert state is not None and state.open_iteration is not None
    world.campaigns.run_iteration(REALM, state.open_iteration, "job", 1, world.base.tick)


def test_the_routes_are_exactly_the_ui05_and_ui07_bindings() -> None:
    for path, method, operation_id in DISCOVERY_ROUTES:
        http = catalog().operation(operation_id).http()
        assert (http["path"], http["method"].upper()) == (path, method)
        assert BINDINGS[path, method].operations == (operation_id,)
    assert {op for _, _, op in DISCOVERY_ROUTES} == set(READS) | set(COMMANDS)


def test_the_shipped_runtime_refuses_every_route(discovery_world: DiscoveryRouteWorld) -> None:
    world = discovery_world
    world.mount.command_provider = None
    world.mount.discovery = None
    session, context = world.sessions["author"]
    seen = {}
    for path, method, operation_id in DISCOVERY_ROUTES:
        concrete = path.replace("{id}", "x")
        if method == "GET":
            response = session.get(concrete)
        else:
            body = {"context": context_body(context.tenant_id), "input": {}}
            response = session.post(concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m")
        seen[operation_id] = response.status_code
    assert set(seen.values()) == {503}, seen


def test_empty_first_use_then_the_discovery_journey_through_http(discovery_world) -> None:
    world = discovery_world
    empty = world.json(CAMPAIGNS)
    assert (empty["items"], empty["completeness"]) == ([], "complete_in_frame")
    campaign_id, state = world.campaign()
    assert state["lifecycle"] == "ready"
    actions = {a["operation_id"]: a["state"] for a in state["actions"]}
    assert actions == {"c201_ui05_5": "available", "c201_ui05_6": "available",
                       "c201_ui05_7": "available", "c201_ui05_8": "blocked",
                       "c201_ui05_9": "available"}  # fmt: skip
    started = world.ok("c201_ui05_6", world.control(state), campaign_id)
    assert started["state"] == "waiting" and started["job_id"].startswith("job-")
    (start,) = world.started
    assert start.budget_root_id == "catalog-root"
    _run(world, campaign_id)
    read = world.json(f"{CAMPAIGNS}/{campaign_id}")
    assert read["state"]["lifecycle"] == "ready"
    assert {link["rel"] for link in read["state"]["links"]} >= {"history", "frontier", "candidate"}
    frontier = world.json(f"{CAMPAIGNS}/{campaign_id}/frontier")
    states = {item["state"] for item in frontier["items"]}
    assert states >= {"expanded", "terminal"} and frontier["omission_codes"] == [
        "unexpanded_entries"
    ]
    for item in frontier["items"]:
        ranked = item["state"] == "expanded" or item["stop_reason"] == "no_links"
        prefix = "tier" if ranked else "not ranked: recorded unexpanded"
        assert item["priority_explanation"].startswith(prefix), item
    history = world.json(f"{CAMPAIGNS}/{campaign_id}/history")
    actions_seen = [e["action"].split(" ")[0] for e in history["items"]]
    assert actions_seen == ["create", "iteration_start", "iteration_stop"]
    assert history["items"][0]["actor_display"] == "you"
    assert history["items"][1]["operation_id"] != "withheld"
    seed_object = world.base.candidate_id
    fresh = world.json(f"/v1/engine/catalog/objects/{seed_object}/freshness")
    assert fresh["document"]["row_freshness_claim"] is False
    assert fresh["state"]["lifecycle"] == "current"


def test_a_metadata_check_draft_is_authored_and_read_by_its_kind(discovery_world) -> None:
    world = discovery_world
    campaign_id, state = world.campaign()
    world.ok("c201_ui05_6", world.control(state), campaign_id)
    _run(world, campaign_id)
    head = world.json(f"/v1/engine/catalog/objects/{world.base.candidate_id}")["state"]["ref"]
    observation = world.json(f"/v1/engine/catalog/objects/{world.base.candidate_id}/freshness")
    body = {
        "name": "portal card recheck", "version": "draft-1", "expected_previous": None,
        "catalog_object_ref": head,
        "connector_ref": {"schema_uri": "urn:t#/$defs/Connector", "kind": "ConnectorDraft",
                          "id": "connector-1"},
        "metadata_fields": ["title", "download_locator"],
        "comparison_observation_ref": observation["state"]["ref"],
        "max_requests": 1, "max_bytes": 4096, "max_elapsed_ms": 1000, "metadata_only": True,
        "use_evaluation_ref": world.review.ref.wire(),
    }  # fmt: skip
    receipt = world.ok("c201_ui07_2", body)
    ref = receipt["result_refs"][0]
    read = world.json(f"/v1/engine/authoring-artifacts/{ref['id']}")
    assert read["document"]["kind"] == "MetadataCheckDraft"
    assert read["document"]["body"]["metadata_fields"] == ["title", "download_locator"]
    revised = {**body, "version": "draft-2", "expected_previous": ref}
    assert world.ok("c201_ui07_2", revised)["result_refs"][0]["version"] == "2"
    stale = world.command("c201_ui07_2", revised)[0]
    assert (stale.status_code, _body(stale)["code"]) == (409, "conflict")
    other_kind = {**body, "catalog_object_ref": {**head, "kind": "dataset"}}
    refused = world.command("c201_ui07_2", other_kind)[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    wrong = {**body, "use_evaluation_ref": {**world.review.ref.wire(), "kind": "Other"}}
    refused = world.command("c201_ui07_2", wrong)[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")


def test_a_stale_preview_is_412_and_a_stale_head_409(discovery_world) -> None:
    world = discovery_world
    campaign_id, state = world.campaign()
    document = world.json(f"{CAMPAIGNS}/{campaign_id}")["document"]
    revised = {**copy.deepcopy(document), "max_depth": 1}
    first, if_match, _ = world.command("c201_ui05_5", revised, campaign_id)
    assert first.status_code == 202, first.content
    second, _, _ = world.command("c201_ui05_5", revised, campaign_id, "author", "other", if_match)
    assert second.status_code == 412, second.content
    third, _, _ = world.command("c201_ui05_5", revised, campaign_id)
    assert (third.status_code, _body(third)["code"]) == (409, "conflict")
    paused = world.command("c201_ui05_7", world.control(state), campaign_id)[0]
    assert (paused.status_code, _body(paused)["code"]) == (409, "conflict")  # old head


def test_wrong_kind_inexact_and_malformed_inputs_are_refused(discovery_world) -> None:
    world = discovery_world
    campaign_id, state = world.campaign()
    wrong = world.control(state)
    wrong["target_ref"] = {**state["ref"], "kind": "CatalogObject"}
    response = world.command("c201_ui05_6", wrong, campaign_id)[0]
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    unversioned = world.control(state)
    unversioned["target_ref"] = {k: state["ref"][k] for k in ("schema_uri", "kind", "id")}
    response = world.command("c201_ui05_6", unversioned, campaign_id)[0]
    assert response.status_code == 422
    malformed = world.campaign_body([], max_depth=-1)
    response = world.command("c201_ui05_4", malformed)[0]
    assert response.status_code == 400
    assert {e["pointer"] for e in _body(response)["field_errors"]} == {"/input/max_depth"}
    other_root = world.campaign_body([])
    other_root["budget"]["root_id"] = "another-root"
    response = world.command("c201_ui05_4", other_root)[0]
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    bad_seed = world.command("c201_ui05_11", world.seed_body(kind="web"))[0]
    assert bad_seed.status_code == 400


def test_an_iteration_is_charged_only_to_the_root_the_protocol_checked(discovery_world) -> None:
    """A campaign recorded (by the library) against another root cannot be iterated under the
    checked root: 422 before any job is admitted (a pause or cancel charges nothing)."""
    world = discovery_world
    seeded = world.ok("c201_ui05_11", world.seed_body())
    body = world.campaign_body([seeded["result_refs"][0]["id"]])
    body["budget"]["root_id"] = "another-root"
    version = world.campaigns.create(REALM, body, world.principal("author"), "lib",
                                     world.base.tick(), tenant_id=world.tenant())  # fmt: skip
    state = world.json(f"{CAMPAIGNS}/{version.campaign_id}")["state"]
    response = world.command("c201_ui05_6", world.control(state), version.campaign_id)[0]
    assert (response.status_code, _body(response)["code"]) == (422, "invalid_semantics")
    assert world.started == []


def test_another_tenant_sees_no_campaign_and_changes_nothing(discovery_world) -> None:
    world = discovery_world
    campaign_id, state = world.campaign()
    assert world.json(CAMPAIGNS, "outsider")["items"] == []
    response = world.get(f"{CAMPAIGNS}/{campaign_id}", "outsider")
    assert (response.status_code, _body(response)["code"]) == (404, "absent")
    paused = world.command("c201_ui05_7", world.control(state), campaign_id, "outsider")[0]
    assert paused.status_code == 404, paused.content
    seed = world.command("c201_ui05_11", world.seed_body(), who="outsider")[0]
    assert (seed.status_code, _body(seed)["code"]) == (422, "invalid_semantics")
    assert world.get(f"/v1/engine/catalog/objects/{world.base.candidate_id}/freshness",
                     "outsider").status_code == 404  # fmt: skip


def test_another_tenants_campaign_has_no_transport_head(discovery_world) -> None:
    """The shared admission sees no head for another tenant's campaign (the precondition read is
    the absent answer), so no If-Match can ever be issued for it."""
    world = discovery_world
    campaign_id, _ = world.campaign()
    session, context = world.sessions["outsider"]
    target = {"operation_id": "c201_ui05_7", "path_parameters": [{"name": "id",
              "value": campaign_id}], "realm": REALM, "tenant_id": context.tenant_id,
              "purpose": DISCOVERY_PURPOSE}  # fmt: skip
    assert session.precondition(target).status_code == 404


def test_a_missing_permission_and_unknown_control_refuse(discovery_world) -> None:
    world = discovery_world
    campaign_id, _ = world.campaign()
    world.provider.removed = frozenset({"engine.catalog.pause"})
    session, context = world.sessions["author"]
    target = {"operation_id": "c201_ui05_7", "path_parameters": [{"name": "id",
              "value": campaign_id}], "realm": REALM, "tenant_id": context.tenant_id,
              "purpose": DISCOVERY_PURPOSE}  # fmt: skip
    assert session.precondition(target).status_code == 403
    world.provider.removed = frozenset()
    world.provider.unknown = True
    assert world.get(CAMPAIGNS).status_code == 503


def test_a_lost_answer_is_outcome_unknown_and_never_repeated(discovery_world) -> None:
    world = discovery_world
    original = world.campaigns.add_seed

    def losing(*args: Any, **kwargs: Any) -> Any:
        world.campaigns.add_seed = original  # type: ignore[method-assign]
        original(*args, **kwargs)
        raise ConnectionResetError("the registry's answer was lost after its effect")

    world.campaigns.add_seed = losing  # type: ignore[method-assign]
    response, if_match, key = world.command("c201_ui05_11", world.seed_body())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, context = world.sessions["author"]
    body = {"context": context_body(context.tenant_id), "input": world.seed_body()}
    fingerprint = command_fingerprint(
        principal_id=context.principal_id, tenant_id=context.tenant_id, realm=REALM,
        method="POST", operation_id="c201_ui05_11", path_parameters=(), if_match=if_match,
        input_body=read_body(json.dumps(body).encode()).exact,
    )  # fmt: skip
    target = {"operation_id": "c201_ui05_11", "path_parameters": [], "realm": REALM,
              "tenant_id": context.tenant_id, "purpose": DISCOVERY_PURPOSE}  # fmt: skip
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprint}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")


def test_the_same_key_replays_and_a_changed_body_conflicts(discovery_world) -> None:
    world = discovery_world
    first, if_match, key = world.command("c201_ui05_11", world.seed_body())
    again, _, _ = world.command("c201_ui05_11", world.seed_body(), key=key, if_match=if_match)
    assert again.status_code == 202 and _body(again) == _body(first)
    changed = world.seed_body(reason="another reason")
    other, _, _ = world.command("c201_ui05_11", changed, key=key, if_match=if_match)
    assert other.status_code == 409


def test_pause_resume_and_cancel_through_http(discovery_world) -> None:
    world = discovery_world
    campaign_id, state = world.campaign()
    world.ok("c201_ui05_6", world.control(state), campaign_id)
    running = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    assert running["lifecycle"] == "running" and running["omissions"] == ["iteration_running"]
    world.ok("c201_ui05_7", world.control(running), campaign_id)
    paused = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    assert paused["lifecycle"] == "paused"
    resumed = world.ok("c201_ui05_8", world.control(paused), campaign_id)
    assert resumed["result_refs"][0]["version"] == "4"
    assert [s.start_ordinal for s in world.started] == [1, 2]
    current = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    world.ok("c201_ui05_9", world.control(current), campaign_id)
    cancelled = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    assert cancelled["lifecycle"] == "cancelled"
    blocked = {a["operation_id"]: a["reason_code"] for a in cancelled["actions"]}
    assert blocked["c201_ui05_9"] == "campaign_cancelled"


def test_an_exhausted_root_never_blocks_pause_or_cancel(discovery_world) -> None:
    """A pause or cancellation charges nothing: it is admitted under the campaign's own root when
    that root is recorded but exhausted (ADR-143 §7, ADR-128 §1); naming another root is 422, and
    a resume or an iteration still refuses the exhausted root (429)."""
    world = discovery_world
    campaign_id, state = world.campaign()
    world.ok("c201_ui05_6", world.control(state), campaign_id)
    roots = {BUDGET_ROOT: "exhausted", "another-root": "admitted"}
    world.provider.budget_root = lambda scope, root: roots.get(root, "absent")  # type: ignore
    running = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    elsewhere = world.command("c201_ui05_7", world.control(running), campaign_id,
                              budget_root_id="another-root")[0]  # fmt: skip
    assert elsewhere.status_code == 422, elsewhere.content
    assert json.loads(elsewhere.content)["code"] == "invalid_semantics"
    paused = world.command("c201_ui05_7", world.control(running), campaign_id)[0]
    assert paused.status_code == 202, paused.content
    held = world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]
    assert held["lifecycle"] == "paused"
    resumed = world.command("c201_ui05_8", world.control(held), campaign_id)[0]
    assert resumed.status_code == 429, resumed.content
    cancelled = world.command("c201_ui05_9", world.control(held), campaign_id)[0]
    assert cancelled.status_code == 202, cancelled.content
    assert world.json(f"{CAMPAIGNS}/{campaign_id}")["state"]["lifecycle"] == "cancelled"
    assert [s.start_ordinal for s in world.started] == [1]


def test_list_pages_are_bounded_and_cursor_checked(discovery_world) -> None:
    world = discovery_world
    for _ in range(3):
        world.campaign()
    first = world.json(f"{CAMPAIGNS}?limit=2")
    assert len(first["items"]) == 2 and first["next_cursor"] is not None
    rest = world.json(f"{CAMPAIGNS}?limit=2&cursor={first['next_cursor']}")
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None
    assert world.get(f"{CAMPAIGNS}?cursor=unknown").status_code == 410
    assert world.get(f"{CAMPAIGNS}?sort=name").status_code == 400


def test_a_check_draft_names_a_catalog_object_by_its_own_schema(discovery_world) -> None:
    """A ``catalog_object_ref`` of another schema is 422, as is a use review of another object;
    the same draft naming the reviewed object exactly is accepted."""
    world = discovery_world
    head = world.json(f"/v1/engine/catalog/objects/{world.base.candidate_id}")["state"]["ref"]
    body = {
        "name": "portal card recheck", "version": "draft-1", "expected_previous": None,
        "catalog_object_ref": {**head, "schema_uri": "urn:enargeia:other#/$defs/CatalogObject"},
        "connector_ref": {"schema_uri": "urn:t#/$defs/Connector", "kind": "ConnectorDraft",
                          "id": "connector-1"},
        "metadata_fields": ["title"], "comparison_observation_ref": None,
        "max_requests": 1, "max_bytes": 4096, "max_elapsed_ms": 1000, "metadata_only": True,
        "use_evaluation_ref": world.review.ref.wire(),
    }  # fmt: skip
    refused = world.command("c201_ui07_2", body)[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    assert world.ok("c201_ui07_2", {**body, "catalog_object_ref": head})["result_refs"]


def _ids():  # type: ignore[no-untyped-def]
    count = iter(range(10**6))
    return lambda prefix: f"{prefix}-{next(count)}"


def test_a_freshness_read_is_stale_once_a_current_field_is_due(discovery_world) -> None:
    world = discovery_world
    # A short check contract, so the read stays inside the session's lifetime.
    world.campaigns.freshness = MetadataFreshness(_ids(), recheck_after=timedelta(minutes=2))
    campaign_id, state = world.campaign()
    world.ok("c201_ui05_6", world.control(state), campaign_id)
    state = world.campaigns.campaign(REALM, campaign_id)
    assert state is not None and state.open_iteration is not None
    at = world.mount.now()
    world.campaigns.run_iteration(REALM, state.open_iteration, "job", 1, lambda: at)
    path = f"/v1/engine/catalog/objects/{world.base.candidate_id}/freshness"
    assert world.json(path)["state"]["lifecycle"] == "current"
    later = at + timedelta(minutes=5)
    world.mount.now = lambda: later
    due = world.json(path)["state"]
    assert due["lifecycle"] == "stale" and "check_due" in due["omissions"]


def test_a_huge_budget_limit_is_refused_up_front(discovery_world) -> None:
    world = discovery_world
    seeded = world.ok("c201_ui05_11", world.seed_body())
    body = world.campaign_body([str(seeded["result_refs"][0]["id"])])
    body["budget"]["dimensions"][0]["limit"] = 10**400
    refused = world.command("c201_ui05_4", body)[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")


def test_a_seed_off_its_reviews_object_is_refused_over_http(discovery_world) -> None:
    world = discovery_world
    body = world.seed_body(locator="http://169.254.169.254/latest/meta-data")
    refused = world.command("c201_ui05_11", body)[0]
    assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")


def test_a_locator_the_author_records_after_review_admits_no_seed_over_http(
    discovery_world,
) -> None:
    """The re-review's probe (ADR-144 §1): one author session revises its admitted object to
    record an internal locator (202), then seeds it: refused, so no campaign can read it. Once an
    approver who never authored the object triages that exact version, a seed is admitted at a
    locator the reviewer saw."""
    world = discovery_world
    target = "http://169.254.169.254/latest/meta-data"
    mirror = "https://portal.example.test/catalog?page=2"
    oid = world.base.candidate_id
    document = world.json(f"/v1/engine/catalog/objects/{oid}")["document"]
    refs = [
        *document["metadata_observation_refs"],
        evidence("metadata_observation", "self-recorded", target),
        evidence("metadata_observation", "self-recorded-mirror", mirror),
    ]
    revised = world.command("c201_ui01_5", revision(document, metadata_observation_refs=refs), oid)
    assert revised[0].status_code == 202, revised[0].content
    for locator in (target, mirror):
        refused = world.command("c201_ui05_11", world.seed_body(locator=locator))[0]
        assert (refused.status_code, _body(refused)["code"]) == (422, "invalid_semantics")
    assert world.source.reads == []
    world.base.triage(tenant_id=world.tenant())
    seeded = world.ok("c201_ui05_11", world.seed_body(locator=mirror))
    assert seeded["result_refs"][0]["id"]
