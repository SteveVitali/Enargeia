"""Bind-then-evaluate is enforced: a ``BoundExpression`` is sealed by identity to the interpreter
(and so the registry version) that bound it, everything it rests on is judged again at each
evaluation, and one interpreter is one run whose step budget spans every call (ADR-196 §1, §3)."""

from __future__ import annotations

import copy
import pickle
from typing import Any

import pytest

from engine.interpreter import BoundExpression, Interpreter, RuntimeRefusal, StepBudget
from tests.support.interpreter import (
    KEY_NAMESPACE_REF,
    InterpreterWorld,
    cell,
    compose_key,
    entry,
    frame,
    interpreter_registry_body,
    literal,
    read,
)
from tests.support.semantic_rules import TENANT, artifact_ref


def _decimal(grammar: dict[str, Any]) -> dict[str, Any]:
    return {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "abstain",
    }


def _refusal(call: Any) -> RuntimeRefusal:
    with pytest.raises(RuntimeRefusal) as refused:
        call()
    return refused.value


CELLS = {"/n": cell("present", "12.5")}


def test_a_binding_runs_only_under_the_interpreter_that_bound_it(
    interpreter_world: InterpreterWorld,
) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    first = interpreter_world.interpreter()
    bound = first.bind(_decimal(grammar))
    other = dict(
        interpreter_world.world.create(
            "OperatorRegistryVersion", interpreter_registry_body("parse_decimal")
        ).ref
    )
    second = interpreter_world.interpreter(other)
    assert _refusal(lambda: second.bind(_decimal(grammar))).code == "operator_not_bound"
    refusal = _refusal(lambda: second.evaluate(bound, frame(CELLS)))
    assert (refusal.kind, refusal.code) == ("invalid", "expression_not_bound_here")
    same_registry = interpreter_world.interpreter()  # another run of the same registry version
    refusal = _refusal(lambda: same_registry.evaluate(bound, frame(CELLS)))
    assert (refusal.kind, refusal.code) == ("invalid", "expression_not_bound_here")
    assert first.evaluate(bound, frame(CELLS)).result.state == "present"


def test_a_binding_cannot_be_made_copied_pickled_or_changed(
    interpreter_world: InterpreterWorld,
) -> None:
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(literal("x"))
    with pytest.raises(TypeError):
        BoundExpression(literal("x"), "", {})
    for forge in (copy.copy, copy.deepcopy, pickle.dumps):
        with pytest.raises(TypeError):
            forge(bound)
    with pytest.raises(TypeError):
        bound._root = bound._root  # type: ignore[misc]
    with pytest.raises(TypeError):

        class Forged(BoundExpression):  # type: ignore[misc]
            pass

    with pytest.raises(TypeError):

        class Lenient(Interpreter):  # type: ignore[misc]
            pass

    for forge in (copy.copy, copy.deepcopy, pickle.dumps):
        with pytest.raises(TypeError):
            forge(interpreter)
    hand_made = object.__new__(BoundExpression)
    refusal = _refusal(lambda: interpreter.evaluate(hand_made, frame({})))
    assert refusal.code == "expression_not_bound_here"
    assert interpreter.evaluate(bound, frame({})).result.state == "present"


def test_a_condition_binding_is_not_a_value_binding(interpreter_world: InterpreterWorld) -> None:
    rule = interpreter_world.condition({"op": "is_present", "input": read("/a")})
    interpreter = interpreter_world.interpreter()
    condition = interpreter.bind_condition(rule, "/rule")
    value = interpreter.bind(literal("x"))
    assert _refusal(lambda: interpreter.evaluate(condition, frame({}))).code == (
        "bound_kind_mismatch"
    )
    assert _refusal(lambda: interpreter.holds(value, frame({}))).code == "bound_kind_mismatch"
    assert interpreter.holds(condition, frame({"/a": cell("present", "v")}))[0] == "true"


def test_authority_is_judged_again_at_every_evaluation(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal")
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(_decimal(grammar))
    interpreter_world.world.artifacts.unknown = True
    refusal = _refusal(lambda: interpreter.evaluate(bound, frame(CELLS)))
    assert refusal.kind == "unavailable"
    interpreter_world.world.artifacts.unknown = False
    assert interpreter.evaluate(bound, frame(CELLS)).result.state == "present"
    interpreter_world.world.artifacts.unpin(TENANT, entry("parse_decimal")["contract_ref"])
    fresh = _refusal(lambda: interpreter.bind(_decimal(grammar)))
    later = _refusal(lambda: interpreter.evaluate(bound, frame(CELLS)))
    assert fresh.kind == later.kind == "stale"


def test_a_stale_cited_condition_rule_stops_a_bound_case(
    interpreter_world: InterpreterWorld,
) -> None:
    rule = interpreter_world.condition(
        {"op": "eq", "left": compose_key(read("/a")), "right": literal("x")}
    )
    interpreter = interpreter_world.interpreter()
    node = {"op": "case", "condition_rule_ref": rule, "then": literal(1), "else": literal(2)}
    bound = interpreter.bind(node)
    edge = interpreter.bind_condition(rule, "/rule")
    cells = {"/a": cell("present", "v")}
    assert interpreter.evaluate(bound, frame(cells)).result.state == "abstained"
    interpreter_world.world.artifacts.unpin(TENANT, KEY_NAMESPACE_REF)
    assert _refusal(lambda: interpreter.evaluate(bound, frame(cells))).kind == "stale"
    assert _refusal(lambda: interpreter.holds(edge, frame(cells))).kind == "stale"


def test_an_interpreter_whose_registry_went_stale_binds_and_runs_nothing(
    interpreter_world: InterpreterWorld,
) -> None:
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(literal("x"))
    implementation = artifact_ref("ArtifactDescriptor", "implementation-literal")
    interpreter_world.world.artifacts.unpin(TENANT, implementation)
    assert _refusal(lambda: interpreter_world.interpreter()).kind == "stale"
    assert _refusal(lambda: interpreter.bind(literal("y"))).kind == "stale"
    assert _refusal(lambda: interpreter.evaluate(bound, frame({}))).kind == "stale"


def test_expression_citations_are_judged_again(interpreter_world: InterpreterWorld) -> None:
    interpreter = interpreter_world.interpreter()
    node = compose_key(read("/a"))
    bound = interpreter.bind(node)
    cells = {"/a": cell("present", "v")}
    assert interpreter.evaluate(bound, frame(cells)).result.state == "present"
    interpreter_world.world.artifacts.unpin(TENANT, KEY_NAMESPACE_REF)
    fresh = _refusal(lambda: interpreter_world.interpreter().bind(node))
    later = _refusal(lambda: interpreter.evaluate(bound, frame(cells)))
    assert (later.kind, later.code) == (fresh.kind, fresh.code)


def test_one_budget_spans_every_call_of_a_run(interpreter_world: InterpreterWorld) -> None:
    interpreter = Interpreter(
        interpreter_world.source(),
        interpreter_world.registry_ref,
        interpreter_world.pinned,
        StepBudget(4, 1),
    )
    bound = interpreter.bind(read("/a"))  # one step
    cells = {"/a": cell("present", "v")}
    for _ in range(3):
        assert interpreter.evaluate(bound, frame(cells)).trace.steps == 1
    assert interpreter.steps == 4
    refusal = _refusal(lambda: interpreter.evaluate(bound, frame(cells)))
    assert (refusal.kind, refusal.code) == ("exhausted", "step_budget_exhausted")
    rule = interpreter_world.condition({"op": "is_present", "input": read("/a")})
    held = Interpreter(
        interpreter_world.source(),
        interpreter_world.registry_ref,
        interpreter_world.pinned,
        StepBudget(5, 1),
    )
    condition = held.bind_condition(rule, "/rule")  # two steps
    # two more, and one for re-judging the condition rule (ADR-198 §1; the registry is uncharged)
    assert held.holds(condition, frame(cells))[0] == "true"
    assert held.steps == 5
    assert _refusal(lambda: held.holds(condition, frame(cells))).kind == "exhausted"


def test_an_interpreter_s_run_state_is_not_assignable(interpreter_world: InterpreterWorld) -> None:
    # re-review NIT-4: like a binding, the interpreter refuses assignment through attributes
    interpreter = interpreter_world.interpreter()
    for name in ("_meter", "_issued", "_operators", "_rules", "_budget", "_registry_ref", "x"):
        with pytest.raises(TypeError):
            setattr(interpreter, name, None)
    with pytest.raises(TypeError):
        del interpreter._meter
    assert interpreter.evaluate(interpreter.bind(literal("x")), frame({})).result.state == "present"


def test_a_run_s_spent_steps_cannot_be_reset(interpreter_world: InterpreterWorld) -> None:
    # re-review round 2 NIT-6: the meter itself refuses assignment, so no caller resets the budget
    interpreter = interpreter_world.interpreter()
    interpreter.bind(literal("x"))
    spent = interpreter.steps
    assert spent > 0
    meter = interpreter._meter
    for name in ("spent", "_spent", "x"):
        with pytest.raises((TypeError, AttributeError)):
            setattr(meter, name, 0)
    with pytest.raises((TypeError, AttributeError)):
        del meter._spent
    for copier in (copy.copy, copy.deepcopy, pickle.dumps):
        with pytest.raises(TypeError):
            copier(meter)
    assert interpreter.steps == spent
