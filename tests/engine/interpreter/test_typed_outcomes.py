"""No raw exception leaves an operator: calendar-edge instants, exponents past the interpreter's
integer-string limit and tiny-exponent GeoJSON coordinates are typed outcomes, an underflow under
an explicit rounding mode rounds, and every operator over an adversarial corpus returns a typed
value or a typed refusal (ADR-196 §4)."""

from __future__ import annotations

import decimal
import json
import random
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import encode
from engine.interpreter import (
    Conflict,
    Failure,
    NativeNonpresent,
    NullLiteral,
    Pipeline,
    Present,
    RuntimeRefusal,
    parse_date,
    parse_decimal,
    value_result,
    value_result_problems,
    zone_rules,
)
from tests.support.bounded_process import bounded
from tests.support.interpreter import (
    IDENTITY_PIPELINE,
    SCALING_PIPELINE,
    TZDB,
    ZONE,
    InterpreterWorld,
    cell,
    compose_key,
    fixture_tzif,
    frame,
    literal,
    pinned_inputs,
    read,
    validated,
)
from tests.support.semantic_rules import config

DOT = config("decimal")["parameters"]
DATE = config("date")["parameters"]
INSTANT = DATE | {"formats": ["YYYY-MM-DDTHH:mm:ssZ"], "precision": "instant"}
ZONED = DATE | {
    "formats": ["YYYY-MM-DDTHH:mm:ss"],
    "precision": "instant",
    "timezone_basis": "documented",
    "timezone_id": ZONE,
    "tzdb_version": TZDB,
}
# huge inputs (exponents and literals past the integer-string limit) run in a bounded child
HUGE_INPUT = bounded(seconds=120, max_rss_mib=1024)
NAMED = {"type": "name", "properties": {"name": "EPSG:4326"}}


@pytest.mark.parametrize("text", ["0001-01-01T00:30:00+01:00", "9999-12-31T23:30:00-01:00"])
def test_calendar_edge_instants_are_invalid(text: str) -> None:
    outcome = parse_date(text, INSTANT, None)
    assert (outcome.extent, outcome.state, outcome.reason) == (None, "invalid", "date_out_of_range")


def test_calendar_edge_wall_times_under_a_zone_are_invalid() -> None:
    rules = zone_rules(ZONE, TZDB, fixture_tzif())
    outcome = parse_date("9999-12-31T23:30:00", ZONED, rules)
    assert (outcome.state, outcome.reason) == ("invalid", "date_out_of_range")
    early = parse_date("0001-01-01T00:30:00", ZONED, rules)  # 05:30Z: inside the calendar
    assert early.extent is not None and early.extent["lower"]["literal"] == "0001-01-01T05:30:00Z"


def test_calendar_edges_through_the_interpreter(interpreter_world: InterpreterWorld) -> None:
    rule = interpreter_world.transform(
        "parse_date", formats=["YYYY-MM-DDTHH:mm:ssZ"], precision="instant"
    )
    node = {
        "op": "parse_date",
        "input": read("/d"),
        "grammar_ref": rule,
        "precision": "instant",
        "timezone_basis": "not_applicable",
        "invalid_behavior": "abstain",
    }
    value = interpreter_world.value(node, {"/d": cell("present", "0001-01-01T00:30:00+01:00")})
    assert (value["state"], value["reason"]) == ("abstained", "date_out_of_range")
    early = interpreter_world.value(node, {"/d": cell("present", "0999-01-01T00:00:00Z")})
    assert early["value"]["literal"]["value"]["lower"]["literal"] == "0999-01-01T00:00:00Z"


@HUGE_INPUT
def test_exponents_past_the_integer_string_limit_overflow_typed() -> None:
    grammar = DOT | {"allow_exponent": True}
    assert parse_decimal("1e" + "1" * 5000, grammar).reason == "decimal_overflow"
    assert parse_decimal("1e+" + "0" * 5000 + "7", grammar).value == "10000000"
    tiny = parse_decimal("1e-" + "9" * 5000, grammar)
    assert (tiny.value, tiny.reason) == (None, "decimal_scale_exceeded")


@HUGE_INPUT
@pytest.mark.parametrize(
    ("literal", "mode", "expected"),
    [
        ("1e-30", "half_even", "0"),
        ("1e-30", "toward_zero", "0"),
        ("1e-30", "ceiling", "1"),
        ("-1e-30", "floor", "-1"),
        ("-1e-30", "half_up", "0"),
        ("1e-" + "9" * 5000, "ceiling", "1"),
        ("-1e-" + "9" * 5000, "half_even", "0"),
        ("5e-1", "half_up", "1"),
    ],
)
def test_underflow_rounds_under_an_explicit_mode(literal: str, mode: str, expected: str) -> None:
    grammar = DOT | {"allow_exponent": True, "max_scale": 0, "rounding_mode": mode}
    parsed = parse_decimal(literal, grammar)
    assert (parsed.value, parsed.reason) == (expected, None)
    assert [code for code, _ in parsed.notes] == ["rounded", "error_bound"]


@HUGE_INPUT
def test_exponent_through_the_interpreter_is_typed(interpreter_world: InterpreterWorld) -> None:
    grammar = interpreter_world.transform("parse_decimal", allow_exponent=True)
    node = {
        "op": "parse_decimal",
        "input": read("/n"),
        "grammar_ref": grammar,
        "invalid_behavior": "abstain",
    }
    value = interpreter_world.value(node, {"/n": cell("present", "1e" + "9" * 5000)})
    assert (value["state"], value["reason"]) == ("abstained", "decimal_overflow")


def _geometry(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    rule = world.transform(
        "normalize_geometry",
        **(
            {
                "source_crs": "EPSG:4326",
                "target_crs": "EPSG:4326",
                "pipeline_ref": dict(IDENTITY_PIPELINE),
                "geometry_role": "centroid",
                "axis_order": "yx",
            }
            | changes
        ),
    )
    return {"op": "normalize_geometry", "input": read("/g"), "transform_rule_ref": rule}


def _point(x: str, y: str = "0") -> dict[str, Any]:
    text = json.dumps({"type": "Point", "coordinates": [0, 0], "crs": NAMED})
    text = text.replace("[0, 0]", f"[{x}, {y}]")  # exact number tokens, written as given
    return {"/g": cell("present", text)}


@HUGE_INPUT
@pytest.mark.parametrize("exponent", [5000, 50_000_000])
def test_tiny_exponent_coordinates_are_not_representable(
    interpreter_world: InterpreterWorld, exponent: int
) -> None:
    for node in (
        _geometry(interpreter_world),
        _geometry(interpreter_world, axis_order="xy"),
        _geometry(
            interpreter_world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE)
        ),
    ):
        value = interpreter_world.value(node, _point(f"1e-{exponent}"))
        assert (value["state"], value["reason"]) == ("invalid", "coordinate_not_representable")
    long = "1." + "1" * 64  # 65 plain digits
    value = interpreter_world.value(_geometry(interpreter_world, axis_order="xy"), _point(long))
    assert value["reason"] == "coordinate_not_representable"


def test_a_pipeline_output_past_the_number_bound_is_not_representable(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review R29: the check after the pipeline (its input is representable, its output not)
    def widen(position: tuple[Decimal, Decimal]) -> tuple[Decimal, Decimal]:
        return (position[0] + Decimal("1e-70"), position[1])

    key = tuple(str(SCALING_PIPELINE[m]) for m in ("kind", "id", "version", "digest"))
    pipelines = dict(interpreter_world.pinned.pipelines)
    pipelines[key] = Pipeline(SCALING_PIPELINE, "EPSG:4326", "Fixture:Scaled", widen)
    world = replace(interpreter_world, pinned=pinned_inputs(pipelines=pipelines))
    node = _geometry(world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE))
    value = world.value(node, _point("1"))
    assert (value["state"], value["reason"]) == ("invalid", "coordinate_not_representable")
    kept = interpreter_world.value(_geometry(interpreter_world), _point("1." + "1" * 63, "2"))
    assert kept["state"] == "present"


def _with_pipeline(world: InterpreterWorld, transform: Any) -> InterpreterWorld:
    key = tuple(str(SCALING_PIPELINE[m]) for m in ("kind", "id", "version", "digest"))
    pipelines = dict(world.pinned.pipelines)
    pipelines[key] = Pipeline(SCALING_PIPELINE, "EPSG:4326", "Fixture:Scaled", transform)
    return replace(world, pinned=pinned_inputs(pipelines=pipelines))


def test_a_pipeline_computes_under_its_own_exact_context(
    interpreter_world: InterpreterWorld,
) -> None:
    # re-review round 2 NIT-4: x = 1, so the ambient 28 digits would round 1 + 1e-70 back to a
    # representable 1; the pipeline's own context keeps it exact, and past the number bound
    world = _with_pipeline(interpreter_world, lambda p: (p[0] + Decimal("1e-70"), p[1]))
    node = _geometry(
        world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE), axis_order="xy"
    )
    value = world.value(node, _point("1"))
    assert (value["state"], value["reason"]) == ("invalid", "coordinate_not_representable")
    # nor does a host's narrow ambient precision change a coordinate the pipeline computes
    nudged = _with_pipeline(interpreter_world, lambda p: (p[0] + Decimal("0.000001"), p[1]))
    node = _geometry(
        nudged, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE), axis_order="xy"
    )
    exact = nudged.value(node, _point("1"))
    assert exact["state"] == "present"
    with decimal.localcontext() as ambient:
        ambient.prec = 5  # 1 + 0.000001 is 1.0000 here
        narrow = nudged.value(node, _point("1"))
    assert encode(narrow["value"]["geometry"]["coordinates"]) == encode(
        exact["value"]["geometry"]["coordinates"]
    )


# --- every operator over an adversarial corpus --------------------------------------------


def _geojson(kind: str, coordinates: str) -> str:
    """A GeoJSON text whose coordinates are written exactly as given."""
    return f'{{"type":"{kind}","coordinates":{coordinates},"crs":{json.dumps(NAMED)}}}'


ADVERSARIAL_TEXT = [
    "",
    " ",
    "\u3000",
    "\x00",
    "0",
    "-0",
    "1e" + "9" * 5000,
    "1e-" + "9" * 5000,
    "9" * 5000,
    "0." + "0" * 5000 + "1",
    "1,000,000.5",
    "NaN",
    "Infinity",
    "\uff11\uff12",
    "0001-01-01T00:00:00+23:59",
    "9999-12-31T23:59:59-23:59",
    "9999-12-31T23:59:59",
    "0001-01-01T00:00:00",
    "2026-11-01T01:30:00",
    "2026-03-08T02:30:00",
    "2026-02-30",
    "2026-13-01T00:00:00Z",
    "2026-01-01T24:00:00Z",
    "2026-01-01T23:59:60Z",
    _geojson("Point", "[1e-99999999,0]"),
    _geojson("Point", "[1e999,0]"),
    _geojson("Point", "[true,0]"),
    _geojson("Polygon", "[[[0,0]]]"),
    _geojson("Point", "[[[[[[[[0]]]]]]]]"),
    "A",
    "Z",
    "a\u2028b\u0085c\u00a0",
]
NATIVE_VALUES: list[Any] = [12, -(10**70), True, False]


def _random_texts(count: int) -> list[str]:
    alphabet = '0123456789eE+-.,() :TZ/\u00a0\u2028\u3000\u0301AZ{}[]"nul'
    generator = random.Random(196)
    return [
        "".join(generator.choice(alphabet) for _ in range(generator.randint(0, 40)))
        for _ in range(count)
    ]


def _operators(world: InterpreterWorld) -> list[dict[str, Any]]:
    zoned = {
        "formats": ["YYYY-MM-DDTHH:mm:ss"],
        "timezone_basis": "documented",
        "timezone_id": ZONE,
        "tzdb_version": TZDB,
    }
    grammars: list[dict[str, Any]] = [
        {"precision": "day"},
        {"formats": ["YYYY-MM-DDTHH:mm:ssZ"], "precision": "instant"},
        {"formats": ["YYYY-MM-DDTHH:mm:ssZ"], "precision": "day"},
        zoned | {"precision": "instant"},
        zoned | {"precision": "local_datetime", "on_invalid": "retain_unparsed"},
    ]
    nodes: list[dict[str, Any]] = [read("/x"), {"op": "preserve_native", "input": read("/x")}]
    for grammar in grammars:
        parameters = DATE | grammar
        nodes.append(
            {
                "op": "parse_date",
                "input": read("/x"),
                "grammar_ref": world.transform("parse_date", **grammar),
                "precision": parameters["precision"],
                "timezone_basis": parameters["timezone_basis"],
                "invalid_behavior": parameters["on_invalid"],
            }
        )
    for changes in ({}, {"allow_exponent": True, "max_scale": 0, "rounding_mode": "half_up"}):
        nodes.append(
            {
                "op": "parse_decimal",
                "input": read("/x"),
                "grammar_ref": world.transform("parse_decimal", **changes),
                "invalid_behavior": "abstain",
            }
        )
    decimal = nodes[-1]
    nodes.append(
        {
            "op": "convert_unit",
            "input": decimal,
            "conversion_rule_ref": world.transform("convert_unit"),
            "source_unit": "ft",
            "target_unit": "m",
            "basis": "international foot",
        }
    )
    nodes.append(
        {
            "op": "lookup_codebook",
            "input": read("/x"),
            "codebook_ref": world.transform("lookup_codebook"),
            "unknown_behavior": "preserve_unmapped",
        }
    )
    for whitespace in ("preserve", "trim", "collapse"):
        nodes.append(
            {
                "op": "normalize_text",
                "input": read("/x"),
                "transform_rule_ref": world.transform(
                    "normalize_text", whitespace=whitespace, case_mode="unicode_casefold"
                ),
            }
        )
    nodes.append(_geometry(world) | {"input": read("/x")})
    nodes.append(
        _geometry(world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE))
        | {"input": read("/x")}
    )
    nodes.append(compose_key(read("/x"), literal("k")))
    return nodes


TYPED = (Present, NativeNonpresent, Failure, Conflict, NullLiteral)


@HUGE_INPUT
def test_every_operator_returns_a_typed_outcome(interpreter_world: InterpreterWorld) -> None:
    cells = [cell("present", t) for t in ADVERSARIAL_TEXT + _random_texts(150)]
    cells += [cell("present", v) for v in NATIVE_VALUES]
    cells += [cell("explicit_null"), cell("source_omitted")]
    outcomes: set[str] = set()
    for node in _operators(interpreter_world):
        interpreter = interpreter_world.interpreter()
        bound = interpreter.bind(node)
        for native in cells:
            try:
                result = interpreter.evaluate(bound, frame({"/x": native})).result
            except RuntimeRefusal as refusal:  # typed: a refused act
                outcomes.add(f"refused:{refusal.kind}")
                continue
            except Exception as error:
                pytest.fail(f"{node['op']} over {native['native_value']!r}: {error!r}")
            assert isinstance(result, TYPED)
            document = value_result(result)
            assert value_result_problems(document) == []
            assert validated(document, "ValueResult")
            outcomes.add(document["state"])
    assert {"present", "invalid", "abstained", "native_nonpresent"} <= outcomes


@HUGE_INPUT
def test_a_literal_of_any_length_rounds_with_an_exact_decimal_error() -> None:
    grammar = DOT | {"max_scale": 1, "rounding_mode": "half_even"}
    assert parse_decimal("1.25", grammar).notes[1] == ("error_bound", "absolute error 0.05")
    long = parse_decimal("0." + "0" * 5000 + "1", grammar)
    assert long.value == "0.0"
    assert long.notes[1] == ("error_bound", "absolute error 0." + "0" * 5000 + "1")
