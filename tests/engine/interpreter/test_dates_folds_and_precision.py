"""Dates under a documented zone and a declared precision: a DST-fold wall time abstains at every
time precision unless it states its offset (so no ambiguous local value is produced or compared),
a grammar that declares a date precision emits a date of exactly that precision, and a pinned zone
table answers only for the exact zone and tz database version it is keyed by (ADR-196 §5)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.interpreter import RuntimeRefusal, parse_date, zone_rules
from engine.interpreter.dates import bind_zone
from tests.support.interpreter import (
    TZDB,
    ZONE,
    InterpreterWorld,
    cell,
    fixture_tzif,
    pinned_inputs,
    read,
)
from tests.support.semantic_rules import config

DATE = config("date")["parameters"]
ZONED = {
    "formats": ["YYYY-MM-DDTHH:mm:ss"],
    "timezone_basis": "documented",
    "timezone_id": ZONE,
    "tzdb_version": TZDB,
}
FOLD, GAP = "2026-11-01T01:30:00", "2026-03-08T02:30:00"


def _node(world: InterpreterWorld, **grammar: Any) -> dict[str, Any]:
    parameters = DATE | grammar
    return {
        "op": "parse_date",
        "input": read("/d"),
        "grammar_ref": world.transform("parse_date", **grammar),
        "precision": parameters["precision"],
        "timezone_basis": parameters["timezone_basis"],
        "invalid_behavior": parameters["on_invalid"],
    }


@pytest.mark.parametrize("precision", ["local_datetime", "instant"])
def test_a_folded_wall_time_abstains_at_every_time_precision(
    interpreter_world: InterpreterWorld, precision: str
) -> None:
    node = _node(interpreter_world, **ZONED, precision=precision)
    folded = interpreter_world.value(node, {"/d": cell("present", FOLD)})
    assert (folded["state"], folded["reason"]) == ("abstained", "dst_fold_requires_offset")
    gap = interpreter_world.value(node, {"/d": cell("present", GAP)})
    assert (gap["state"], gap["reason"]) == ("abstained", "nonexistent_local_time")
    plain = interpreter_world.value(node, {"/d": cell("present", "2026-06-01T12:00:00")})
    assert plain["state"] == "present"


def test_a_folded_wall_time_with_its_offset_is_one_instant() -> None:
    rules = zone_rules(ZONE, TZDB, fixture_tzif())
    grammar = DATE | ZONED | {"formats": ["YYYY-MM-DDTHH:mm:ssZ"], "precision": "local_datetime"}
    early = parse_date(FOLD + "-04:00", grammar, rules)
    late = parse_date(FOLD + "-05:00", grammar, rules)
    assert early.extent is not None and late.extent is not None
    assert early.extent["lower"]["literal"] == "2026-11-01T05:30:00Z"
    assert late.extent["lower"]["literal"] == "2026-11-01T06:30:00Z"
    stated = parse_date(FOLD, DATE | ZONED | {"precision": "local_datetime"}, rules)
    assert (stated.state, stated.reason) == ("abstained", "dst_fold_requires_offset")


@pytest.mark.parametrize(
    ("precision", "formats", "text", "literal"),
    [
        ("day", ["YYYY-MM-DDTHH:mm:ssZ"], "2026-01-01T23:00:00-05:00", "2026-01-01"),
        ("day", ["YYYY-MM-DDTHH:mm:ss"], "2026-01-01T10:00:00", "2026-01-01"),
        ("month", ["YYYY-MM-DD"], "2026-02-28", "2026-02"),
        ("year", ["YYYY-MM-DDTHH:mm:ss.SSSZ"], "2026-07-01T00:00:00.000Z", "2026"),
    ],
)
def test_a_declared_date_precision_emits_a_date_of_that_precision(
    interpreter_world: InterpreterWorld,
    precision: str,
    formats: list[str],
    text: str,
    literal: str,
) -> None:
    node = _node(interpreter_world, formats=formats, precision=precision)
    point = interpreter_world.value(node, {"/d": cell("present", text)})["value"]["literal"]
    lower = point["value"]["lower"]
    assert (lower["domain"], lower["precision"], lower["literal"]) == ("date", precision, literal)


def test_a_date_precision_under_a_zone_is_the_written_date_even_in_a_fold() -> None:
    rules = zone_rules(ZONE, TZDB, fixture_tzif())
    grammar = DATE | ZONED | {"precision": "day"}
    folded = parse_date(FOLD, grammar, rules)
    assert folded.extent is not None and folded.extent["lower"]["literal"] == "2026-11-01"
    gap = parse_date(GAP, grammar, rules)  # a wall time that never happened is still invalid
    assert (gap.state, gap.reason) == ("invalid", "nonexistent_local_time")


@pytest.mark.parametrize(
    ("key", "zone_id", "version"),
    [
        ((TZDB, ZONE), "Fixture/Western", TZDB),
        ((TZDB, ZONE), ZONE, "fixture-2025z"),
    ],
)
def test_a_mis_keyed_pinned_zone_table_is_unavailable(
    key: tuple[str, str], zone_id: str, version: str
) -> None:
    pinned = pinned_inputs(zones={key: zone_rules(zone_id, version, fixture_tzif())})
    grammar = DATE | ZONED | {"precision": "instant"}
    with pytest.raises(RuntimeRefusal) as refused:
        bind_zone(grammar, pinned, "/grammar_ref")
    assert (refused.value.kind, refused.value.code) == ("unavailable", "timezone_unavailable")
    assert bind_zone(grammar, pinned_inputs(), "/grammar_ref") is not None
