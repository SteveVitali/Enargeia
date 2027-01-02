"""Geometry consults its source CRS's stated axis order; joins refuse a repeated witness record,
count a subject's partners across every key group and send a broken one-side uniqueness to the
declared ``multiple_matches`` policy; witness de-duplication ignores member order; ``collapse``
follows the packet's literal text (ADR-196 §8, §9, §10; ADR-198 §6)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engine.interpreter import (
    JoinedPair,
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


def test_a_repeated_subject_one_to_one_follows_the_multiple_matches_policy() -> None:
    # ADR-198 §6 (was ``join_subject_repeated``, a refusal of the whole join): a subject named
    # under two keys that match two partners breaks one-side uniqueness, so the declared
    # ``multiple_matches`` policy decides, and it never counts as two unique matches
    left = [JoinRecord("a", ("k",)), JoinRecord("a", ("j",))]
    right = [JoinRecord("b", ("k",)), JoinRecord("c", ("j",))]
    abstained = _join(left, right, "one_one")
    assert (abstained.supported, abstained.candidates, abstained.abstained_groups) == ((), (), 2)
    kept = join_frame(
        left,
        right,
        cardinality="one_one",
        missing_key="exclude",
        multiple_matches="retain_candidates",
    )
    assert [(p.left, p.right, p.rights_for_left) for p in kept.candidates] == [
        ("a", "b", 2),
        ("a", "c", 2),
    ]
    assert kept.supported == ()
    many = _join(left, right, "many_many")  # a subject with two keys may fan out
    assert [(p.left, p.right) for p in many.supported] == [("a", "b"), ("a", "c")]
    one = _join(left, [JoinRecord("b", ("k",))], "one_one")  # only one of its keys matches
    assert [(p.left, p.right, p.rights_for_left) for p in one.supported] == [("a", "b", 1)]


@pytest.mark.parametrize(
    ("cardinality", "fanned_side"), [("many_one", "left"), ("one_many", "right")]
)
def test_fan_out_is_counted_across_key_groups(cardinality: str, fanned_side: str) -> None:
    # one subject under two keys, each key group matching one partner: per group the uniqueness
    # holds, across the frame it does not (re-review MINOR-5)
    fanned = [JoinRecord("S", ("k1",)), JoinRecord("S", ("k2",))]
    partners = [JoinRecord("R1", ("k1",)), JoinRecord("R2", ("k2",))]
    left, right = (fanned, partners) if fanned_side == "left" else (partners, fanned)
    abstained = _join(left, right, cardinality)
    assert abstained.supported == () and abstained.abstained_groups == 2
    kept = join_frame(
        left,
        right,
        cardinality=cardinality,
        missing_key="exclude",
        multiple_matches="retain_candidates",
    )
    counts = [(p.rights_for_left, p.lefts_for_right) for p in kept.candidates]
    assert counts == ([(2, 1), (2, 1)] if fanned_side == "left" else [(1, 2), (1, 2)])
    allowed = "one_many" if fanned_side == "left" else "many_one"  # the side that may fan out
    fine = _join(left, right, allowed)
    assert len(fine.supported) == 2 and fine.abstained_groups == 0


@pytest.mark.parametrize("cardinality", ["one_one", "one_many", "many_one", "many_many"])
def test_a_pair_matched_under_two_keys_is_supported_once(cardinality: str) -> None:
    # re-review round 2 MINOR-B: the same two subjects matching under two keys are one relation,
    # never two supported pairs (their frame-wide partner counts are one each)
    left = [JoinRecord("S", ("k1",)), JoinRecord("S", ("k2",))]
    right = [JoinRecord("R", ("k1",)), JoinRecord("R", ("k2",))]
    for policy in ("abstain", "retain_candidates"):
        joined = join_frame(
            left, right, cardinality=cardinality, missing_key="exclude", multiple_matches=policy
        )
        assert joined.supported == (JoinedPair("S", "R", 1, 1),)
        assert (joined.candidates, joined.abstained_groups) == ((), 0)


def test_a_pair_supported_by_one_key_group_is_never_also_a_candidate() -> None:
    # re-review round 2 MINOR-B: S-R is supported under k1; k2 also holds S-R but is ambiguous
    # (R2 has two lefts under one_many), so only its other pairs are retained, each once
    left = [JoinRecord("S", ("k1",)), JoinRecord("S", ("k2",)), JoinRecord("T", ("k3",))]
    right = [
        JoinRecord("R", ("k1",)),
        JoinRecord("R", ("k2",)),
        JoinRecord("R2", ("k2",)),
        JoinRecord("R2", ("k3",)),
    ]
    kept = join_frame(
        left,
        right,
        cardinality="one_many",
        missing_key="exclude",
        multiple_matches="retain_candidates",
    )
    assert kept.supported == (JoinedPair("S", "R", 2, 1),)
    assert kept.candidates == (JoinedPair("S", "R2", 2, 2), JoinedPair("T", "R2", 1, 2))
    abstained = _join(left, right, "one_many")
    assert abstained.supported == (JoinedPair("S", "R", 2, 1),)
    assert (abstained.candidates, abstained.abstained_groups) == ((), 2)


def test_witness_deduplication_ignores_member_order() -> None:
    kept = deduplicate_witnesses(
        [{"k": {"a": 1, "b": 2}}, {"k": {"b": 2, "a": 1}}, {"k": {"a": 1, "b": 3}}], ["k"]
    )
    assert [w["k"] for w in kept] == [{"a": 1, "b": 2}, {"a": 1, "b": 3}]


def test_a_witness_value_no_copy_may_walk_is_kept_apart() -> None:
    # re-review round 3 NIT-5: a cyclic or shared-and-doubling witness value is kept apart without
    # being copied (never a ``RecursionError``, never an exponential copy)
    looped: dict[str, Any] = {"a": 1}
    looped["self"] = looped
    shared: list[Any] = []
    for _ in range(100):
        shared = [shared, shared]
    witnesses = [{"k": looped}, {"k": looped}, {"k": shared}, {"k": shared}, {"k": 1}, {"k": 1}]
    kept = deduplicate_witnesses(witnesses, ["k"])
    assert [id(w["k"]) for w in kept] == [id(looped), id(looped), id(shared), id(shared), id(1)]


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
