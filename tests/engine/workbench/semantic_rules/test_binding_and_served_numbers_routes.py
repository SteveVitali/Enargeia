"""SEM-C05 over direct HTTP (ADR-186): a transform whose operator binding no longer holds, and a
rule citing it, read ``unavailable`` with the reason named (E201 has no ``disabled``
availability); a create on a stale binding or citing a stale record is 422 with its pointer; a
number the read could only serve as another number, or longer than the bound, is 422 and nothing
is recorded; a served document re-hashes to its own digest and re-sending it round-trips; the
handle never feeds a key transform; the owner's commands are installed only with the owner."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import parse
from engine.semantic_rules import artifact_digest
from engine.workbench.semantic_rules import COMMANDS
from tests.engine.workbench.semantic_rules.support import (
    REGISTRY_POST,
    RULE_POST,
    RULES,
    TRANSFORM_POST,
    TRANSFORMS,
    RulesRouteWorld,
    artifact,
)
from tests.support.semantic_rules import (
    artifact_ref,
    condition,
    read,
    registry_body,
    transform_body,
)

IMPLEMENTATION = artifact_ref("ArtifactDescriptor", "implementation-normalize_text")
CONTRACT = artifact_ref("ArtifactDescriptor", "contract-normalize_text")


def _problem(response: Any) -> tuple[int, list[dict[str, str]]]:
    return response.status_code, json.loads(response.content).get("field_errors", [])


def _text_rule(transform: dict[str, Any]) -> dict[str, Any]:
    node = {
        "op": "normalize_text",
        "input": read("permit:/fields/name"),
        "transform_rule_ref": artifact(transform),
    }
    return condition({"op": "is_known", "input": node})


def test_a_withdrawn_binding_reads_unavailable_and_refuses_new_citers(
    rule_routes: RulesRouteWorld,
) -> None:
    world = rule_routes
    registry = world.created(REGISTRY_POST, registry_body("normalize_text"))
    transform = world.created(TRANSFORM_POST, transform_body("normalize_text"))
    rule = world.created(RULE_POST, _text_rule(transform))
    world.artifacts.unpin(world.tenant, IMPLEMENTATION)
    state = world.json(f"{TRANSFORMS}/{transform['id']}")["state"]
    assert (state["availability"], state["omissions"]) == (
        "unavailable",
        [f"cited_stale:{registry['id']}"],
    )
    state = world.json(f"{RULES}/{rule['id']}")["state"]
    assert (state["availability"], state["omissions"]) == (
        "unavailable",
        [f"cited_stale:{transform['id']}"],
    )
    response, _, _, _ = world.command(RULE_POST, _text_rule(transform))
    assert _problem(response) == (
        422,
        [{"pointer": "/input/body/expression/input/transform_rule_ref", "code": "cited_stale"}],
    )
    response, _, _, _ = world.command(TRANSFORM_POST, transform_body("normalize_text"))
    assert _problem(response) == (
        422,
        [{"pointer": "/input/operator_contract_ref", "code": "operator_registration_stale"}],
    )


def test_an_unreviewed_contract_refuses_a_new_transform(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    world.created(REGISTRY_POST, registry_body("normalize_text"))
    world.artifacts.pin(world.tenant, CONTRACT, "recorded")
    response, _, _, _ = world.command(TRANSFORM_POST, transform_body("normalize_text"))
    assert _problem(response) == (
        422,
        [{"pointer": "/input/operator_contract_ref", "code": "reference_not_reviewed"}],
    )


def _literal_rule() -> dict[str, Any]:
    right = {"op": "literal", "value": "__NUMBER__"}
    return condition({"op": "eq", "left": read("permit:/fields/amount"), "right": right})


@pytest.mark.parametrize(
    ("number", "code"),
    [
        pytest.param("9.31322574615478515625e-10", "number_not_servable", id="2^-30-exact"),
        pytest.param("1e4000", "number_too_long", id="1e4000"),
        pytest.param("1e64", "number_too_long", id="1e64"),
        pytest.param("1.5e300", "number_too_long", id="1.5e300-integral"),
    ],
)
def test_a_number_the_read_cannot_serve_as_itself_is_refused(
    rule_routes: RulesRouteWorld, number: str, code: str
) -> None:
    world = rule_routes
    response = world.raw_command(RULE_POST, _literal_rule(), number)
    assert _problem(response) == (
        422,
        [{"pointer": "/input/body/expression/right/value", "code": code}],
    )
    assert world.rules.records("synthetic", "SemanticRule", tenant_id=world.tenant) == ()


def test_the_short_form_of_2_to_the_minus_30_is_no_float(rule_routes: RulesRouteWorld) -> None:
    """Its shortest form names another decimal, which no float equals: the transport refuses it
    (F-056), so 2**-30 cannot be recorded in any written form."""
    response = rule_routes.raw_command(RULE_POST, _literal_rule(), "9.313225746154785e-10")
    assert response.status_code == 400


@pytest.mark.parametrize("number", ["0.5", "-0.0", "0.375", "123.25", "1e2", "1e22", "-7", "1e63"])
def test_a_served_document_rehashes_and_round_trips(
    rule_routes: RulesRouteWorld, number: str
) -> None:
    world = rule_routes
    response = world.raw_command(RULE_POST, _literal_rule(), number)
    assert response.status_code == 202, response.content
    target = json.loads(response.content)["target_ref"]
    served = world.get(f"{RULES}/{target['id']}")
    assert served.status_code == 200
    document = parse(served.content)["document"]  # the served bytes, read exactly
    assert artifact_digest(document) == document["artifact"]["digest"] == target["digest"]
    resent, _, _, _ = world.command(RULE_POST, json.loads(served.content)["document"])
    assert resent.status_code == 202, resent.content
    second = json.loads(resent.content)["target_ref"]
    stored = world.rules.record("synthetic", "SemanticRule", second["id"], tenant_id=world.tenant)
    original = world.rules.record("synthetic", "SemanticRule", target["id"], tenant_id=world.tenant)
    assert stored is not None and original is not None
    assert stored.document()["body"] == original.document()["body"]


def test_a_key_transform_never_composes_the_handle(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    world.created(REGISTRY_POST, registry_body("compose_key"))
    body = transform_body("compose_key")
    body["config"]["parameters"]["components"][0]["selector"] = "permit:$source_record"
    response, _, _, _ = world.command(TRANSFORM_POST, body)
    assert _problem(response) == (
        422,
        [
            {
                "pointer": "/input/config/parameters/components/0/selector",
                "code": "source_handle_derived",
            }
        ],
    )


def test_the_commands_are_installed_only_with_their_owner(rule_routes: RulesRouteWorld) -> None:
    """Handlers on the registry do not make an operation installed without its owner (review
    NIT-2: the ``Runtime.installed`` SEM-C05 guard)."""
    world = rule_routes
    assert all(world.mount.installed(op) for op in COMMANDS)
    world.mount.semantic_rules = None  # the handlers stay on the command registry
    assert not any(world.mount.installed(op) for op in COMMANDS)
