"""AC2: the local D202 oracles run through the runtime.

Every ``operator_cases`` row, the ``oracle_rules``, scenarios R04, R09 and R28 and
``schema_examples`` 0-2 are executed here. ``IMPLEMENTED`` names each case and the runtime path it
runs (the interpreter over recorded rules unless stated); ``SCHEMA_ONLY`` names the cases whose
verdict is a structural one (a schema example is checked by the one validator and, separately, by
the runtime's semantic checks: rule 5, a schema pass is not a semantic pass). A new or renamed case
fails ``test_every_case_is_classified``. Static fixture verification only: no source, runtime or
production evidence (the fixture file's ``evidence_class`` is "synthetic contract oracle design").
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.codec import load_pinned_views
from engine.interpreter import (
    JoinRecord,
    compare,
    encode_key,
    join_frame,
    kleene_and,
    kleene_or,
    value_result_problems,
)
from engine.interpreter.values import Present
from engine.semantic_rules import RuleRefusal
from tests.support.canonical_commits import D202_FIXTURES, D202_FIXTURES_SHA256
from tests.support.interpreter import (
    InterpreterWorld,
    cell,
    compose_key,
    literal,
    read,
    validated,
)
from tests.support.paths import REPO_ROOT
from tests.support.semantic_rules import config, transform_body

FIXTURES: Any = load_pinned_views(
    (REPO_ROOT / D202_FIXTURES).read_bytes(), D202_FIXTURES_SHA256, D202_FIXTURES
).plain
CASES = {case["id"]: case for case in FIXTURES["operator_cases"]}
IMPLEMENTED = {
    "OP-null": "interpreter literal",
    "OP-unknown-case": "interpreter case over a recorded condition rule",
    "OP-kleene": "Kleene logic (logic.kleene_and/kleene_or) and D202 condition parameters",
    "OP-native-nil": "interpreter parse_decimal over an admitted xml_nil cell",
    "OP-unit-offset": "interpreter convert_unit over a recorded conversion",
    "OP-unit-inexact": "interpreter convert_unit over a recorded conversion",
    "OP-date-ambiguity": "interpreter parse_date over a recorded grammar",
    "OP-date-local": "interpreter parse_date and typed comparison",
    "OP-native-key": "interpreter compose_key (length_delimited_utf8_v1)",
    "OP-join-null": "join frame semantics (joins.join_frame)",
    "OP-one-many-violation": "join frame semantics (joins.join_frame)",
    "OP-transliteration-unregistered": "refused by the rule owner's closed transform decoder "
    "(SEM02A); the runtime binds only recorded transforms",
}
SCHEMA_ONLY = {
    "shape-present": "D202 ValueResult schema + runtime semantic checks",
    "shape-xml-nil": "D202 ValueResult schema + runtime semantic checks",
    "shape-nil-with-guessed-value": "D202 ValueResult schema + runtime semantic checks",
}
_TRUTH = {"true": "true", "false": "false", "unknown": "unknown"}


def test_every_case_is_classified() -> None:
    assert set(CASES) == set(IMPLEMENTED)
    examples = {e["id"] for e in FIXTURES["schema_examples"][:3]}
    assert examples == set(SCHEMA_ONLY)


def test_op_null_is_the_program_constant(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-null"]
    value = interpreter_world.value(case["ir"])
    assert value["state"] == case["expected_state"]
    assert value["origin"] == "program_literal"
    assert value["state"] != "native_nonpresent"  # source_explicit_null is false
    assert case["source_explicit_null"] is False


def test_op_unknown_case_abstains_without_running_a_branch(
    interpreter_world: InterpreterWorld,
) -> None:
    case = CASES["OP-unknown-case"]
    rule = interpreter_world.condition(
        {"op": "eq", "left": read("/not_admitted"), "right": literal("y")}
    )
    expression = {
        "op": "case",
        "condition_rule_ref": rule,
        "then": literal(case["then"]),
        "else": literal(case["else"]),
    }
    evaluated = interpreter_world.evaluated(expression)
    value = interpreter_world.value(expression)
    assert value["state"] == case["expected_state"]
    executed = [p for p in evaluated.trace.visited if p in ("/then", "/else")]
    assert executed == case["branches_executed"] == []
    assert value["selectors"] == ["/not_admitted"]  # the condition operand is control lineage


def test_op_kleene() -> None:
    case = CASES["OP-kleene"]
    combine = {"and": kleene_and, "or": kleene_or}
    got = [
        combine[op]([_TRUTH[v] for v in inputs])  # type: ignore[list-item]
        for inputs, op in zip(case["inputs"], case["operators"], strict=True)
    ]
    assert got == case["expected"]


def test_op_native_nil_is_preserved_through_parse_decimal(
    interpreter_world: InterpreterWorld,
) -> None:
    case = CASES["OP-native-nil"]
    grammar = interpreter_world.transform("parse_decimal")
    value = interpreter_world.value(
        {
            "op": case["op"],
            "input": read("/v"),
            "grammar_ref": grammar,
            "invalid_behavior": "abstain",
        },
        {"/v": cell(case["input_state"])},
    )
    assert value["state"] == case["expected_state"]
    assert value["native_state"] == case["native_state"]


def _conversion(world: InterpreterWorld, case: dict[str, Any], scale: int) -> dict[str, Any]:
    source = case.get("source_unit", "unit-a")
    target = case.get("target_unit", "unit-b")
    ref = world.transform(
        "convert_unit",
        source_unit=source,
        target_unit=target,
        dimension="temperature",
        factor_numerator=case["factor"][0],
        factor_denominator=case["factor"][1],
        offset_numerator=case["offset"][0],
        offset_denominator=case["offset"][1],
        basis="fixture basis",
        output_scale=scale,
        rounding_mode=case.get("rounding", "exact_only"),
        currency_conversion=False,
    )
    return {
        "op": "convert_unit",
        "input": literal(int(case["value"])),
        "conversion_rule_ref": ref,
        "source_unit": source,
        "target_unit": target,
        "basis": "fixture basis",
    }


def test_op_unit_offset_is_exact_affine(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-unit-offset"]
    value = interpreter_world.value(_conversion(interpreter_world, case, 2))
    literal_value = value["value"]["literal"]
    assert value["state"] == "present"
    assert literal_value["value"] == case["expected_decimal"]
    assert literal_value["unit"] == case["target_unit"]
    assert literal_value["currency"] is None and case["currency_conversion"] is False


def test_op_unit_inexact_abstains(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-unit-inexact"]
    value = interpreter_world.value(_conversion(interpreter_world, case, 6))
    assert value["state"] == case["expected_state"]
    assert value["reason"] == "inexact_conversion"


def _date(world: InterpreterWorld, formats: list[str], precision: str, basis: str) -> Any:
    ref = world.transform("parse_date", formats=formats, precision=precision, timezone_basis=basis)
    return {
        "op": "parse_date",
        "input": read("/d"),
        "grammar_ref": ref,
        "precision": precision,
        "timezone_basis": basis,
        "invalid_behavior": "abstain",
    }


def test_op_date_ambiguity_abstains(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-date-ambiguity"]
    expression = _date(interpreter_world, case["formats"], "day", "not_applicable")
    value = interpreter_world.value(expression, {"/d": cell("present", case["literal"])})
    assert value["state"] == case["expected_state"]
    assert value["reason"] == "ambiguous_date_format"


def test_op_date_local_is_incomparable_to_utc(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-date-local"]
    local = _date(interpreter_world, ["YYYY-MM-DDTHH:mm:ss"], "local_datetime", "unknown")
    value = interpreter_world.value(local, {"/d": cell("present", case["literal"])})
    extent = value["value"]["literal"]["value"]
    # the fixture names the C202 grammar precision (local_datetime); its D201 point domain is
    # ``local``: a wall time with no zone basis (ADR-195 reading)
    assert case["expected_domain"] == "local_datetime"
    assert extent["lower"]["domain"] == "local"
    assert extent["lower"]["timezone_basis"] is None
    utc = _date(interpreter_world, ["YYYY-MM-DDTHH:mm:ssZ"], "instant", "unknown")
    instant = interpreter_world.evaluated(utc, {"/d": cell("present", "2026-11-01T05:30:00Z")})
    moment = interpreter_world.evaluated(local, {"/d": cell("present", case["literal"])})
    assert isinstance(instant.result, Present)
    assert case["vs_UTC"] == "incomparable"
    for op in ("eq", "not_equal", "lt"):
        assert compare(op, moment.result, instant.result) == "unknown"


def test_op_native_key_never_collides(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-native-key"]
    first = interpreter_world.value(compose_key(*(literal(c) for c in case["components"])))
    other = interpreter_world.value(compose_key(*(literal(c) for c in case["other_components"])))
    assert (first["value"] == other["value"]) is case["expected_equal"]
    assert encode_key(case["components"]) != encode_key(case["other_components"])


def test_op_join_null_never_joins() -> None:
    case = CASES["OP-join-null"]
    outcome = join_frame(
        [JoinRecord("L", (case["left_key"],))],
        [JoinRecord("R", (case["right_key"],))],
        cardinality="many_many",
        missing_key="exclude",
        multiple_matches="retain_candidates",
    )
    assert len(outcome.supported) == case["expected_joined_witnesses"] == 0
    assert case["null_equals_null"] is False
    assert [e[1] for e in outcome.excluded] == ["missing_key", "missing_key"]


def test_op_one_many_violation_retains_candidates() -> None:
    case = CASES["OP-one-many-violation"]
    outcome = join_frame(
        [JoinRecord(s, ("k",)) for s in case["left"]],
        [JoinRecord(s, ("k",)) for s in case["right_matching"]],
        cardinality=case["declared"],
        missing_key="exclude",
        multiple_matches=case["ambiguity"],
    )
    assert [[p.left, p.right] for p in outcome.supported] == case["expected_supported_edges"]
    assert [[p.left, p.right] for p in outcome.candidates] == case["expected_candidates"]


def test_op_transliteration_unregistered_is_refused(interpreter_world: InterpreterWorld) -> None:
    case = CASES["OP-transliteration-unregistered"]
    body = transform_body("normalize_text", config=config("text") | {case["requested_flag"]: True})
    with pytest.raises(RuleRefusal) as refused:
        interpreter_world.world.create("TransformRule", body)
    assert refused.value.kind == "invalid"
    assert case["expected"] == "compile_reject_unsupported_parameter"


def test_oracle_rules_are_the_five_this_suite_applies() -> None:
    rules = FIXTURES["oracle_rules"]
    assert len(rules) == 5
    assert rules[1].startswith("Never treat absent expected unknown as false")
    assert rules[4].startswith("A structural schema pass is not a semantic pass")


@pytest.mark.parametrize("index", [0, 1, 2])
def test_schema_examples_schema_and_semantic_verdicts(index: int) -> None:
    example = FIXTURES["schema_examples"][index]
    assert example["definition"] == "ValueResult"
    schema_valid = validated(example["instance"], "ValueResult")
    semantic_valid = value_result_problems(example["instance"]) == []
    assert schema_valid is example["schema_valid"]
    # rule 5: the semantic verdict is separate; here it agrees with the schema verdict
    assert semantic_valid is example["schema_valid"]


def test_semantic_check_refuses_what_the_schema_alone_would_accept() -> None:
    """Rule 5 in the other direction: a schema-valid document the runtime still refuses."""
    example = dict(FIXTURES["schema_examples"][0]["instance"])
    example["diagnostics"] = [
        {
            "code": "uncited",
            "reason": "cites an input the result does not",
            "owner": "D202",
            "input_refs": [{"kind": "observation", "id": "O9", "version": "1", "digest": "0" * 64}],
            "selectors": [],
            "severity": "warning",
            "next_action": None,
        }
    ]
    assert validated(example, "ValueResult")
    assert value_result_problems(example) == ["diagnostic_cites_uncited_input"]
