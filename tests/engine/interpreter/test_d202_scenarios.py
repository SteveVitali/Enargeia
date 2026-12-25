"""AC2: D202 scenarios R04 (#/scenarios/3), R09 (#/scenarios/8) and R28 (#/scenarios/27) run
through the interpreter over recorded rules and admitted fixture frames (static fixture
verification; the scenarios' own evidence class is "synthetic contract oracle design")."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import encode, load_pinned_views
from engine.interpreter import RuntimeRefusal, compare
from engine.interpreter.geometry import bind_geometry, normalize_geometry
from tests.support.canonical_commits import D202_FIXTURES, D202_FIXTURES_SHA256
from tests.support.interpreter import (
    IDENTITY_PIPELINE,
    InterpreterWorld,
    cell,
    compose_key,
    literal,
    pinned_inputs,
    read,
)
from tests.support.paths import REPO_ROOT

SCENARIOS: Any = load_pinned_views(
    (REPO_ROOT / D202_FIXTURES).read_bytes(), D202_FIXTURES_SHA256, D202_FIXTURES
).plain["scenarios"]


def _scenario(index: int, identifier: str) -> Any:
    scenario = SCENARIOS[index]
    assert scenario["id"] == identifier
    return scenario


# --- R04: native states, zero and an incompatible rating scheme --------------------------


def test_r04_native_states_zero_and_incompatible_scheme(
    interpreter_world: InterpreterWorld,
) -> None:
    scenario = _scenario(3, "R04")
    given, expected = scenario["input"], scenario["expected"]
    cells = {
        f"/cells/{i}": cell(c["state"], c.get("decimal")) for i, c in enumerate(given["cells"])
    }
    cells |= {
        "/rating/scheme": cell("present", given["rating"]["scheme"]),
        "/rating/value": cell("present", given["rating"]["value"]),
    }
    grammar = interpreter_world.transform("parse_decimal")
    states = []
    for i, native in enumerate(given["cells"]):
        node: dict[str, Any] = {"op": "preserve_native", "input": read(f"/cells/{i}")}
        if native["state"] == "present":
            node = {
                "op": "parse_decimal",
                "input": read(f"/cells/{i}"),
                "grammar_ref": grammar,
                "invalid_behavior": "abstain",
            }
        value = interpreter_world.value(node, cells)
        states.append(value.get("native_state", "present"))
        if native["state"] == "present":
            assert value["value"]["literal"]["value"] == expected["zero_decimal"]
    assert states == expected["states"]

    fhrs = interpreter_world.condition(
        {"op": "eq", "left": read("/rating/scheme"), "right": literal("FHRS")}
    )
    codebook = interpreter_world.transform("lookup_codebook")
    score = {
        "op": "case",
        "condition_rule_ref": fhrs,
        "then": {
            "op": "lookup_codebook",
            "input": read("/rating/value"),
            "codebook_ref": codebook,
            "unknown_behavior": "preserve_unmapped",
        },
        "else": {"op": "abstain", "reason": expected["reason"]},
    }
    value = interpreter_world.value(score, cells)
    assert expected["FHRS_score"] is None
    assert value["state"] == "abstained" and "value" not in value
    assert value["reason"] == expected["reason"]
    assert value["selectors"] == ["/rating/scheme"]  # the scheme decided it: control lineage


# --- R09: unknown CRS ----------------------------------------------------------------------


def _geometry_rule(world: InterpreterWorld, role: str) -> Any:
    return world.transform(
        "normalize_geometry",
        source_crs="EPSG:4326",
        target_crs="EPSG:4326",
        pipeline_ref=dict(IDENTITY_PIPELINE),
        geometry_role=role,
    )


def test_r09_unknown_crs_abstains(interpreter_world: InterpreterWorld) -> None:
    scenario = _scenario(8, "R09")
    given, expected = scenario["input"]["geometry"], scenario["expected"]
    text = json.dumps({"type": "Point", "coordinates": given["coordinates"]})
    node = {
        "op": "normalize_geometry",
        "input": read("/geometry"),
        "transform_rule_ref": _geometry_rule(interpreter_world, given["role"]),
    }
    value = interpreter_world.value(node, {"/geometry": cell("present", text)})
    assert value["state"] == expected["value_state"]
    assert value["reason"] == expected["reason"]
    # the runtime emits values only: no edge, no site/parcel identity, no rooftop claim
    assert expected["site_parcel_identity_edges"] == []
    assert expected["rooftop_accuracy_claim"] is False

    stated = json.dumps(
        {
            "type": "Point",
            "coordinates": given["coordinates"],
            "crs": {"type": "name", "properties": {"name": "EPSG:4326"}},
        }
    )
    known = interpreter_world.value(node, {"/geometry": cell("present", stated)})
    geometry = known["value"]["geometry"]
    assert known["state"] == "present"
    assert geometry["role"] == given["role"] and geometry["accuracy_m"] is None
    assert encode(geometry["coordinates"]) == encode(given["coordinates"])  # exact, unchanged


def test_r09_library_never_defaults_the_crs() -> None:
    given = _scenario(8, "R09")["input"]["geometry"]
    config = {
        "kind": "geometry",
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:4326",
        "axis_order": "xy",
        "pipeline_ref": dict(IDENTITY_PIPELINE),
        "uncertainty_rule_ref": {},
        "geometry_role": given["role"],
        "native_preserved": True,
    }
    bound = bind_geometry(config, pinned_inputs(), "/config")
    source = {
        "encoding": "geojson",
        "geometry_type": "Point",
        "precision_basis": "source_coordinates",
        "accuracy_m": None,
        "uncertainty_reason": None,
    } | given
    outcome = normalize_geometry(source, bound)
    assert (outcome.geometry, outcome.state, outcome.reason) == (None, "abstained", "unknown_crs")


# --- R28: identifiers, Unicode, decimals and local time ------------------------------------


def test_r28_identifiers_keep_leading_zeros(interpreter_world: InterpreterWorld) -> None:
    scenario = _scenario(27, "R28")
    first, second = scenario["input"]["identifiers"]
    cells = {"/a": cell("present", first), "/b": cell("present", second)}
    keys = [interpreter_world.value(compose_key(read(p)), cells)["value"] for p in ("/a", "/b")]
    assert (keys[0] == keys[1]) is scenario["expected"]["identifier_equal"] is False
    left = interpreter_world.evaluated(read("/a"), cells).result
    right = interpreter_world.evaluated(read("/b"), cells).result
    assert compare("eq", left, right) == "false"


def test_r28_nfc_candidates_without_compatibility_identity(
    interpreter_world: InterpreterWorld,
) -> None:
    scenario = _scenario(27, "R28")
    texts, expected = scenario["input"]["text"], scenario["expected"]
    cells = {f"/t/{i}": cell("present", t) for i, t in enumerate(texts)}
    rule = interpreter_world.transform("normalize_text", whitespace="preserve")
    normalized = [
        interpreter_world.value(
            {"op": "normalize_text", "input": read(f"/t/{i}"), "transform_rule_ref": rule}, cells
        )["value"]["literal"]["value"]
        for i in range(len(texts))
    ]
    equal = [
        i
        for i in range(len(texts))
        if normalized[i] == normalized[expected["NFC_candidate_equal"][0]]
    ]
    assert equal == expected["NFC_candidate_equal"]
    assert (normalized[2] == normalized[3]) is expected["compatibility_autoidentity"] is False
    raw = [interpreter_world.value(read(f"/t/{i}"), cells) for i in range(len(texts))]
    preserved = [r["value"]["value"]["cell"]["native_value"] for r in raw]
    assert (preserved == texts) is expected["raw_text_preserved"]


def test_r28_decimal_without_its_grammar_is_never_a_number(
    interpreter_world: InterpreterWorld,
) -> None:
    scenario = _scenario(27, "R28")
    literal_text = scenario["input"]["decimal_literal"]
    assert scenario["input"]["decimal_grammar"] is None
    assert scenario["expected"]["decimal_state"] == "invalid_or_ambiguous"
    cells = {"/n": cell("present", literal_text)}
    interpreter = interpreter_world.interpreter()
    with pytest.raises(RuntimeRefusal) as refused:  # no grammar: nothing to parse with
        interpreter.bind(
            {"op": "parse_decimal", "input": read("/n"), "invalid_behavior": "abstain"}
        )
    assert refused.value.code == "expression_schema_invalid"
    grammar = interpreter_world.transform("parse_decimal")  # a dot grammar without grouping
    parsed = interpreter_world.value(
        {
            "op": "parse_decimal",
            "input": read("/n"),
            "grammar_ref": grammar,
            "invalid_behavior": "abstain",
        },
        cells,
    )
    assert parsed["state"] in ("invalid", "abstained") and "value" not in parsed
    text = interpreter_world.evaluated(read("/n"), cells).result
    number = interpreter_world.evaluated(literal(1234)).result
    assert compare("eq", text, number) == "error"  # a text is never compared as a number


def test_r28_local_time_is_incomparable_to_utc(interpreter_world: InterpreterWorld) -> None:
    scenario = _scenario(27, "R28")
    assert scenario["input"]["zone"] is None
    local_rule = interpreter_world.transform(
        "parse_date",
        formats=["YYYY-MM-DDTHH:mm:ss"],
        precision="local_datetime",
        timezone_basis="unknown",
    )
    utc_rule = interpreter_world.transform(
        "parse_date",
        formats=["YYYY-MM-DDTHH:mm:ssZ"],
        precision="instant",
        timezone_basis="unknown",
    )

    def parsed(rule: Any, precision: str, text: str) -> Any:
        node = {
            "op": "parse_date",
            "input": read("/d"),
            "grammar_ref": rule,
            "precision": precision,
            "timezone_basis": "unknown",
            "invalid_behavior": "abstain",
        }
        return interpreter_world.evaluated(node, {"/d": cell("present", text)}).result

    local = parsed(local_rule, "local_datetime", scenario["input"]["local_datetime"])
    utc = parsed(utc_rule, "instant", "2026-11-01T06:30:00Z")
    assert scenario["expected"]["local_vs_UTC"] == "incomparable"
    assert {compare(op, local, utc) for op in ("eq", "not_equal", "lt", "ge")} == {"unknown"}
