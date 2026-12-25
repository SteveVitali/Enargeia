"""SEM-C05 over direct HTTP (ADR-187, re-review MINOR-1): a create one record past the citation
depth bound is 422 ``citation_too_deep`` at its pointer, never 503 ``outcome_unknown``, and records
nothing; a read of the deepest record the bound allows is 200, never a 500."""

from __future__ import annotations

import json
from typing import Any

from engine.semantic_rules import MAX_CITATION_DEPTH, RULE_KIND
from tests.engine.workbench.semantic_rules.support import RULE_POST, RULES, RulesRouteWorld
from tests.engine.workbench.support import T0
from tests.support.deadlines import time_limit
from tests.support.semantic_rules import condition, read, unshared
from tests.support.source_catalog import REALM

FIELD = read("permit:/fields/status")


def _citing(ref: Any) -> dict[str, Any]:
    case = {
        "op": "case",
        "condition_rule_ref": dict(ref),
        "then": FIELD,
        "else": {"op": "abstain", "reason": "x"},
    }
    return condition({"op": "eq", "left": case, "right": FIELD})


def _chain_to_the_bound(world: RulesRouteWorld) -> Any:
    """Built in process (the owner's own registry, the author's tenant): the tail is exactly
    ``MAX_CITATION_DEPTH`` deep."""
    body = condition({"op": "is_known", "input": FIELD})
    tail = None
    for i in range(MAX_CITATION_DEPTH):
        tail = world.rules.create(
            REALM,
            RULE_KIND,
            unshared(body),
            tenant_id=world.tenant,
            actor="author",
            command_id=f"chain-{i}",
            operation_id="fixture",
            now=T0,
        )
        body = _citing(tail.ref)
    assert world.rules.citation_depth(REALM, tail) == MAX_CITATION_DEPTH
    return tail


def test_a_create_past_the_bound_is_422_and_a_read_at_the_bound_is_200(
    rule_routes: RulesRouteWorld,
) -> None:
    world = rule_routes
    with time_limit(30):
        tail = _chain_to_the_bound(world)
        response, _, _, _ = world.command(RULE_POST, _citing(tail.ref))
        assert response.status_code == 422, response.content
        problem = json.loads(response.content)
        assert problem["field_errors"] == [
            {
                "pointer": "/input/body/expression/left/condition_rule_ref",
                "code": "citation_too_deep",
            }
        ]
        assert b"outcome_unknown" not in response.content
        recorded = world.rules.records(REALM, RULE_KIND, tenant_id=world.tenant)
        assert len(recorded) == MAX_CITATION_DEPTH
        read_back = world.get(f"{RULES}/{tail.record_id}")
    assert read_back.status_code == 200, read_back.content
    state = json.loads(read_back.content)["state"]
    assert (state["availability"], state["omissions"]) == ("available", [])
