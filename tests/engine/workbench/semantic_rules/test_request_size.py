"""F-055 (D-SEM01B-8): the shared transport refuses request bodies over 16 KiB. A registry
version of the journey's five operators with the seven transform operators fits, as does every
realistic transform and rule; a registry binding all 23 operators of the closed vocabulary
(about 20 KB), a codebook of 200 entries (about 17 KB) and a condition near its node bound (about
39 KB) do not, and are refused by the transport before any handler runs (nothing is recorded).
The transport is not changed here (D-SEM02A-5 records the measurement)."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_rules import OPERATORS
from engine.workbench.settings import DATA_UPLOAD_MAX_MEMORY_SIZE
from tests.engine.workbench.semantic_rules.support import (
    REGISTRY_POST,
    RULE_POST,
    TRANSFORM_POST,
    RulesRouteWorld,
    context_body,
)
from tests.support.semantic_rules import (
    RULE_INDEXES,
    TRANSFORM_OPERATORS,
    condition,
    journey_instance,
    read,
    registry_body,
    transform_body,
)


def wire_size(world: RulesRouteWorld, body: Any) -> int:
    sent = {"context": context_body(world.tenant), "input": body}
    return len(json.dumps(sent, separators=(",", ":")).encode())


def _complete_registry() -> dict[str, Any]:
    present = {entry["op"] for entry in registry_body()["operators"]}
    return registry_body(*(op for op in OPERATORS if op not in present))


def test_realistic_registry_transform_and_rule_commands_fit(rule_routes: RulesRouteWorld) -> None:
    world = rule_routes
    registry = registry_body(*TRANSFORM_OPERATORS)
    sizes = {"registry": wire_size(world, registry)}
    sizes |= {op: wire_size(world, transform_body(op)) for op in TRANSFORM_OPERATORS}
    sizes |= {f"rule-{i}": wire_size(world, journey_instance(i)) for i in RULE_INDEXES}
    assert all(size < DATA_UPLOAD_MAX_MEMORY_SIZE for size in sizes.values()), sizes
    response, _, _, _ = world.command(REGISTRY_POST, registry)
    assert response.status_code == 202, response.content


def test_documents_over_the_transport_limit_are_refused_before_any_handler(
    rule_routes: RulesRouteWorld,
) -> None:
    world = rule_routes
    complete = _complete_registry()
    assert len(complete["operators"]) == len(OPERATORS) == 23
    codebook = transform_body("lookup_codebook")
    codebook["config"]["entries"] = [
        {
            "native_code": f"C{i:03d}",
            "target_code": f"code-{i:03d}",
            "relation": "equivalent_in_scope",
        }
        for i in range(200)
    ]
    wide = {
        "op": "all",
        "conditions": [{"op": "is_known", "input": read("permit:/fields/s")}] * 511,
    }
    for operation, body in (
        (REGISTRY_POST, complete),
        (TRANSFORM_POST, codebook),
        (RULE_POST, condition(wide)),
    ):
        assert wire_size(world, body) > DATA_UPLOAD_MAX_MEMORY_SIZE, operation
        response, _, _, _ = world.command(operation, body)
        assert response.status_code == 400, (operation, response.content)
    for kind in ("OperatorRegistryVersion", "TransformRule", "SemanticRule"):
        assert world.rules.records("synthetic", kind, tenant_id=world.tenant) == ()


def test_a_literal_that_is_not_a_binary_float_is_refused_by_the_transport(
    rule_routes: RulesRouteWorld,
) -> None:
    """ADR-029: the transport reads only numbers a float holds exactly (0.25 does, 0.7 does not)."""
    world = rule_routes

    def body(value: float) -> dict[str, Any]:
        literal = {"op": "literal", "value": value}
        return condition({"op": "eq", "left": read("permit:/fields/a"), "right": literal})

    response, _, _, _ = world.command(RULE_POST, body(0.7))
    assert (response.status_code, json.loads(response.content)["code"]) == (400, "invalid_request")
    response, _, _, _ = world.command(RULE_POST, body(0.25))
    assert response.status_code == 202, response.content
    target = json.loads(response.content)["target_ref"]
    served = world.json(f"/v1/engine/semantic/rules/{target['id']}")["document"]
    assert served["body"]["expression"]["right"]["value"] == 0.25
