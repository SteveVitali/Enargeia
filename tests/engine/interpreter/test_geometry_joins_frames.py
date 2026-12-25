"""Geometry under pinned CRSs and pipelines, join frame semantics, and frame admission (exact
native numbers, schema-checked cells, the trusted subject binding)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.codec import encode
from engine.interpreter import (
    JoinRecord,
    RuntimeRefusal,
    admitted_record,
    deduplicate_witnesses,
    execution_frame,
    join_frame,
)
from engine.interpreter.geometry import bind_geometry
from engine.interpreter.values import SubjectHandle
from tests.support.interpreter import (
    IDENTITY_PIPELINE,
    SCALING_PIPELINE,
    InterpreterWorld,
    cell,
    logical_ref,
    pinned_inputs,
    read,
)
from tests.support.semantic_rules import config

NAMED = {"type": "name", "properties": {"name": "EPSG:4326"}}


def _geometry(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    rule = world.transform(
        "normalize_geometry",
        **(
            {
                "source_crs": "EPSG:4326",
                "target_crs": "EPSG:4326",
                "pipeline_ref": dict(IDENTITY_PIPELINE),
                "geometry_role": "centroid",
            }
            | changes
        ),
    )
    return {"op": "normalize_geometry", "input": read("/g"), "transform_rule_ref": rule}


def _native(kind: str, coordinates: Any, crs: Any = NAMED) -> dict[str, Any]:
    document = {"type": kind, "coordinates": coordinates} | ({"crs": crs} if crs else {})
    return {"/g": cell("present", json.dumps(document))}


@pytest.mark.parametrize(
    ("kind", "coordinates", "reason"),
    [
        ("Point", [1], "invalid_topology"),
        ("Point", [1, 2, 3], "invalid_topology"),
        ("LineString", [[0, 0]], "invalid_topology"),
        ("Polygon", [[[0, 0], [1, 0], [1, 1], [0, 1]]], "invalid_topology"),  # not closed
        ("Polygon", [[[0, 0], [1, 0], [0, 0]]], "invalid_topology"),  # too few positions
        ("MultiPolygon", [], "invalid_topology"),
        ("Point", [200, 0], "coordinate_out_of_bounds"),
        ("Point", ["1", 2], "invalid_topology"),
    ],
)
def test_invalid_geometry_is_never_repaired(
    interpreter_world: InterpreterWorld, kind: str, coordinates: Any, reason: str
) -> None:
    value = interpreter_world.value(_geometry(interpreter_world), _native(kind, coordinates))
    assert (value["state"], value["reason"]) == ("invalid", reason)


def test_valid_polygon_keeps_its_exact_coordinates(interpreter_world: InterpreterWorld) -> None:
    ring = [[0, 0], [1.5, 0], [1.5, 1], [0, 0]]
    value = interpreter_world.value(_geometry(interpreter_world), _native("Polygon", [ring]))
    assert value["state"] == "present"
    assert value["value"]["geometry"]["precision_basis"] == "source_coordinates"


def test_crs_and_role_mismatches_abstain(interpreter_world: InterpreterWorld) -> None:
    other = {"type": "name", "properties": {"name": "EPSG:3857"}}
    node = _geometry(interpreter_world)
    assert (
        interpreter_world.value(node, _native("Point", [1, 2], other))["reason"] == "crs_mismatch"
    )
    malformed = interpreter_world.value(node, _native("Point", [1, 2], {"type": "link"}))
    assert (malformed["state"], malformed["reason"]) == ("invalid", "geometry_crs_malformed")
    text = interpreter_world.value(node, {"/g": cell("present", "POINT(1 2)")})
    assert (text["state"], text["reason"]) == ("invalid", "geometry_not_geojson")


def test_axis_swap_is_explicit_and_pipelines_are_pinned(
    interpreter_world: InterpreterWorld,
) -> None:
    swapped = interpreter_world.value(
        _geometry(interpreter_world, axis_order="yx"), _native("Point", [2, 1])
    )
    assert encode(swapped["value"]["geometry"]["coordinates"]) == encode([1, 2])
    assert [d["code"] for d in swapped["diagnostics"]] == ["axis_swapped"]
    scaled = interpreter_world.value(
        _geometry(
            interpreter_world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE)
        ),
        _native("Point", [1.5, 2]),
    )
    geometry = scaled["value"]["geometry"]
    assert geometry["crs"] == "Fixture:Scaled" and encode(geometry["coordinates"]) == encode(
        [1500, 2000]
    )


def test_source_bounds_are_checked_before_the_pipeline(interpreter_world: InterpreterWorld) -> None:
    node = _geometry(
        interpreter_world, target_crs="Fixture:Scaled", pipeline_ref=dict(SCALING_PIPELINE)
    )
    value = interpreter_world.value(
        node, _native("Point", [200, 0])
    )  # in target bounds once scaled
    assert (value["state"], value["reason"]) == ("invalid", "coordinate_out_of_bounds")


def test_unpinned_crs_and_pipelines_cannot_run() -> None:
    geometry = config("geometry") | {
        "target_crs": "EPSG:4326",
        "pipeline_ref": dict(IDENTITY_PIPELINE),
    }
    for inputs, code in (
        (pinned_inputs(crs={}), "crs_unavailable"),
        (pinned_inputs(pipelines={}), "pipeline_unavailable"),
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            bind_geometry(geometry, inputs, "/config")
        assert (refused.value.kind, refused.value.code) == ("unavailable", code)
    with pytest.raises(RuntimeRefusal) as refused:
        bind_geometry(geometry | {"target_crs": "Fixture:Scaled"}, pinned_inputs(), "/config")
    assert refused.value.code == "pipeline_crs_mismatch"


def test_joins_check_cardinality_over_the_whole_frame() -> None:
    left = [JoinRecord("L2", ("k",)), JoinRecord("L1", ("k",)), JoinRecord("L3", ("j",))]
    right = [JoinRecord("R1", ("k",)), JoinRecord("R2", ("j",))]
    many_one = join_frame(
        left, right, cardinality="many_one", missing_key="exclude", multiple_matches="abstain"
    )
    assert [(p.left, p.right, p.lefts_for_right) for p in many_one.supported] == [
        ("L1", "R1", 2),
        ("L2", "R1", 2),
        ("L3", "R2", 1),
    ]
    one_one = join_frame(
        left, right, cardinality="one_one", missing_key="exclude", multiple_matches="abstain"
    )
    assert [(p.left, p.right) for p in one_one.supported] == [("L3", "R2")]
    assert one_one.abstained_groups == 1 and one_one.candidates == ()


def test_join_keys_are_exact_and_missing_keys_follow_policy() -> None:
    left = [JoinRecord("L1", ("0012",)), JoinRecord("L2", ("a", None))]
    right = [JoinRecord("R1", ("12",)), JoinRecord("R2", ("a", None))]
    outcome = join_frame(
        left, right, cardinality="many_many", missing_key="exclude", multiple_matches="abstain"
    )
    assert outcome.supported == () and len(outcome.excluded) == 2
    abstained = join_frame(
        left, right, cardinality="many_many", missing_key="abstain", multiple_matches="abstain"
    )
    assert abstained.abstained and abstained.supported == ()


def test_joins_order_by_utf8_bytes() -> None:
    left = [JoinRecord(s, ("k",)) for s in ("\ue000", "\U0001f600", "z")]
    right = [JoinRecord("R", ("k",))]
    outcome = join_frame(
        left, right, cardinality="many_many", missing_key="exclude", multiple_matches="abstain"
    )
    assert [p.left for p in outcome.supported] == ["z", "\ue000", "\U0001f600"]


def test_witnesses_deduplicate_by_declared_keys_only() -> None:
    witnesses = [
        {"site": "s1", "permit": "p1", "note": "a"},
        {"site": "s1", "permit": "p1", "note": "b"},
        {"site": "s1", "permit": None},
        {"site": "s1", "permit": None},
        {"site": "s2", "permit": "p1"},
    ]
    kept = deduplicate_witnesses(witnesses, ("site", "permit"))
    assert kept == (witnesses[0], witnesses[2], witnesses[3], witnesses[4])


def test_frame_admission_refuses_inexact_and_malformed_cells() -> None:
    for bad in (
        cell("present", 1.5, "number"),
        cell("present", "x") | {"state": "guessed"},
        cell("present", "\ud800"),
        {k: v for k, v in cell("present", "x").items() if k != "policy_ref"},
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            admitted_record(logical_ref("O1"), {"/a": bad})
        assert refused.value.kind == "invalid"
    with pytest.raises(RuntimeRefusal):
        admitted_record({"kind": "observation", "id": "O1"}, {})


def _binding(observation: str) -> dict[str, Any]:
    return {
        "observation_id": observation,
        "source_subject": {"kind": "source_record", "id": "S1"},
        "resource_epoch": "epoch-1",
        "namespace": "permit",
        "ordered_key_values": ["0012"],
        "native_grain": "permit",
        "registered_type": "Permit",
        "basis": "source_described_only",
    }


def test_subject_binding_names_a_frame_observation(interpreter_world: InterpreterWorld) -> None:
    record = admitted_record(logical_ref("O1"), {"/a": cell("present", "x")})
    with pytest.raises(RuntimeRefusal) as refused:
        execution_frame({"obs": record}, default_alias="obs", subject=_binding("O2"))
    assert refused.value.code == "subject_binding_not_in_frame"
    with pytest.raises(RuntimeRefusal) as refused:
        execution_frame(
            {"obs": record}, default_alias="obs", subject=_binding("O1") | {"basis": "x"}
        )
    assert refused.value.code == "subject_binding_invalid"
    with pytest.raises(RuntimeRefusal) as refused:
        execution_frame({"obs": record}, default_alias="other")
    assert refused.value.code == "default_alias_not_admitted"
    bound = execution_frame({"obs": record}, default_alias="obs", subject=_binding("O1"))
    interpreter = interpreter_world.interpreter()
    for expression in (
        read("$source_record"),
        {"op": "preserve_native", "input": read("$source_record")},
    ):
        result = interpreter.evaluate(interpreter.bind(expression), bound).result
        assert isinstance(result, SubjectHandle) and result.binding["observation_id"] == "O1"
    other = admitted_record(logical_ref("O2"), {"/a": cell("present", "y")})
    two = execution_frame(
        {"obs": record, "other": other}, default_alias="obs", subject=_binding("O1")
    )
    foreign = interpreter.evaluate(interpreter.bind(read("other:$source_record")), two).result
    assert foreign.state == "unknown"  # the handle belongs to its own observation only
    unbound = execution_frame({"obs": record}, default_alias="obs")
    missing = interpreter.evaluate(interpreter.bind(read("$source_record")), unbound).result
    assert missing.state == "unknown"
    grammar = interpreter_world.transform("parse_decimal")
    derived = {
        "op": "parse_decimal",
        "input": read("$source_record"),
        "grammar_ref": grammar,
        "invalid_behavior": "abstain",
    }
    with pytest.raises(RuntimeRefusal):  # the handle is never fed to a deriving operator
        interpreter.bind(derived)
