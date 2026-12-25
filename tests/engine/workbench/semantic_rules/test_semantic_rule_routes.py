"""SEM-C05 over the shared protocol (AC-UI direct-HTTP leg; the mounted panels are deferred,
D-SEM02A-3): one handler for the browser and API clients; success, unknown, stale, denied,
partial, conflict and outcome unknown; negatives for permission, scope, schema and digest,
currentness and wrong kind. A record is immutable: there is no revision, list or history route
(the empty state is an absent record, 404)."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from typing import Any

from engine.codec import owner_digest
from engine.semantic_rules import SCHEMA_URI
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import (
    CommandRefusal,
    CommandRegistry,
    command_fingerprint,
    read_body,
)
from engine.workbench.routes import BINDINGS, SEMANTIC_RULES_ROUTES
from engine.workbench.semantic_rules import COMMANDS, READS, SEMANTIC_RULES_PURPOSE
from tests.engine.workbench.semantic_rules.support import (
    GETS,
    POSTS,
    REGISTRIES,
    REGISTRY_POST,
    RULE_POST,
    RULES,
    TRANSFORM_POST,
    TRANSFORMS,
    RulesRouteWorld,
    artifact,
    command_target,
    context_body,
)
from tests.support.semantic_rules import (
    GEOMETRY_REFS,
    TRANSFORM_OPERATORS,
    condition,
    journey_instance,
    read,
    registry_body,
    rules_grant,
    transform_body,
)


def _body(response: Any) -> Any:
    return json.loads(response.content)


def test_every_route_is_bound_once_to_its_operation() -> None:
    paths = {path for path, _, _ in SEMANTIC_RULES_ROUTES}
    bound = {o for (p, m), b in BINDINGS.items() if p in paths for o in b.operations}
    assert bound == set(READS) | set(COMMANDS)
    assert (
        len(SEMANTIC_RULES_ROUTES) == 6 and set(GETS) == set(READS) and set(POSTS) == set(COMMANDS)
    )
    assert {catalog().operation(op).permission for op in READS} == {"engine.meaning.read"}
    assert {catalog().operation(op).permission for op in COMMANDS} == {"engine.meaning.author"}


def test_without_an_owner_every_route_is_a_typed_503(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    world.mount.semantic_rules = None  # the shipped runtime: no owner, no handler
    world.mount.command_registry = CommandRegistry(catalog())
    for path, method, op in SEMANTIC_RULES_ROUTES:
        concrete = path.replace("{id}", "record-1")
        if method == "GET":
            response = world.get(concrete)
        else:
            body = {"context": context_body(world.tenant), "input": {}}
            response = world.sessions["author"][0].post(
                concrete, body, HTTP_IDEMPOTENCY_KEY="k", HTTP_IF_MATCH="m"
            )
        assert response.status_code == 503, (op, response.content)


def test_a_registry_transform_and_rule_are_recorded_and_read(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    registry = world.created(REGISTRY_POST, registry_body(*TRANSFORM_OPERATORS))
    assert registry["schema_uri"] == SCHEMA_URI["OperatorRegistryVersion"]
    transform = world.created(TRANSFORM_POST, transform_body("normalize_text"))
    node = {
        "op": "normalize_text",
        "input": read("permit:/fields/status"),
        "transform_rule_ref": artifact(transform),
    }
    rule = world.created(RULE_POST, condition({"op": "is_known", "input": node}))
    for path, target in ((REGISTRIES, registry), (TRANSFORMS, transform), (RULES, rule)):
        read_back = world.json(f"{path}/{target['id']}")
        state, document = read_back["state"], read_back["document"]
        assert state["ref"] == target and state["availability"] == "available"
        assert (state["lifecycle"], state["omissions"], state["actions"], state["links"]) == (
            "recorded",
            [],
            [],
            [],
        )
        assert document["artifact"] == artifact(target)
        assert owner_digest("logical-artifact/1", document).hex == target["digest"]


def test_the_served_document_is_exactly_the_recorded_body(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    sent = journey_instance(9)
    target = world.created(RULE_POST, sent)
    document = world.json(f"{RULES}/{target['id']}")["document"]
    assert document["body"] == sent["body"]  # the F3 extent and its unknowns, unchanged
    assert document["artifact"] != sent["artifact"]  # the server's identity replaced the client's


def test_an_absent_record_is_404_and_a_wrong_kind_path_is_404(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    assert world.get(f"{RULES}/semantic-rule-absent").status_code == 404
    registry = world.created(REGISTRY_POST, registry_body())
    assert world.get(f"{RULES}/{registry['id']}").status_code == 404
    assert world.get(f"{TRANSFORMS}/{registry['id']}").status_code == 404
    assert world.get(f"{REGISTRIES}/{registry['id']}").status_code == 200


def test_a_schema_invalid_body_is_422_with_its_pointer(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    body = registry_body()
    body["operators"][0]["network_allowed"] = True
    response, _, _, _ = world.command(REGISTRY_POST, body)
    problem = _body(response)
    assert (response.status_code, problem["code"]) == (422, "invalid_semantics")
    assert problem["field_errors"] == [
        {"pointer": "/input/operators/0/network_allowed", "code": "registry_schema_invalid"}
    ]


def test_a_wrong_kind_body_is_refused(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    as_rule, _, _, _ = world.command(RULE_POST, registry_body())
    assert (as_rule.status_code, _body(as_rule)["field_errors"][0]["code"]) == (
        422,
        "rule_schema_invalid",
    )
    as_transform, _, _, _ = world.command(TRANSFORM_POST, journey_instance(6))
    assert _body(as_transform)["field_errors"][0]["code"] == "transform_schema_invalid"


def test_a_semantic_refusal_is_422_and_records_nothing(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    response, _, _, _ = world.command(TRANSFORM_POST, transform_body("normalize_text"))
    assert (response.status_code, _body(response)["field_errors"]) == (
        422,
        [{"pointer": "/input/operator_contract_ref", "code": "operator_contract_unregistered"}],
    )
    assert world.rules.records("synthetic", "TransformRule", tenant_id=world.tenant) == ()


def test_a_stale_if_match_is_412(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    _, stale, _, _ = world.command(REGISTRY_POST, registry_body())
    world.provider.epoch = "6"  # the admission was bound to another policy epoch
    again, _, _, _ = world.command(REGISTRY_POST, registry_body(), if_match=stale)
    assert again.status_code == 412, again.content


def test_another_tenant_never_sees_or_cites_a_record(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    registry = world.created(REGISTRY_POST, registry_body(*TRANSFORM_OPERATORS))
    transform = world.created(TRANSFORM_POST, transform_body("normalize_text"))
    assert world.get(f"{REGISTRIES}/{registry['id']}", "other").status_code == 404
    assert world.get(f"{TRANSFORMS}/{transform['id']}", "other").status_code == 404
    response, _, _, _ = world.command(TRANSFORM_POST, transform_body("normalize_text"), "other")
    assert _body(response)["field_errors"][0]["code"] == "operator_contract_unregistered"
    node = {
        "op": "normalize_text",
        "input": read("permit:/fields/a"),
        "transform_rule_ref": artifact(transform),
    }
    response, _, _, _ = world.command(
        RULE_POST, condition({"op": "is_known", "input": node}), "other"
    )
    assert _body(response)["field_errors"][0]["code"] == "reference_unresolved"


def test_permission_scope_and_unknown_authority(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    registry = world.created(REGISTRY_POST, registry_body())
    world.provider.removed = frozenset({"engine.meaning.read"})
    assert world.get(f"{REGISTRIES}/{registry['id']}").status_code == 403
    world.provider.removed = frozenset({"engine.meaning.author"})
    session, signed = world.sessions["author"]
    pre = session.precondition(command_target(signed.tenant_id, REGISTRY_POST))
    assert pre.status_code == 403, pre.content
    world.provider.removed = frozenset()
    world.provider.unknown = True
    assert world.get(f"{REGISTRIES}/{registry['id']}").status_code == 503


def test_a_record_whose_citations_no_longer_hold_is_partial(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    world.created(REGISTRY_POST, registry_body(*TRANSFORM_OPERATORS))
    geometry = world.created(TRANSFORM_POST, transform_body("normalize_geometry"))
    world.artifacts.unpin(world.tenant, dict(GEOMETRY_REFS)["pipeline_ref"])
    state = world.json(f"{TRANSFORMS}/{geometry['id']}")["state"]
    assert (state["availability"], state["omissions"]) == (
        "partial",
        ["reference_unresolved:/config/pipeline_ref"],
    )
    world.artifacts.unknown = True
    state = world.json(f"{TRANSFORMS}/{geometry['id']}")["state"]
    assert (state["availability"], state["omissions"]) == ("partial", ["current_authority_unknown"])


def test_unknown_artifact_authority_refuses_a_create_with_503(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    world.artifacts.unknown = True
    response, _, _, _ = world.command(REGISTRY_POST, registry_body())
    assert (response.status_code, _body(response)["code"]) == (503, "current_authority_unknown")


def test_read_refusals(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    registry = world.created(REGISTRY_POST, registry_body())
    assert world.get(f"{REGISTRIES}/{registry['id']}?limit=1").status_code == 400
    assert world.get(f"{REGISTRIES}/{'x' * 257}").status_code in (400, 404)


def test_a_tenantless_grant_is_refused_by_the_owner(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    grant = replace(
        rules_grant("p", world.tenant, "s", world.mount.now(), SEMANTIC_RULES_PURPOSE),
        tenant_id=None,
    )
    for op in READS:
        try:
            world.owner.read(op, grant, "x", {}, world.mount.now())
        except CommandRefusal as refusal:
            assert (refusal.status, refusal.guard) == (403, "platform_scope_required")
        else:
            raise AssertionError(op)


def test_a_lost_create_answer_is_outcome_unknown_and_never_replayed_as_new(
    rule_routes: RulesRouteWorld,
) -> None:
    world = rule_routes
    world.rules.lose_next = True
    response, if_match, key, sent = world.command(REGISTRY_POST, registry_body())
    assert (response.status_code, _body(response)["code"]) == (503, "outcome_unknown")
    session, signed = world.sessions["author"]
    fingerprinted = command_fingerprint(
        principal_id=signed.principal_id,
        tenant_id=signed.tenant_id,
        realm="synthetic",
        method="POST",
        operation_id=REGISTRY_POST,
        path_parameters=(),
        if_match=if_match,
        input_body=read_body(json.dumps(sent).encode()).exact,
    )
    target = command_target(signed.tenant_id, REGISTRY_POST)
    lookup = session.lookup(
        {"target": target, "idempotency_key": key, "request_fingerprint": fingerprinted}
    )
    assert (lookup.status_code, _body(lookup)["state"]) == (200, "unknown")
    again = session.post(
        POSTS[REGISTRY_POST], sent, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert (again.status_code, _body(again)["code"]) == (503, "outcome_unknown")
    assert (
        len(world.rules.records("synthetic", "OperatorRegistryVersion", tenant_id=world.tenant))
        == 1
    )


def test_an_unchanged_key_returns_the_same_operation(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    response, if_match, key, sent = world.command(REGISTRY_POST, registry_body())
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    again = session.post(
        POSTS[REGISTRY_POST], copy.deepcopy(sent), HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert _body(again)["operation_id"] == _body(response)["operation_id"]
    assert (
        len(world.rules.records("synthetic", "OperatorRegistryVersion", tenant_id=world.tenant))
        == 1
    )


def test_a_changed_body_under_the_same_key_is_a_conflict(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    response, if_match, key, sent = world.command(REGISTRY_POST, registry_body())
    assert response.status_code == 202
    session, _ = world.sessions["author"]
    changed = copy.deepcopy(sent)
    changed["input"]["operators"] = changed["input"]["operators"][:1]
    again = session.post(
        POSTS[REGISTRY_POST], changed, HTTP_IDEMPOTENCY_KEY=key, HTTP_IF_MATCH=if_match
    )
    assert again.status_code == 409, again.content
