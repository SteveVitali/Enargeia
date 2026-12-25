"""Binding is bounded: it counts against the run's step budget and asks for cancellation, binds each
distinct condition rule once (shared sub-rules cost their size, not their citation fan-out), and
refuses nesting across citations beyond ``MAX_COMPOSED_DEPTH`` nodes or ``MAX_CITATION_DEPTH``
citations with a typed ``exhausted`` refusal, never an interpreter stack overflow (ADR-196 §2).

Each test reproduces a runaway fault (a shared rule expanded once per citation, unbounded
recursion), so each runs in a memory- and time-bounded child (``tests.support.bounded_process``):
against code with the fault it fails in bounded time and memory instead of exhausting the host."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from engine.interpreter import Interpreter, RuntimeRefusal, StepBudget
from engine.interpreter.vocabulary import MAX_COMPOSED_DEPTH
from engine.semantic_rules import MAX_CITATION_DEPTH, MAX_EXPRESSION_DEPTH
from tests.support.bounded_process import bounded
from tests.support.interpreter import InterpreterWorld, cell, frame, literal, read
from tests.support.semantic_rules import artifact_ref

RUNAWAY = bounded(seconds=120, max_rss_mib=1024)
FAN = 200  # eq(case(R, lit, lit), lit) is 5 nodes: 200 of them under one ``any`` stay below 1024


def _fan_chain(world: InterpreterWorld, levels: int) -> dict[str, Any]:
    rule = world.condition({"op": "is_present", "input": read("/a")})
    for _ in range(levels):
        case = {
            "op": "case",
            "condition_rule_ref": rule,
            "then": literal("x"),
            "else": literal("y"),
        }
        rule = world.condition(
            {"op": "any", "conditions": [{"op": "eq", "left": case, "right": literal("x")}] * FAN}
        )
    return rule


def _top(rule: Mapping[str, Any]) -> dict[str, Any]:
    return {"op": "case", "condition_rule_ref": rule, "then": literal(1), "else": literal(2)}


def _refused(call: Any, *args: Any) -> RuntimeRefusal:
    with pytest.raises(RuntimeRefusal) as refused:
        call(*args)
    return refused.value


class CountingSource:
    """The recorded rules, counting condition reads."""

    def __init__(self, world: InterpreterWorld) -> None:
        self._inner = world.source()
        self.reads = 0

    def transform(self, ref: Mapping[str, Any], operator: str, pointer: str) -> Any:
        return self._inner.transform(ref, operator, pointer)

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Any:
        self.reads += 1
        return self._inner.condition(ref, pointer)

    def registry(self, ref: Mapping[str, Any], pointer: str) -> Any:
        return self._inner.registry(ref, pointer)

    def judge(self, citations: Sequence[Any]) -> None:
        self._inner.judge(citations)


def _interpreter(
    world: InterpreterWorld, source: Any, max_nodes: int, cancelled: Any = None
) -> Interpreter:
    budget = StepBudget(max_nodes, 8, cancelled or (lambda: False))
    return Interpreter(source, world.registry_ref, world.pinned, budget)


@RUNAWAY
def test_shared_rules_are_bound_once_and_binding_is_budgeted(
    interpreter_world: InterpreterWorld,
) -> None:
    rule = _fan_chain(interpreter_world, 3)  # 200**3 citations if re-bound per citation
    source = CountingSource(interpreter_world)
    interpreter = _interpreter(interpreter_world, source, 10_000)
    bound = interpreter.bind(_top(rule))
    assert source.reads == 4  # each distinct rule once
    assert interpreter.steps < 4 * 1024  # its size, not its fan-out
    # evaluation still expands every citation: the same run budget stops it, typed
    refusal = _refused(interpreter.evaluate, bound, frame({"/a": cell("present", "v")}))
    assert (refusal.kind, refusal.code) == ("exhausted", "step_budget_exhausted")
    small = _interpreter(interpreter_world, CountingSource(interpreter_world), 1000)
    refusal = _refused(small.bind, _top(rule))
    assert (refusal.kind, refusal.code) == ("exhausted", "step_budget_exhausted")


@RUNAWAY
def test_binding_asks_for_cancellation_first(interpreter_world: InterpreterWorld) -> None:
    rule = _fan_chain(interpreter_world, 2)
    source = CountingSource(interpreter_world)
    interpreter = _interpreter(interpreter_world, source, 10_000, cancelled=lambda: True)
    refusal = _refused(interpreter.bind, _top(rule))
    assert (refusal.kind, refusal.code) == ("cancelled", "evaluation_cancelled")
    assert source.reads == 0


def _not_chain(world: InterpreterWorld, rules: int, nots: int) -> dict[str, Any]:
    def deep(inner: dict[str, Any]) -> dict[str, Any]:
        node = inner
        for _ in range(nots):
            node = {"op": "not", "condition": node}
        return node

    rule = world.condition(deep({"op": "is_present", "input": read("/a")}))
    for _ in range(rules - 1):
        case = {
            "op": "case",
            "condition_rule_ref": rule,
            "then": literal("x"),
            "else": literal("y"),
        }
        rule = world.condition(deep({"op": "eq", "left": case, "right": literal("x")}))
    return rule


@RUNAWAY
def test_deep_compositions_are_refused_typed_never_a_stack_overflow(
    interpreter_world: InterpreterWorld,
) -> None:
    rule = _not_chain(interpreter_world, MAX_CITATION_DEPTH - 1, MAX_EXPRESSION_DEPTH - 4)
    top: dict[str, Any] = _top(rule)
    for _ in range(25):
        top = {"op": "preserve_native", "input": top}
    refusal = _refused(interpreter_world.interpreter().bind, top)
    assert (refusal.kind, refusal.code) == ("exhausted", "nesting_depth_exhausted")


def _composition(world: InterpreterWorld, depth: int) -> dict[str, Any]:
    """A ``case`` whose composed depth is exactly ``depth`` nodes: the top ``case``, then a chain
    of condition rules, each ``not``-wrapped within the rule owner's own expression cap (a base
    rule is ``is_present(read)``, every other ``eq(case(previous), literal)``)."""
    remaining = depth - 1
    rule: dict[str, Any] | None = None
    while remaining > 0:
        nots = min(remaining - 2, MAX_EXPRESSION_DEPTH - 4)
        if remaining - (2 + nots) == 1:
            nots -= 1  # never leave one node: every rule spans at least two
        if rule is None:
            node: dict[str, Any] = {"op": "is_present", "input": read("/a")}
        else:
            node = {"op": "eq", "left": _top(rule), "right": literal(1)}
        for _ in range(nots):
            node = {"op": "not", "condition": node}
        rule = world.condition(node)
        remaining -= 2 + nots
    assert rule is not None and remaining == 0
    return _top(rule)


def _within_stack(call: Any, spare: int) -> Any:
    """``call()`` with only ``spare`` frames left below the interpreter's recursion limit."""

    def nested(level: int) -> Any:
        return call() if level == 0 else nested(level - 1)

    used = len(_frames())
    return nested(max(0, sys.getrecursionlimit() - used - spare))


def _frames() -> list[Any]:
    frames, here = [], sys._getframe()
    while here is not None:
        frames.append(here)
        here = here.f_back  # type: ignore[assignment]
    return frames


@RUNAWAY
def test_the_deepest_admitted_composition_fits_the_interpreter_stack(
    interpreter_world: InterpreterWorld,
) -> None:
    top = _composition(interpreter_world, MAX_COMPOSED_DEPTH)
    interpreter = interpreter_world.interpreter()

    def run() -> str:
        bound = interpreter.bind(top)
        return interpreter.evaluate(bound, frame({"/a": cell("present", "v")})).result.state

    assert _within_stack(run, 4 * MAX_COMPOSED_DEPTH) in ("present", "abstained")
    deeper = _composition(interpreter_world, MAX_COMPOSED_DEPTH + 1)
    refusal = _refused(interpreter_world.interpreter().bind, deeper)
    assert (refusal.kind, refusal.code) == ("exhausted", "nesting_depth_exhausted")


class ChainSource(CountingSource):
    """The recorded rules plus a synthetic citation chain longer than the rule owner records:
    ``rule-N`` cites ``rule-(N-1)``; ``rule-0`` is a presence test."""

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Any:
        number = int(str(ref["id"]).removeprefix("chain-rule-"))
        if number == 0:
            expression: dict[str, Any] = {"op": "is_present", "input": read("/a")}
        else:
            case = _top(_chain_ref(number - 1))
            expression = {"op": "eq", "left": case, "right": literal(1)}
        return {"body": {"kind": "condition", "expression": expression}}


def _chain_ref(number: int) -> dict[str, Any]:
    return dict(artifact_ref("SemanticRule", f"chain-rule-{number}"))


@RUNAWAY
def test_citation_chains_beyond_the_cap_are_refused(interpreter_world: InterpreterWorld) -> None:
    source = ChainSource(interpreter_world)
    interpreter = _interpreter(interpreter_world, source, 10_000)
    interpreter.bind_condition(_chain_ref(MAX_CITATION_DEPTH - 1), "/rule")  # 32 rules: admitted
    refusal = _refused(interpreter.bind_condition, _chain_ref(MAX_CITATION_DEPTH), "/rule")
    assert (refusal.kind, refusal.code) == ("exhausted", "citation_depth_exhausted")
