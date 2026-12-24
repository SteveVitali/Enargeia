"""AC2 (exact numbers): a body's numbers are bounded and recorded only as what a read serves. An
integer is served as itself and a non-integer as the JSON float equal to it, which the response
encoder writes in its shortest form: a non-integer is recorded only when it is exactly that form,
so the served bytes re-hash to the record's digest. Every number's exact plain expansion has at
most ``MAX_NUMBER_DIGITS`` digits, counted without expanding it (``1e4000`` is refused at decode,
never stored or served) (ADR-186 §3; audit F2, F8; review NIT-1)."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import pytest

from engine.codec import parse
from engine.semantic_rules import (
    MAX_NUMBER_DIGITS,
    RULE_KIND,
    TRANSFORM_KIND,
    artifact_digest,
    decode_rule,
)
from engine.workbench.resources import servable
from tests.engine.semantic_rules.support import refused
from tests.support.deadlines import time_limit
from tests.support.semantic_rules import (
    TENANT,
    RulesWorld,
    condition,
    read,
    transform_body,
)

LITERAL = "/body/expression/right/value"


def _literal(value: Any) -> dict[str, Any]:
    right = {"op": "literal", "value": value}
    return condition({"op": "eq", "left": read("permit:/fields/a"), "right": right})


def _direct(rules: RulesWorld, kind: str, body: Any) -> Any:
    rules.commands += 1
    return rules.rules.create(
        "synthetic",
        kind,
        body,
        tenant_id=TENANT,
        actor="author",
        command_id=f"direct-{rules.commands}",
        operation_id="fixture",
        now=rules.rules.clock(),
    )


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(10**MAX_NUMBER_DIGITS, id="integer-one-digit-over"),
        pytest.param(-(10**MAX_NUMBER_DIGITS), id="negative-integer-one-digit-over"),
        pytest.param(10**4000, id="integer-1e4000"),
        pytest.param(parse(b"1e4000"), id="codec-1e4000"),
        pytest.param(parse(b"1e-4000"), id="codec-1e-4000"),
        pytest.param(Decimal("1E+4000"), id="decimal-1e4000"),
        pytest.param(Decimal("1.5E+300"), id="decimal-1.5e300"),
        pytest.param(Decimal("1E-65"), id="decimal-1e-65"),
    ],
)
def test_a_number_longer_than_the_bound_is_refused_at_decode(rules: RulesWorld, value: Any) -> None:
    with time_limit(5):
        assert refused(lambda: _direct(rules, RULE_KIND, _literal(value))) == (
            "invalid",
            "number_too_long",
            LITERAL,
        )


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(10**MAX_NUMBER_DIGITS - 1, id="integer-at-the-bound"),
        pytest.param(-(10**MAX_NUMBER_DIGITS - 1), id="negative-integer-at-the-bound"),
        pytest.param(1e22, id="largest-power-of-ten-float"),
    ],
)
def test_a_number_at_the_bound_records(rules: RulesWorld, value: Any) -> None:
    assert _direct(rules, RULE_KIND, _literal(value)).kind == RULE_KIND


def test_every_number_of_a_body_is_bounded(rules: RulesWorld) -> None:
    rules.registry("parse_decimal")
    body = transform_body("parse_decimal")
    body["config"]["parameters"]["max_precision"] = 10**MAX_NUMBER_DIGITS
    assert refused(lambda: _direct(rules, TRANSFORM_KIND, body)) == (
        "invalid",
        "number_too_long",
        "/config/parameters/max_precision",
    )


@pytest.mark.parametrize(
    "value",
    [0.5, -0.0, 0.25, 0.375, 123.25, 2.0, 1.5e10, 1e22, 2.0**-10, Decimal("2.5"), parse(b"1.75")],
)
def test_the_served_document_rehashes_to_its_digest(rules: RulesWorld, value: Any) -> None:
    """The workbench serves a record through ``servable`` and the JSON encoder; the codec reads
    those bytes exactly; the digest of what it reads is the record's digest, and a create from
    exactly what was served records the same body."""
    recorded = _direct(rules, RULE_KIND, _literal(value))
    served = json.dumps(servable(recorded.document())).encode()
    document = parse(served)
    assert artifact_digest(document) == recorded.ref["digest"] == document["artifact"]["digest"]
    again = _direct(rules, RULE_KIND, json.loads(served))
    assert again.document()["body"] == recorded.document()["body"]


@pytest.mark.parametrize(
    ("value", "code"),
    [
        pytest.param(2.0**-30, "number_not_servable", id="2-to-the-minus-30"),
        pytest.param(Decimal(2.0**-30), "number_not_servable", id="2-to-the-minus-30-exact"),
        pytest.param(parse(b"9.31322574615478515625e-10"), "number_not_servable", id="codec-2^-30"),
        pytest.param(parse(b"9.313225746154785e-10"), "number_not_representable", id="short-2^-30"),
        pytest.param(0.1, "number_not_servable", id="float-0.1"),
        pytest.param(1e-5, "number_not_servable", id="float-1e-5"),
        pytest.param(0.30000000000000004, "number_not_servable", id="float-0.30000000000000004"),
        pytest.param(1e-70, "number_not_servable", id="float-1e-70"),
        pytest.param(1.5e300, "number_not_servable", id="float-1.5e300"),
    ],
)
def test_a_number_served_as_another_is_refused(rules: RulesWorld, value: Any, code: str) -> None:
    assert refused(lambda: _direct(rules, RULE_KIND, _literal(value))) == ("invalid", code, LITERAL)


def test_a_refused_number_is_refused_before_the_validator_runs() -> None:
    body = _literal(10**4000)
    assert refused(lambda: decode_rule(body))[1] == "number_too_long"
