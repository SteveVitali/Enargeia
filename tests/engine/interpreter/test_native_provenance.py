"""Native provenance is never forged: a program literal can never claim a native state or code,
``is_native_state`` judges only genuine native cells (unknown over a failed or conflicting
operand), a selector operand is read only under its stated input schema, and a non-text input to a
parser follows the node's declared invalid behaviour (ADR-196 §7, §9)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.interpreter import (
    Alternative,
    Conflict,
    Present,
    RuntimeRefusal,
    decode_condition_parameters,
    evaluate_condition_parameters,
)
from engine.interpreter import conditions as condition_module
from engine.interpreter.values import native_cell, native_payload
from tests.support.interpreter import InterpreterWorld, cell, frame, literal, logical_ref, read

SCHEMA = {"kind": "schema", "id": "s", "version": "1", "digest": "0" * 64}
SELECTOR = {"kind": "source_selector", "selector": "/s", "input_schema_ref": SCHEMA}


def _parameters(expression: dict[str, Any]) -> dict[str, Any]:
    return {
        "expression": expression,
        "unknown_behavior": "abstain",
        "error_behavior": "abstain",
        "comparison_collation": "typed_exact",
        "max_depth": 4,
    }


def _state(operand: dict[str, Any], native_state: str, cells: dict[str, Any], **kw: Any) -> str:
    node = {"op": "is_native_state", "input": operand, "native_state": native_state}
    decoded = decode_condition_parameters(_parameters(node))
    return evaluate_condition_parameters(decoded, frame(cells, **kw)).value


def _native_literal(native: dict[str, Any]) -> dict[str, Any]:
    payload = {"kind": "inherited_native", "value": {"kind": "NativeValue", "cell": native}}
    return {"kind": "literal", "value": payload}


@pytest.mark.parametrize("native", [cell("present", "x"), cell("explicit_null")])
def test_a_program_literal_never_claims_a_native_value(native: dict[str, Any]) -> None:
    for expression in (
        {"op": "is_native_state", "input": _native_literal(native), "native_state": "present"},
        {"op": "eq", "left": SELECTOR, "right": _native_literal(native)},
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            decode_condition_parameters(_parameters(expression))
        assert refused.value.code == "condition_parameters_invalid"


def test_is_native_state_over_a_failed_or_conflicting_operand_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unadmitted = SELECTOR | {"selector": "other:/s"}
    assert _state(unadmitted, "present", {"/s": cell("present", "x")}, schema_ref=SCHEMA) == (
        "unknown"
    )
    assert _state(SELECTOR, "present", {"/s": cell("present", "x")}, schema_ref=SCHEMA) == "true"
    support = (logical_ref("O1"),)
    conflict = Conflict(
        (
            Alternative({"kind": "literal", "literal": {"kind": "text", "value": "a"}}, support),
            Alternative({"kind": "literal", "literal": {"kind": "text", "value": "b"}}, support),
        ),
        "alternatives disagree",
    )
    monkeypatch.setattr(condition_module, "read_selector", lambda *_: conflict)
    for native_state in ("present", "explicit_null"):
        assert _state(SELECTOR, native_state, {"/s": cell("present", "x")}, schema_ref=SCHEMA) == (
            "unknown"
        )


def test_a_selector_operand_is_read_only_under_its_input_schema() -> None:
    eq = {
        "op": "eq",
        "left": SELECTOR,
        "right": {
            "kind": "literal",
            "value": {"kind": "literal", "literal": {"kind": "text", "value": "A"}},
        },
    }
    decoded = decode_condition_parameters(_parameters(eq))
    cells = {"/s": cell("present", "A")}
    assert evaluate_condition_parameters(decoded, frame(cells, schema_ref=SCHEMA)).value == "true"
    for schema_ref in (None, SCHEMA | {"digest": "f" * 64}, SCHEMA | {"version": "2"}):
        outcome = evaluate_condition_parameters(decoded, frame(cells, schema_ref=schema_ref))
        assert outcome.value == "unknown" and outcome.abstains


def test_only_a_genuine_native_code_is_kept_unmapped(interpreter_world: InterpreterWorld) -> None:
    rule = interpreter_world.transform("lookup_codebook", unknown_behavior="preserve_unmapped")
    flag = interpreter_world.condition({"op": "eq", "left": read("/flag"), "right": literal("y")})
    cells = {"/flag": cell("present", "y"), "/code": cell("present", "Q")}

    def lookup(input_node: dict[str, Any]) -> dict[str, Any]:
        node = {
            "op": "lookup_codebook",
            "input": input_node,
            "codebook_ref": rule,
            "unknown_behavior": "preserve_unmapped",
        }
        return interpreter_world.value(node, cells)

    for program_code in (
        literal("Q"),
        {"op": "case", "condition_rule_ref": flag, "then": literal("Q"), "else": literal("R")},
    ):
        value = lookup(program_code)
        assert (value["state"], value["reason"]) == ("abstained", "unmapped_code_not_native")
    chosen = {"op": "case", "condition_rule_ref": flag, "then": read("/code"), "else": literal("R")}
    kept = lookup(chosen)["value"]
    assert kept["kind"] == "inherited_native"
    assert (kept["value"]["code"], kept["value"]["native_cell_ref"]) == ("Q", "/code")
    mapped = lookup(literal("A"))["value"]  # a mapped literal code is a derived concept
    assert mapped == {
        "kind": "literal",
        "literal": {"kind": "concept", "id": "active", "version": "1"},
    }


@pytest.mark.parametrize("behaviour", ["abstain", "retain_unparsed"])
def test_a_non_text_input_follows_the_declared_invalid_behaviour(
    interpreter_world: InterpreterWorld, behaviour: str
) -> None:
    decimal = {
        "op": "parse_decimal",
        "input": read("/x"),
        "grammar_ref": interpreter_world.transform("parse_decimal", on_invalid=behaviour),
        "invalid_behavior": behaviour,
    }
    date = {
        "op": "parse_date",
        "input": read("/x"),
        "grammar_ref": interpreter_world.transform("parse_date", on_invalid=behaviour),
        "precision": "day",
        "timezone_basis": "not_applicable",
        "invalid_behavior": behaviour,
    }
    state = "abstained" if behaviour == "abstain" else "invalid"
    codes = [] if behaviour == "abstain" else ["retained_unparsed"]
    for node in (decimal, date):
        for native in (cell("present", 12), cell("present", True)):
            value = interpreter_world.value(node, {"/x": native})
            assert (value["state"], value["reason"]) == (state, "input_not_text")
            assert [d["code"] for d in value["diagnostics"]] == codes
    boolean = interpreter_world.value(decimal | {"input": literal(True)})
    assert (boolean["state"], boolean["reason"]) == (state, "input_not_text")


def test_a_native_cell_is_only_ever_a_present_one() -> None:
    # re-review MINOR-3 (c): ``read_selector`` builds a ``Present`` only for a present cell, so
    # only a direct caller of the public ``Present`` reaches this guard
    nil = Present(native_payload(cell("explicit_null")))
    assert native_cell(nil) is None
    found = native_cell(Present(native_payload(cell("present", "x"))))
    assert found is not None and found["state"] == "present"
