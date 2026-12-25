"""Dates under pinned zone rules (folds, gaps, offsets, unavailable zones), pinned Unicode text
normalization, ordered native keys and codebook lookups."""

from __future__ import annotations

from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal, encode_key
from engine.interpreter.dates import parse_date
from engine.interpreter.text import normalize_text
from tests.support.interpreter import (
    TZDB,
    ZONE,
    InterpreterWorld,
    cell,
    compose_key,
    literal,
    pinned_inputs,
    read,
)
from tests.support.semantic_rules import config

DOCUMENTED = {
    "formats": ["YYYY-MM-DDTHH:mm:ss", "YYYY-MM-DDTHH:mm:ssZ"],
    "precision": "instant",
    "timezone_basis": "documented",
    "timezone_id": ZONE,
    "tzdb_version": TZDB,
}


def _date_node(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    rule = world.transform("parse_date", **changes)
    parameters = config("date")["parameters"] | changes
    return {
        "op": "parse_date",
        "input": read("/d"),
        "grammar_ref": rule,
        "precision": parameters["precision"],
        "timezone_basis": parameters["timezone_basis"],
        "invalid_behavior": parameters["on_invalid"],
    }


@pytest.mark.parametrize(
    ("text", "state", "expected"),
    [
        ("2026-06-01T12:00:00", "present", "2026-06-01T16:00:00Z"),  # EDT
        ("2026-12-01T12:00:00", "present", "2026-12-01T17:00:00Z"),  # EST
        ("2026-11-01T01:30:00", "abstained", "dst_fold_requires_offset"),
        ("2026-11-01T01:30:00-04:00", "present", "2026-11-01T05:30:00Z"),
        ("2026-11-01T01:30:00-05:00", "present", "2026-11-01T06:30:00Z"),
        ("2026-03-08T02:30:00", "abstained", "nonexistent_local_time"),  # on_invalid abstain
        ("2026-06-01T12:00:00-05:00", "abstained", "offset_not_in_zone"),
        ("2026-02-30T12:00:00", "abstained", "date_grammar_mismatch"),
    ],
)
def test_documented_zone(world_and_text: Any, text: str, state: str, expected: str) -> None:
    world, node = world_and_text
    value = world.value(node, {"/d": cell("present", text)})
    assert value["state"] == state
    if state == "present":
        point = value["value"]["literal"]["value"]["lower"]
        assert (point["domain"], point["literal"]) == ("instant", expected)
    else:
        assert value["reason"] == expected


@pytest.fixture
def world_and_text(interpreter_world: InterpreterWorld) -> Any:
    return interpreter_world, _date_node(interpreter_world, **DOCUMENTED)


def test_retained_invalid_dates_are_invalid(interpreter_world: InterpreterWorld) -> None:
    node = _date_node(interpreter_world, **(DOCUMENTED | {"on_invalid": "retain_unparsed"}))
    value = interpreter_world.value(node, {"/d": cell("present", "2026-03-08T02:30:00")})
    assert (value["state"], value["reason"]) == ("invalid", "nonexistent_local_time")
    assert [d["code"] for d in value["diagnostics"]] == ["retained_unparsed"]
    fold = interpreter_world.value(node, {"/d": cell("present", "2026-11-01T01:30:00")})
    assert fold["state"] == "abstained"  # ambiguity is not invalidity: never retained as invalid


def test_an_unpinned_zone_cannot_run(interpreter_world: InterpreterWorld) -> None:
    node = _date_node(interpreter_world, **(DOCUMENTED | {"tzdb_version": "2099z"}))
    with pytest.raises(RuntimeRefusal) as refused:
        interpreter_world.interpreter().bind(node)
    assert (refused.value.kind, refused.value.code) == ("unavailable", "timezone_unavailable")


def test_unknown_zone_keeps_local_time_local() -> None:
    parameters = config("date")["parameters"] | {
        "formats": ["YYYY-MM-DDTHH:mm:ss"],
        "precision": "local_datetime",
        "timezone_basis": "unknown",
    }
    outcome = parse_date("2026-11-01T01:30:00", parameters, None)
    assert outcome.extent is not None
    assert outcome.extent["lower"]["domain"] == "local"
    instant = parameters | {"formats": ["YYYY-MM-DDTHH:mm:ss"], "precision": "instant"}
    assert (
        parse_date("2026-11-01T01:30:00", instant, None).reason == "instant_requires_offset_or_zone"
    )


def test_dates_are_gregorian_and_ascii() -> None:
    day = config("date")["parameters"]
    assert parse_date("2024-02-29", day, None).extent is not None
    assert parse_date("2026-02-29", day, None).state == "invalid"
    assert parse_date("0000-01-01", day, None).state == "invalid"
    assert parse_date("\uff12\uff10\uff12\uff16-01-01", day, None).state == "invalid"


TEXT = config("text")


@pytest.mark.parametrize(
    ("changes", "given", "expected"),
    [
        ({}, "  e\u0301  ", "\u00e9"),
        ({"normalization_form": "NFD", "whitespace": "preserve"}, "\u00e9", "e\u0301"),
        ({"normalization_form": "NFKC"}, "\u2163", "IV"),
        ({"normalization_form": "none", "case_mode": "unicode_casefold"}, "Straße", "strasse"),
        # the packet's literal collapse: every maximal run, the ends too, becomes one U+0020
        ({"whitespace": "collapse"}, "\u3000a \t\n b\u2028", " a b "),
        ({"whitespace": "preserve"}, " a ", " a "),
    ],
)
def test_text_normalization(changes: dict[str, Any], given: str, expected: str) -> None:
    tables = pinned_inputs().unicode
    assert tables is not None
    assert normalize_text(given, TEXT | changes, tables) == expected


def _text_node(world: InterpreterWorld, **changes: Any) -> dict[str, Any]:
    rule = world.transform("normalize_text", **changes)
    return {"op": "normalize_text", "input": read("/t"), "transform_rule_ref": rule}


def test_text_bind_refusals(interpreter_world: InterpreterWorld) -> None:
    for changes, kind, code in (
        ({"locale": "tr"}, "invalid", "unsupported_parameter"),
        ({"unicode_version": "16.0.0"}, "unavailable", "unicode_version_unavailable"),
    ):
        with pytest.raises(RuntimeRefusal) as refused:
            interpreter_world.interpreter().bind(_text_node(interpreter_world, **changes))
        assert (refused.value.kind, refused.value.code) == (kind, code)


def test_key_encoding_is_length_delimited_utf8(interpreter_world: InterpreterWorld) -> None:
    node = compose_key(literal("a"), read("/t"))
    value = interpreter_world.value(node, {"/t": cell("present", "x")})
    assert value["value"]["literal"]["literal"] == encode_key(["a", "x"]).hex()
    assert encode_key(["é"]) == b"\x00" * 7 + b"\x01" + b"\x00" * 7 + b"\x02\xc3\xa9"
    assert encode_key(["ab", "c"]) == (
        b"\x00" * 7 + b"\x02" + b"\x00" * 7 + b"\x02ab" + b"\x00" * 7 + b"\x01c"
    )


def test_key_components_must_be_present_text(interpreter_world: InterpreterWorld) -> None:
    cells = {"/a": cell("present", "1"), "/b": cell("source_omitted"), "/n": cell("present", 7)}
    missing = interpreter_world.value(compose_key(read("/a"), read("/b")), cells)
    assert missing["state"] == "abstained" and missing["reason"] == "key_component_missing"
    typed = interpreter_world.value(compose_key(read("/a"), read("/n")), cells)
    assert typed["state"] == "abstained" and typed["reason"] == "key_component_not_text"
    key = interpreter_world.value(compose_key(read("/a")), cells)["value"]["literal"]
    assert key["kind"] == "identifier"
    assert key["namespace"] == "key-namespace-fixture@1" and key["epoch"] == "key-epoch-fixture@1"
    assert key["literal"] == encode_key(["1"]).hex()


ENTRIES = [
    *config("lookup")["entries"],
    {"native_code": "B", "target_code": "active", "relation": "source_broader_than_target"},
    {"native_code": "N", "target_code": "active", "relation": "source_narrower_than_target"},
]


def _lookup(world: InterpreterWorld, behaviour: str) -> dict[str, Any]:
    rule = world.transform("lookup_codebook", unknown_behavior=behaviour, entries=ENTRIES)
    return {
        "op": "lookup_codebook",
        "input": read("/c"),
        "codebook_ref": rule,
        "unknown_behavior": behaviour,
    }


def test_codebook_lookup(interpreter_world: InterpreterWorld) -> None:
    node = _lookup(interpreter_world, "preserve_unmapped")
    mapped = interpreter_world.value(node, {"/c": cell("present", "A")})
    assert mapped["value"]["literal"]["kind"] == "concept"
    assert mapped["value"]["literal"]["id"] == "active"
    narrower = interpreter_world.value(node, {"/c": cell("present", "N")})
    assert narrower["value"]["literal"]["id"] == "active"  # never stronger than the source
    for code, reason in (
        ("Z", "mapping_no_supported_mapping"),
        ("Q", "unmapped_code"),
        ("B", "mapping_source_broader_than_target"),
    ):
        kept = interpreter_world.value(node, {"/c": cell("present", code)})
        assert kept["value"]["kind"] == "inherited_native"
        assert kept["value"]["value"]["meaning_state"] == "unresolved"
        assert kept["value"]["value"]["code"] == code
        assert [d["code"] for d in kept["diagnostics"]] == ["unmapped_code"]
        assert reason in kept["diagnostics"][0]["reason"]
