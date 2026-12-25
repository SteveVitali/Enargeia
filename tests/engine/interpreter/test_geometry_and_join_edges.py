"""Geometry consults its source CRS's stated axis order; joins refuse a repeated witness record or a
repeated subject under ``one_one``; witness de-duplication ignores member order; ``collapse``
follows the packet's literal text (ADR-196 §8, §9, §10)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.interpreter import (
    JoinRecord,
    RuntimeRefusal,
    deduplicate_witnesses,
    interpreter_unicode_tables,
    join_frame,
)
from engine.interpreter.text import normalize_text
from tests.support.interpreter import IDENTITY_PIPELINE, InterpreterWorld, cell, read
from tests.support.semantic_rules import config

NAMED = {"type": "name", "properties": {"name": "EPSG:4326"}}


def _geometry(world: InterpreterWorld, axis_order: str) -> dict[str, Any]:
    rule = world.transform(
        "normalize_geometry",
        source_crs="EPSG:4326",
        target_crs="EPSG:4326",
        pipeline_ref=dict(IDENTITY_PIPELINE),
        geometry_role="centroid",
        axis_order=axis_order,
    )
    return {"op": "normalize_geometry", "input": read("/g"), "transform_rule_ref": rule}


def test_the_source_crs_axis_order_is_consulted(interpreter_world: InterpreterWorld) -> None:
    assert interpreter_world.pinned.crs["EPSG:4326"].axis_order == "yx"
    text = json.dumps({"type": "Point", "coordinates": [100, 10], "crs": NAMED})
    stated = interpreter_world.value(
        _geometry(interpreter_world, "xy"), {"/g": cell("present", text)}
    )
    assert stated["state"] == "present"
    assert [(d["code"], d["severity"]) for d in stated["diagnostics"]] == [
        ("axis_order_not_crs_order", "warning")
    ]
    text = json.dumps({"type": "Point", "coordinates": [10, 100], "crs": NAMED})
    agreed = interpreter_world.value(
        _geometry(interpreter_world, "yx"), {"/g": cell("present", text)}
    )
    assert [d["code"] for d in agreed["diagnostics"]] == ["axis_swapped"]


def _join(left: list[JoinRecord], right: list[JoinRecord], cardinality: str) -> Any:
    return join_frame(
        left, right, cardinality=cardinality, missing_key="exclude", multiple_matches="abstain"
    )


@pytest.mark.parametrize("cardinality", ["one_one", "one_many", "many_one", "many_many"])
def test_a_repeated_record_is_refused(cardinality: str) -> None:
    repeated = [JoinRecord("a", ("k",)), JoinRecord("a", ("k",))]
    for left, right in (
        (repeated, [JoinRecord("b", ("k",))]),
        ([JoinRecord("b", ("k",))], repeated),
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            _join(left, right, cardinality)
        assert (refused.value.kind, refused.value.code) == ("invalid", "join_record_repeated")


def test_a_repeated_subject_is_refused_one_to_one() -> None:
    left = [JoinRecord("a", ("k",)), JoinRecord("a", ("j",))]
    right = [JoinRecord("b", ("k",)), JoinRecord("c", ("j",))]
    with pytest.raises(RuntimeRefusal) as refused:
        _join(left, right, "one_one")
    assert refused.value.code == "join_subject_repeated"
    many = _join(left, right, "many_many")  # a subject with two keys may fan out
    assert [(p.left, p.right) for p in many.supported] == [("a", "b"), ("a", "c")]


def test_witness_deduplication_ignores_member_order() -> None:
    kept = deduplicate_witnesses(
        [{"k": {"a": 1, "b": 2}}, {"k": {"b": 2, "a": 1}}, {"k": {"a": 1, "b": 3}}], ["k"]
    )
    assert [w["k"] for w in kept] == [{"a": 1, "b": 2}, {"a": 1, "b": 3}]


@pytest.mark.parametrize(
    ("text", "collapsed", "trimmed"),
    [
        (" a ", " a ", "a"),
        ("\u3000\u3000a\t\tb", " a b", "a\t\tb"),
        ("a", "a", "a"),
        ("\u2028", " ", ""),
        ("", "", ""),
    ],
)
def test_collapse_maps_every_run_and_never_trims(text: str, collapsed: str, trimmed: str) -> None:
    tables = interpreter_unicode_tables()
    assert normalize_text(text, config("text") | {"whitespace": "collapse"}, tables) == collapsed
    assert normalize_text(text, config("text"), tables) == trimmed  # ``trim`` is the trimming one
