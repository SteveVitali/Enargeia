"""Hostile caller structures and host state never escape as untyped errors: a cyclic or over-deep
expression, rule reference, registry reference, condition parameter body, admitted cell or
compiled program is refused typed before anything copies it (never a ``RecursionError``); a
representable local time at year 1 or 9999 has its offset in any zone (never an
``OverflowError``); and the thread's ambient decimal context never changes a parsed value or its
rounding diagnostic, nor makes a parse raise (ADR-198 §4, §5)."""

from __future__ import annotations

import decimal
from datetime import datetime
from typing import Any

import pytest

from engine.interpreter import (
    AdmittedRecord,
    ExecutionFrame,
    Interpreter,
    RuntimeRefusal,
    StepBudget,
    admitted_record,
    decode_condition_parameters,
    execution_frame,
    parse_date,
    parse_decimal,
    zone_rules,
)
from engine.interpreter import frame as frame_module
from engine.interpreter.frame import MAX_TREE_NODES, require_tree
from tests.support.bounded_process import bounded
from tests.support.interpreter import (
    TZDB,
    ZONE,
    InterpreterWorld,
    cell,
    edge_fold_tzif,
    fixed_tzif,
    fixture_tzif,
    journey_program,
    logical_ref,
    program_frames,
    read,
    run_journey_program,
)
from tests.support.semantic_rules import config

DEEP = 1000  # far past the validator's 128 containers and the interpreter's recursion limit
# a walk that expands a shared structure path by path never ends: the child's bounds stop it
RUNAWAY = bounded(seconds=60, max_rss_mib=1024)


def _refusal(call: Any, *args: Any) -> RuntimeRefusal:
    with pytest.raises(RuntimeRefusal) as refused:
        call(*args)
    return refused.value


def _deep_expression() -> dict[str, Any]:
    node: dict[str, Any] = read("/a")
    for _ in range(DEEP):
        node = {"op": "preserve_native", "input": node}
    return node


def _cyclic_expression() -> dict[str, Any]:
    node: dict[str, Any] = {"op": "preserve_native"}
    node["input"] = node
    return node


@pytest.mark.parametrize("make", [_deep_expression, _cyclic_expression])
def test_a_hostile_expression_is_refused_before_validation(
    interpreter_world: InterpreterWorld, make: Any
) -> None:
    refusal = _refusal(interpreter_world.interpreter().bind, make())
    assert (refusal.kind, refusal.code) == ("invalid", "expression_not_json")


def test_hostile_references_are_refused_typed(interpreter_world: InterpreterWorld) -> None:
    rule = interpreter_world.condition({"op": "is_present", "input": read("/a")})
    looped = dict(rule)
    looped["self"] = looped
    refusal = _refusal(interpreter_world.interpreter().bind_condition, looped, "/rule")
    assert (refusal.kind, refusal.code) == ("invalid", "expression_not_json")
    registry = dict(interpreter_world.registry_ref)
    registry["self"] = registry
    budget = StepBudget(64, 8)
    refusal = _refusal(
        Interpreter, interpreter_world.source(), registry, interpreter_world.pinned, budget
    )
    assert (refusal.kind, refusal.code) == ("invalid", "reference_not_json")


def _deep_list() -> list[Any]:
    value: list[Any] = []
    for _ in range(DEEP):
        value = [value]
    return value


def _parameters(expression: dict[str, Any]) -> dict[str, Any]:
    return {
        "expression": expression,
        "unknown_behavior": "abstain",
        "error_behavior": "abstain",
        "comparison_collation": "typed_exact",
        "max_depth": 4,
    }


def test_hostile_condition_parameters_are_refused_typed() -> None:
    looped: dict[str, Any] = {"kind": "literal"}
    looped["value"] = looped
    deep = {"kind": "literal", "value": {"kind": "literal", "literal": _deep_list()}}
    nested: dict[str, Any] = {"op": "not", "input": {"op": "not"}}
    nested["input"]["input"] = nested
    for left in (looped, deep):
        expression = {"op": "eq", "left": left, "right": left}
        refusal = _refusal(decode_condition_parameters, _parameters(expression))
        assert (refusal.kind, refusal.code) == ("invalid", "condition_parameters_invalid")
    refusal = _refusal(decode_condition_parameters, _parameters(nested))
    assert (refusal.kind, refusal.code) == ("invalid", "condition_parameters_invalid")


def test_hostile_admitted_records_are_refused_typed() -> None:
    looped = cell("present", "x")
    looped["loop"] = looped
    refusal = _refusal(admitted_record, logical_ref("O1"), {"/a": looped})
    assert (refusal.kind, refusal.code) == ("invalid", "native_cell_invalid")
    ref = logical_ref("O1")
    ref["loop"] = ref
    refusal = _refusal(admitted_record, ref, {"/a": cell("present", "x")})
    assert (refusal.kind, refusal.code) == ("invalid", "input_ref_invalid")
    deep = cell("present", "x") | {"precision": _deep_list()}
    refusal = _refusal(admitted_record, logical_ref("O1"), {"/a": deep})
    assert (refusal.kind, refusal.code) == ("invalid", "native_cell_invalid")
    schema = logical_ref("S1", "schema")
    schema["loop"] = schema
    with pytest.raises(RuntimeRefusal) as refused:
        admitted_record(logical_ref("O1"), {}, schema_ref=schema)
    assert (refused.value.kind, refused.value.code) == ("invalid", "schema_ref_invalid")
    record = admitted_record(logical_ref("O1"), {"/a": cell("present", "x")})
    subject: dict[str, Any] = {"observation_id": "O1"}
    subject["loop"] = subject
    with pytest.raises(RuntimeRefusal) as refused:
        execution_frame({"obs": record}, default_alias="obs", subject=subject)
    assert (refused.value.kind, refused.value.code) == ("invalid", "subject_binding_invalid")


def test_a_hostile_compiled_program_is_refused_typed(interpreter_world: InterpreterWorld) -> None:
    program = journey_program(interpreter_world)
    program["loop"] = program
    refusal = _refusal(run_journey_program, interpreter_world, program, program_frames("O1"))
    assert (refusal.kind, refusal.code) == ("invalid", "program_not_json")
    named = dict(journey_program(interpreter_world)["artifact"])
    named["loop"] = named
    refusal = _refusal(
        lambda: run_journey_program(
            interpreter_world, journey_program(interpreter_world), {}, program_ref=named
        )
    )
    assert (refusal.kind, refusal.code, refusal.pointer) == (
        "invalid",
        "program_not_json",
        "/program_ref",
    )
    deep = journey_program(interpreter_world) | {"extra": _deep_list()}
    refusal = _refusal(run_journey_program, interpreter_world, deep, program_frames("O1"))
    assert (refusal.kind, refusal.code) == ("invalid", "program_not_json")


def test_the_structure_bound_is_the_validators() -> None:
    # the pre-check refuses only what the one validator would: 128 containers deep is still JSON
    value: list[Any] = []
    for _ in range(126):
        value = [value]
    require_tree({"a": value}, "too_deep", "/at")  # a mapping and 127 lists: 128 containers
    refusal = _refusal(require_tree, {"a": [value]}, "too_deep", "/at")  # 129 containers
    assert (refusal.kind, refusal.code, refusal.pointer) == ("invalid", "too_deep", "/at")
    shared: list[Any] = ["x"]
    require_tree({"a": shared, "b": shared}, "too_deep", "/at")  # shared, acyclic: left as is


def _shared_dag() -> list[Any]:
    # 101 lists, 101 containers deep: within the depth bound, but 2**101 - 1 nodes once copied
    value: list[Any] = []
    for _ in range(100):
        value = [value, value]
    return value


@RUNAWAY
def test_a_shared_nested_structure_is_refused_without_expanding_it(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review round 2 MINOR-A: the walk measures each shared container once, so a structure
    # that doubles at every level is refused typed at once, never walked path by path
    dag = _shared_dag()
    refusal = _refusal(interpreter_world.interpreter().bind, {"op": "literal", "value": dag})
    assert (refusal.kind, refusal.code) == ("invalid", "expression_not_json")
    literal_dag = {"kind": "literal", "value": dag}
    expression = {"op": "eq", "left": literal_dag, "right": literal_dag}
    refusal = _refusal(decode_condition_parameters, _parameters(expression))
    assert (refusal.kind, refusal.code) == ("invalid", "condition_parameters_invalid")
    deep_cell = cell("present", "x") | {"precision": dag}
    refusal = _refusal(admitted_record, logical_ref("O1"), {"/a": deep_cell})
    assert (refusal.kind, refusal.code) == ("invalid", "native_cell_invalid")
    record = admitted_record(logical_ref("O1"), {"/a": cell("present", "x")})
    with pytest.raises(RuntimeRefusal) as refused:
        execution_frame({"obs": record}, subject={"observation_id": "O1", "extra": dag})
    assert (refused.value.kind, refused.value.code) == ("invalid", "subject_binding_invalid")
    program = journey_program(interpreter_world) | {"extra": dag}
    refusal = _refusal(run_journey_program, interpreter_world, program, program_frames("O1"))
    assert (refusal.kind, refusal.code) == ("invalid", "program_not_json")


def test_a_shared_structure_is_measured_as_its_copy() -> None:
    # re-review round 2 MINOR-A: the size bound counts every node a copy makes (a shared subtree
    # once per path that reaches it), and it is exact
    assert MAX_TREE_NODES == 1 << 20
    flat: list[Any] = [0] * (MAX_TREE_NODES - 1)  # the list and its members: exactly the bound
    require_tree(flat, "too_large", "/at")
    flat.append(0)
    refusal = _refusal(require_tree, flat, "too_large", "/at")
    assert (refusal.kind, refusal.code, refusal.pointer) == ("invalid", "too_large", "/at")
    leaves: list[Any] = [0] * 1023  # 1024 nodes, shared by every member of the outer list
    require_tree([leaves] * 1023, "too_large", "/at")  # 1 + 1023 * 1024 nodes
    refusal = _refusal(require_tree, [leaves] * 1024, "too_large", "/at")  # 1 + 1024 * 1024
    assert (refusal.kind, refusal.code) == ("invalid", "too_large")


def test_a_shared_container_met_again_deeper_is_bound_by_its_height() -> None:
    # re-review round 2 MINOR-A: a container walked once is judged at its later, deeper places by
    # its remembered height (127 lists: 128 containers under one list, 129 under two)
    chain: list[Any] = []
    for _ in range(126):
        chain = [chain]
    require_tree([chain], "too_deep", "/at")
    refusal = _refusal(require_tree, [chain, [chain]], "too_deep", "/at")
    assert (refusal.kind, refusal.code) == ("invalid", "too_deep")


def test_each_shared_container_is_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    # re-review round 3 (A1-memo survived) and NIT-4: within the size bound a walk without its
    # memo still ends, so the visit-once property is pinned directly: each distinct container's
    # members are read once, and a container met again is judged before they are read
    reads: list[int] = []
    members = frame_module._members

    def counted(node: Any) -> list[Any]:
        reads.append(id(node))
        return members(node)

    monkeypatch.setattr(frame_module, "_members", counted)
    dag: list[Any] = []
    for _ in range(17):
        dag = [dag, dag]  # 18 distinct lists, 2**19 - 1 nodes once copied: within the bound
    require_tree(dag, "too_large", "/at")
    assert len(reads) == len(set(reads)) == 18


def test_a_hand_built_frame_is_checked_as_the_factory_checks_it() -> None:
    # re-review round 2 NIT-8: the public dataclasses check on construction, so building one
    # directly never bypasses the structure bound or the validator
    looped = cell("present", "x")
    looped["loop"] = looped
    with pytest.raises(RuntimeRefusal) as refused:
        AdmittedRecord(logical_ref("O1"), {"/a": looped})
    assert (refused.value.kind, refused.value.code) == ("invalid", "native_cell_invalid")
    with pytest.raises(RuntimeRefusal) as refused:
        AdmittedRecord(logical_ref("O1"), {"/a": {"state": "present"}})
    assert (refused.value.kind, refused.value.code) == ("invalid", "native_cell_invalid")
    record = AdmittedRecord(logical_ref("O1"), {"/a": cell("present", "x")})
    assert record == admitted_record(logical_ref("O1"), {"/a": cell("present", "x")})
    with pytest.raises(RuntimeRefusal) as refused:
        ExecutionFrame({"obs": {"input_ref": logical_ref("O1"), "cells": {}}})  # type: ignore[dict-item]
    assert (refused.value.kind, refused.value.code) == ("invalid", "frame_record_not_admitted")
    with pytest.raises(RuntimeRefusal) as refused:
        ExecutionFrame({"obs": record}, default_alias="other")
    assert (refused.value.kind, refused.value.code) == ("invalid", "default_alias_not_admitted")
    subject: dict[str, Any] = {"observation_id": "O1"}
    subject["loop"] = subject
    with pytest.raises(RuntimeRefusal) as refused:
        ExecutionFrame({"obs": record}, subject=subject)
    assert (refused.value.kind, refused.value.code) == ("invalid", "subject_binding_invalid")
    built = ExecutionFrame({"obs": record}, default_alias="obs")
    assert built == execution_frame({"obs": record}, default_alias="obs")


# --- calendar edges in any zone ---------------------------------------------------------------

DATE = config("date")["parameters"]
ZONED = DATE | {
    "formats": ["YYYY-MM-DDTHH:mm:ss"],
    "timezone_basis": "documented",
    "tzdb_version": TZDB,
}
AHEAD = "Fixture/Ahead"
EDGE = "Fixture/EdgeFold"


@pytest.mark.parametrize(
    ("zone", "tzif", "text"),
    [
        (AHEAD, fixed_tzif(5 * 3600, b"AHD"), "0001-01-01T00:30:00"),
        (ZONE, fixture_tzif(), "9999-12-31T23:30:00"),
    ],
)
def test_calendar_edge_local_times_have_their_offset_in_any_zone(
    zone: str, tzif: bytes, text: str
) -> None:
    # re-review NIT-6: the wall time is representable; only its instant is not
    rules = zone_rules(zone, TZDB, tzif)
    local = parse_date(text, ZONED | {"timezone_id": zone, "precision": "local_datetime"}, rules)
    assert local.extent is not None and local.extent["lower"]["literal"] == text
    instant = parse_date(text, ZONED | {"timezone_id": zone, "precision": "instant"}, rules)
    assert (instant.extent, instant.state, instant.reason) == (
        None,
        "invalid",
        "date_out_of_range",
    )


def test_a_fold_at_the_calendar_edge_is_out_of_range_never_an_error() -> None:
    # re-review round 3 (W3-zone-overflow survived): a zone whose daylight time ends at 23:30 on
    # 31 December reads 23:00 of 9999-12-31 two ways, and checking either reading steps past the
    # calendar: ``offsets`` raises ``OverflowError``, typed ``date_out_of_range``
    rules = zone_rules(EDGE, TZDB, edge_fold_tzif())
    with pytest.raises(OverflowError):
        rules.offsets(datetime(9999, 12, 31, 23, 0))
    for precision in ("local_datetime", "instant"):
        grammar = ZONED | {"timezone_id": EDGE, "precision": precision}
        outcome = parse_date("9999-12-31T23:00:00", grammar, rules)
        assert (outcome.extent, outcome.state, outcome.reason) == (
            None,
            "invalid",
            "date_out_of_range",
        )


# --- the ambient decimal context ----------------------------------------------------------------

DOT = config("decimal")["parameters"]
LONG = "0.12345678901234567890123456789012"  # 32 significant digits: more than the default 28


def test_the_rounding_error_is_exact_under_any_ambient_context() -> None:
    # re-review MINOR-2: the built-in ``abs`` finalized the error at the thread's precision
    grammar = DOT | {"max_scale": 0, "rounding_mode": "half_even"}
    exact = ("error_bound", f"absolute error {LONG}")
    plain = parse_decimal(LONG, grammar)
    assert (plain.value, plain.notes[1]) == ("0", exact)
    hostile = decimal.Context(
        prec=5, Emin=-10, Emax=10, traps=[decimal.Inexact, decimal.Rounded, decimal.Subnormal]
    )
    with decimal.localcontext(hostile):
        parsed = parse_decimal(LONG, grammar)
        wide = parse_decimal("1e-40", DOT | {"allow_exponent": True, "rounding_mode": "floor"})
    assert parsed == plain
    assert wide.value == "0.000000"
