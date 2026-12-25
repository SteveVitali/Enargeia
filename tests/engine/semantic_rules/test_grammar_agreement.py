"""AC1 (grammars agree with what they bind): a ``lookup_codebook`` node bound to a recorded lookup
transform states that codebook's own unknown behaviour, and a date grammar's declared precision is
reached by every format it allows, not only its finest (an ``instant`` takes an offset format or
a local-time format under a documented zone, each format alone) (ADR-186 §5; audit F5, F6)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.semantic_rules import RULE_KIND, TRANSFORM_KIND
from tests.engine.semantic_rules.support import refused
from tests.support.semantic_rules import (
    TRANSFORM_OPERATORS,
    RulesWorld,
    condition,
    read,
    transform_body,
)

FIELD = read("permit:/fields/status")


@pytest.fixture
def registered(rules: RulesWorld) -> RulesWorld:
    rules.registry(*TRANSFORM_OPERATORS)
    return rules


def _lookup(ref: Any, behaviour: str) -> dict[str, Any]:
    node = {
        "op": "lookup_codebook",
        "input": FIELD,
        "codebook_ref": dict(ref),
        "unknown_behavior": behaviour,
    }
    return condition({"op": "eq", "left": node, "right": FIELD})


def test_a_lookup_node_states_its_codebooks_unknown_behaviour(registered: RulesWorld) -> None:
    codebook = registered.transform("lookup_codebook")  # its only behaviour: preserve_unmapped
    assert registered.rule(_lookup(codebook.ref, "preserve_unmapped")).kind == RULE_KIND
    assert refused(lambda: registered.rule(_lookup(codebook.ref, "abstain"))) == (
        "invalid",
        "grammar_mismatch",
        "/body/expression/left/codebook_ref",
    )


def _date(formats: list[str], precision: str, basis: str = "unknown") -> dict[str, Any]:
    body = transform_body("parse_date")
    parameters = body["config"]["parameters"]
    parameters |= {"formats": formats, "precision": precision, "timezone_basis": basis}
    if basis == "documented":
        parameters |= {"timezone_id": "America/Toronto", "tzdb_version": "2024a"}
    return body


@pytest.mark.parametrize(
    ("formats", "precision", "basis"),
    [
        pytest.param(
            ["YYYY-MM-DDTHH:mm:ss", "YYYY-MM-DDTHH:mm:ssZ"],
            "instant",
            "unknown",
            id="local-beside-offset",
        ),
        pytest.param(["YYYY-MM-DD", "YYYY"], "day", "not_applicable", id="day-listing-a-year"),
        pytest.param(["YYYY-MM", "YYYY-MM-DD"], "day", "not_applicable", id="day-listing-a-month"),
        pytest.param(
            ["YYYY-MM-DDTHH:mm:ssZ", "YYYY-MM-DD"],
            "instant",
            "documented",
            id="instant-listing-a-day",
        ),
        pytest.param(
            ["YYYY-MM-DDTHH:mm:ss", "YYYY-MM-DD"],
            "local_datetime",
            "not_applicable",
            id="local-day",
        ),
    ],
)
def test_every_format_reaches_the_declared_precision(
    registered: RulesWorld, formats: list[str], precision: str, basis: str
) -> None:
    assert refused(lambda: registered.create(TRANSFORM_KIND, _date(formats, precision, basis))) == (
        "invalid",
        "precision_unreachable",
        "/config/parameters/precision",
    )


@pytest.mark.parametrize(
    ("formats", "precision", "basis"),
    [
        pytest.param(
            ["YYYY-MM-DDTHH:mm:ss", "YYYY-MM-DDTHH:mm:ssZ"], "instant", "documented", id="zoned"
        ),
        pytest.param(
            ["YYYY-MM-DDTHH:mm:ssZ", "YYYY-MM-DDTHH:mm:ss.SSSZ"], "instant", "unknown", id="offsets"
        ),
        pytest.param(["YYYY-MM-DD", "DD/MM/YYYY"], "day", "not_applicable", id="days"),
        pytest.param(["YYYY-MM-DD", "YYYY-MM"], "month", "not_applicable", id="finer-than-month"),
    ],
)
def test_a_grammar_whose_every_format_reaches_it_records(
    registered: RulesWorld, formats: list[str], precision: str, basis: str
) -> None:
    assert registered.create(TRANSFORM_KIND, _date(formats, precision, basis)).kind == (
        TRANSFORM_KIND
    )
