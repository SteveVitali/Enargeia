"""Every evaluation replays what its binding rests on in exactly bind's order, through one shared
currentness walk, and pays for it from the run's budget: a fresh bind and a later evaluation of the
same state give the same refusal, each distinct record is judged once per call however many
records cite it, and each judged record and citation is one step (ADR-198 §1, §2)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal
from tests.support.interpreter import (
    KEY_NAMESPACE_REF,
    REALM,
    InterpreterWorld,
    cell,
    compose_key,
    frame,
    literal,
    read,
)
from tests.support.semantic_rules import TENANT, UNIT_EVIDENCE

CELLS = {"/a": cell("present", "v")}


def _refusal(call: Any) -> RuntimeRefusal:
    with pytest.raises(RuntimeRefusal) as refused:
        call()
    return refused.value


def _case(rule: dict[str, Any], then: dict[str, Any], otherwise: dict[str, Any]) -> dict[str, Any]:
    return {"op": "case", "condition_rule_ref": rule, "then": then, "else": otherwise}


def test_an_evaluation_gives_the_refusal_a_fresh_bind_gives(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review MINOR-6: the expression's own citations come before its cited rules at bind, so
    # with the key namespace unpinned a fresh bind is ``invalid reference_unresolved`` (the
    # citation), never ``stale`` (the rule judged first)
    rule = interpreter_world.condition(
        {"op": "eq", "left": compose_key(read("/a")), "right": literal("x")}
    )
    node = _case(rule, compose_key(read("/a")), literal("y"))
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(node)
    assert interpreter.evaluate(bound, frame(CELLS)).result.state in ("present", "abstained")
    interpreter_world.world.artifacts.unpin(TENANT, KEY_NAMESPACE_REF)
    fresh = _refusal(lambda: interpreter_world.interpreter().bind(node))
    later = _refusal(lambda: interpreter.evaluate(bound, frame(CELLS)))
    assert (fresh.kind, fresh.code) == ("invalid", "reference_unresolved")
    assert (later.kind, later.code, later.pointer) == (fresh.kind, fresh.code, fresh.pointer)


def test_a_transform_gone_stale_alone_stops_its_binding(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review MINOR-3 (a): only the unit transform's cited conversion evidence is unpinned, so
    # the registry version and the expression's citations still hold and only the transform's
    # own re-judge can refuse
    node = {
        "op": "convert_unit",
        "input": read("/n"),
        "conversion_rule_ref": interpreter_world.transform("convert_unit"),
        "source_unit": "ft",
        "target_unit": "m",
        "basis": "international foot",
    }
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(node)
    cells = {"/n": cell("present", "10")}
    assert interpreter.evaluate(bound, frame(cells)).result.state == "abstained"
    interpreter_world.world.artifacts.unpin(TENANT, UNIT_EVIDENCE)
    interpreter_world.interpreter()  # the registry version is still current
    fresh = _refusal(lambda: interpreter_world.interpreter().bind(node))
    later = _refusal(lambda: interpreter.evaluate(bound, frame(cells)))
    assert (fresh.kind, fresh.code) == ("stale", "reference_not_current")
    assert (later.kind, later.code, later.pointer) == (fresh.kind, fresh.code, fresh.pointer)


WIDTH = 6


def _lattice(world: InterpreterWorld) -> dict[str, Any]:
    """A top condition rule citing ``WIDTH`` distinct rules that all cite one shared rule (the
    shared rule cites the key namespace and epoch artifacts)."""
    shared = world.condition({"op": "eq", "left": compose_key(read("/a")), "right": literal("x")})
    middles = [
        world.condition(
            {
                "op": "eq",
                "left": _case(shared, literal(f"t{i}"), literal(f"f{i}")),
                "right": literal(f"t{i}"),
            }
        )
        for i in range(WIDTH)
    ]
    conditions = [
        {"op": "eq", "left": _case(m, literal("t"), literal("f")), "right": literal("t")}
        for m in middles
    ]
    return world.condition({"op": "any", "conditions": conditions})


def test_a_re_judge_walks_each_record_once_and_is_charged(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review MINOR-1: before, every cited rule was judged with its own walk, so the shared
    # rule was judged once per citer (WIDTH + 2 times per evaluation) and none of it was charged
    top = _lattice(interpreter_world)
    interpreter = interpreter_world.interpreter()
    bound = interpreter.bind(_case(top, literal(1), literal(2)))
    asked = interpreter_world.world.artifacts.asked
    namespace = ("namespace_ref", str(KEY_NAMESPACE_REF["id"]))
    for _ in range(2):
        asked.clear()
        before = interpreter.steps
        evaluated = interpreter.evaluate(bound, frame(CELLS))
        assert asked.count(namespace) == 1
        # one step per record the replay judged (the top rule, the middles and the shared rule;
        # the run's registry version is not charged) and per expression citation (one)
        judged = 1 + WIDTH + 1
        assert interpreter.steps - before == evaluated.trace.steps + judged + 1


def test_a_condition_binding_replays_and_pays_the_same_way(
    interpreter_world: InterpreterWorld,
) -> None:
    top = _lattice(interpreter_world)
    interpreter = interpreter_world.interpreter()
    edge = interpreter.bind_condition(top, "/rule")
    before = interpreter.steps
    interpreter.holds(edge, frame(CELLS))
    spent = interpreter.steps - before
    asked = interpreter_world.world.artifacts.asked
    asked.clear()
    before = interpreter.steps
    interpreter.holds(edge, frame(CELLS))
    assert interpreter.steps - before == spent
    assert asked.count(("namespace_ref", str(KEY_NAMESPACE_REF["id"]))) == 1
    interpreter_world.world.artifacts.unpin(TENANT, KEY_NAMESPACE_REF)
    fresh = _refusal(lambda: interpreter_world.interpreter().bind_condition(top, "/rule"))
    later = _refusal(lambda: interpreter.holds(edge, frame(CELLS)))
    assert (later.kind, later.code, later.pointer) == (fresh.kind, fresh.code, fresh.pointer)
    assert later.kind == "stale"


def test_a_re_judge_past_the_budget_is_refused_typed(interpreter_world: InterpreterWorld) -> None:
    top = _lattice(interpreter_world)
    expression = _case(top, literal(1), literal(2))
    interpreter = interpreter_world.interpreter()
    interpreter.bind(expression)
    bound_steps = interpreter.steps
    interpreter_world.max_nodes = bound_steps + 3  # binds, then cannot pay for its re-judge
    tight = interpreter_world.interpreter()
    tight_bound = tight.bind(expression)
    refusal = _refusal(lambda: tight.evaluate(tight_bound, frame(CELLS)))
    assert (refusal.kind, refusal.code) == ("exhausted", "step_budget_exhausted")
    assert tight.steps > bound_steps + 3


def test_a_currentness_walk_a_judgment_raised_in_is_spent(
    interpreter_world: InterpreterWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    # re-review round 2 NIT-3: a judgment that raises leaves its records half-judged, so the walk
    # answers nothing more (before, it answered the half-judged rule as current)
    rules = interpreter_world.world.rules
    rule = interpreter_world.condition(
        {"op": "eq", "left": compose_key(read("/a")), "right": literal("x")}
    )
    recorded = rules.resolve(REALM, rule, tenant_id=TENANT)
    assert recorded is not None
    walk = rules.currentness_walk(REALM, tenant_id=TENANT)

    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("a citation could not be resolved")

    monkeypatch.setattr(rules, "resolve", broken)  # the rule's key-namespace citation
    with pytest.raises(RuntimeError):
        walk.currentness(recorded)
    monkeypatch.undo()
    assert walk.spent
    with pytest.raises(ValueError, match="spent"):
        walk.currentness(recorded)
    fresh = rules.currentness_walk(REALM, tenant_id=TENANT)
    answer = fresh.currentness(recorded)
    assert not fresh.spent and (answer.omissions, answer.unknown) == ((), False)
