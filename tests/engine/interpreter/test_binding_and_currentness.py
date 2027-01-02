"""AC4 at the engineered layer: what the pure runtime refuses before or while it evaluates.

A changed digest does not resolve (``absent``); a record whose cited artifacts or operator binding
no longer hold is ``stale``; unknown authority (the changed policy/control stand-in at this layer)
is ``unavailable``; an operator the evaluation's registry version does not bind, or a transform
whose contract that version does not bind, is ``invalid``; cancellation and the step budget stop
the walk with nothing produced. The mounted legs (head/fence, lost acknowledgement, idempotent
replay, wall-clock timeout) are the executor's: D-RES01A-3."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal
from tests.support.interpreter import (
    MODEL_REFS,
    InterpreterWorld,
    cell,
    entry,
    frame,
    interpreter_registry_body,
    interpreter_world,
    literal,
    read,
)
from tests.support.semantic_rules import TENANT, artifact_ref, rule_body


def _decimal(world: InterpreterWorld, grammar: dict[str, Any]) -> dict[str, Any]:
    return {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "abstain",
    }


def _refused(call: Any) -> RuntimeRefusal:
    with pytest.raises(RuntimeRefusal) as refused:
        call()
    return refused.value


def test_changed_digests_do_not_resolve(interpreter_world: InterpreterWorld) -> None:
    changed = interpreter_world.registry_ref | {"digest": "f" * 64}
    assert _refused(lambda: interpreter_world.interpreter(changed)).kind == "absent"
    grammar = interpreter_world.transform("parse_decimal") | {"digest": "e" * 64}
    interpreter = interpreter_world.interpreter()
    refusal = _refused(lambda: interpreter.bind(_decimal(interpreter_world, grammar)))
    assert (refusal.kind, refusal.code) == ("invalid", "reference_unresolved")  # rule owner's word
    other_version = interpreter_world.registry_ref | {"version": "2"}
    assert _refused(lambda: interpreter_world.interpreter(other_version)).kind == "absent"


def test_stale_records_are_refused_at_read(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    interpreter = interpreter_world.interpreter()
    interpreter.bind(_decimal(interpreter_world, grammar))
    interpreter_world.world.artifacts.unpin(TENANT, entry("parse_decimal")["contract_ref"])
    refusal = _refused(lambda: interpreter.bind(_decimal(interpreter_world, grammar)))
    assert (refusal.kind, refusal.code) == ("stale", "reference_not_current")
    implementation = artifact_ref("ArtifactDescriptor", "implementation-literal")
    interpreter_world.world.artifacts.unpin(TENANT, implementation)
    assert _refused(interpreter_world.interpreter).kind == "stale"


def test_unknown_authority_is_unavailable(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    interpreter = interpreter_world.interpreter()
    interpreter_world.world.artifacts.unknown = True
    assert _refused(interpreter_world.interpreter).kind == "unavailable"
    refusal = _refused(lambda: interpreter.bind(_decimal(interpreter_world, grammar)))
    assert refusal.kind == "unavailable"


def test_operators_must_be_bound_by_the_registry_version() -> None:
    world = interpreter_world("case")
    condition = world.condition({"op": "is_present", "input": read("/a")})
    case = {"op": "case", "condition_rule_ref": condition, "then": literal(1), "else": literal(2)}
    refusal = _refused(lambda: world.interpreter().bind(case))
    assert (refusal.kind, refusal.code) == ("invalid", "operator_not_bound")


def test_a_transform_binds_only_the_registry_versions_contract() -> None:
    world = interpreter_world()
    grammar = world.transform("parse_decimal")
    other = copy.deepcopy(interpreter_registry_body())
    replacement = artifact_ref("ArtifactDescriptor", "contract-parse_decimal-v2")
    world.world.artifacts.pin(TENANT, replacement)
    for operator in other["operators"]:
        if operator["op"] == "parse_decimal":
            operator["contract_ref"] = replacement
    second = world.world.create("OperatorRegistryVersion", other)
    interpreter = world.interpreter(dict(second.ref))
    refusal = _refused(lambda: interpreter.bind(_decimal(world, grammar)))
    assert (refusal.kind, refusal.code) == ("invalid", "transform_contract_not_bound")


def test_expressions_are_validated_and_bounded(interpreter_world: InterpreterWorld) -> None:
    interpreter = interpreter_world.interpreter()
    for expression, code in (
        ({"op": "read"}, "expression_schema_invalid"),
        ({"op": "eval", "code": "1"}, "expression_schema_invalid"),
        ({"op": "literal", "value": "\ud800"}, "expression_not_json"),
        ({"op": "read", "selector": "a:b:c"}, None),
    ):
        refusal = _refused(lambda e=expression: interpreter.bind(e))
        assert refusal.kind == "invalid"
        if code is not None:
            assert refusal.code == code
    deep: dict[str, Any] = read("/a")
    for _ in range(40):
        deep = {"op": "preserve_native", "input": deep}
    assert _refused(lambda: interpreter.bind(deep)).kind == "invalid"


def test_model_invocations_are_never_pure(interpreter_world: InterpreterWorld) -> None:
    node = {"op": "model_extract", "inputs": [read("/a")], "failure_behavior": "abstain"}
    node |= copy.deepcopy(MODEL_REFS)
    value = interpreter_world.value(node, {"/a": cell("present", "x")})
    assert (value["state"], value["reason"], value["owner"]) == (
        "abstained",
        "model_gateway_unavailable",
        "C202",
    )


def test_cancellation_and_budget_stop_with_nothing(interpreter_world: InterpreterWorld) -> None:
    expression: dict[str, Any] = read("/a")
    for _ in range(5):
        expression = {"op": "preserve_native", "input": expression}
    cells = {"/a": cell("present", "x")}
    # one run's budget spans its binding (6 nodes) and its evaluation (6 steps): ADR-196 §3
    interpreter_world.max_nodes = 11
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(expression)
    refusal = _refused(lambda: interpreter.evaluate(bound, frame(cells)))
    assert (refusal.kind, refusal.code) == ("exhausted", "step_budget_exhausted")
    interpreter_world.max_nodes = 12
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(expression)
    assert interpreter.evaluate(bound, frame(cells)).trace.steps == 6
    calls: list[int] = []

    def cancelled() -> bool:
        calls.append(1)
        return len(calls) > 9

    interpreter_world.cancelled = cancelled
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(expression)  # six steps, each asked first
    refusal = _refused(lambda: interpreter.evaluate(bound, frame(cells)))
    assert (refusal.kind, refusal.code) == ("cancelled", "evaluation_cancelled")


def test_reevaluation_is_deterministic(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    node = _decimal(interpreter_world, grammar)
    cells = {"/n": cell("present", "1.50")}
    first = interpreter_world.value(node, cells)
    assert all(interpreter_world.value(node, cells) == first for _ in range(3))


def test_a_rule_is_read_by_the_kind_of_its_body_and_only_while_current(
    interpreter_world: InterpreterWorld,
) -> None:
    """An executor asks for one kind of rule body; another kind under the same reference kind is
    refused, and so is a rule that is no longer current."""
    policy = {
        "kind": "null_policy",
        "missing_key": "abstain",
        "missing_value": "preserve_state",
        "null_equals_null": False,
    }
    recorded = interpreter_world.world.rule(rule_body(policy))
    source = interpreter_world.source()
    assert source.rule(recorded.ref, "null_policy", "/null")["body"] == policy
    refusal = _refused(lambda: source.rule(recorded.ref, "ambiguity_policy", "/null"))
    assert (refusal.kind, refusal.code) == ("invalid", "rule_kind_mismatch")
    unknown = dict(recorded.ref) | {"digest": "f" * 64}
    refusal = _refused(lambda: source.rule(unknown, "null_policy", "/null"))
    assert (refusal.kind, refusal.code) == ("absent", "reference_not_recorded")
